"""MCP server exposing the field-marketing tools over stdio."""

import asyncio

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, ValidationError

from field_marketing.advertising import advertising_value as compute_advertising
from field_marketing.ingest import IngestError, load_bundle
from field_marketing.organic import estimate_organic_lift as compute_organic
from field_marketing.pipeline import run_pipeline
from field_marketing.post_event import PostEventReport, run_post_event_report
from field_marketing.results import (
    AdvertisingResult,
    ChannelReport,
    OrganicSplit,
    RetentionResult,
    RoiResult,
    WarningItem,
)
from field_marketing.retention import retention_effect as compute_retention
from field_marketing.roi import channel_roi as compute_channel_roi
from field_marketing.schemas import (
    AdvertisingRequest,
    ChannelBundle,
    ChannelRoiRequest,
    OrganicLiftRequest,
    RetentionRequest,
)
from field_marketing.version import __version__

INSTRUCTIONS = (
    "This server measures field marketing in USD: events, booths, meetups, street teams, "
    "sponsorships, campus activations, and ambassadors. "
    "Call compute_channel_metrics for a full report. "
    "Organic counts are estimates with unfloored confidence intervals; the point estimate is floored at zero. "
    "Inorganic counts are tracked QR codes, promo codes, and links. "
    "Advertising value is an impressions-times-CPM estimate and is not cash. "
    "It is left out of ROI unless include_ave_in_roi is true. "
    "Read assumptions and warnings before quoting a number. "
    "Do not add fully loaded organic CPI to fully loaded inorganic CPI. "
    "Call post_event_report for the stakeholder write-up: goals, attendance, NPS, "
    "funnel, budget versus the cap, ROI, and rule-based recommendations."
)

_COMPUTE = (
    "Compute the full field-marketing channel report in USD. "
    "Pass bundle (events, attendance, tracked conversions, baselines, retention cohorts, "
    "media mentions, and config) or input_path (a JSON bundle file or a directory of CSV/JSON files), not both. "
    "Returns CPI and CPFTP with fully loaded organic and inorganic readings plus a blended reading, "
    "an organic-versus-tracked split with confidence intervals, D1/D7/D30 retention versus a baseline "
    "and the LTV implied by that retention gap, advertising value equivalency, and ROI, ROAS, and payback "
    "for paid-only, blended, and organic-inclusive views. "
    "The report echoes every assumption. Organic figures and advertising value are estimates."
)
_ORGANIC = (
    "Estimate organic installs and organic first purchases. "
    "Gross incremental lift is (event rate - baseline rate) times event exposure times the halo multiplier. "
    "Organic is max(0, gross incremental - tracked QR, promo-code, and link outcomes). "
    "The interval is not floored. Unknown baselines stay unknown rather than becoming zero. "
    "Returns the split, the method used, and warnings."
)
_RETENTION = (
    "Compare field, baseline, and other-channel retention at the requested horizons. "
    "Returns the rate difference with a two-proportion interval and the incremental LTV implied "
    "by the active-day gap times ARPU. Observed cohort revenue, when present, is reported separately "
    "and is not added on top of the modeled retention LTV."
)
_ADVERTISING = (
    "Estimate advertising value equivalency as impressions / 1000 times the CPM benchmark for the source type. "
    "Missing impressions use impressions_per_mention times mention count and are flagged. "
    "This is an estimate, not cash, and it is not ROI."
)
_POST = (
    "Build a post-event report for the whole series, or for one event when event_id is set. "
    "The series summary is always included. "
    "Sections follow a standard post-event outline: executive summary, goals versus actuals, "
    "registration and attendance, engagement, survey NPS, the lead funnel with organic and "
    "inorganic installs and first purchases, media reach, budget versus plan and the per-event cap, "
    "ROI, what worked, and rule-based recommendations. "
    "Money is USD. Organic figures and advertising value are estimates. "
    "Recommendations are deterministic templates, not a free-form narrative."
)
_ROI = (
    "Compute paid-only, blended, and organic-inclusive ROI, ROAS, and payback from counts you already have. "
    "Organic low and high are unfloored interval endpoints. Point counts must be floored at zero. "
    "Bands clamp negative organic counts at zero. "
    "Advertising value is added to revenue only when include_ave_in_roi is true, and it is never used in payback."
)


class OrganicToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    split: OrganicSplit
    warnings: list[WarningItem]


class RetentionToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retention: RetentionResult
    warnings: list[WarningItem]


class AdvertisingToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    advertising_value: AdvertisingResult
    warnings: list[WarningItem]


class RoiToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roi: RoiResult
    warnings: list[WarningItem]


def build_server() -> MCPServer:
    """Build a server with the channel tools registered."""
    server = MCPServer(
        name="field-marketing-pipeline",
        title="Field marketing pipeline",
        instructions=INSTRUCTIONS,
        version=__version__,
        log_level="WARNING",
    )

    @server.tool(name="compute_channel_metrics", description=_COMPUTE)
    def compute_channel_metrics(
        bundle: ChannelBundle | None = None,
        input_path: str | None = None,
    ) -> ChannelReport:
        return _guard(lambda: _compute(bundle, input_path))

    @server.tool(name="estimate_organic_lift", description=_ORGANIC)
    def estimate_organic_lift(request: OrganicLiftRequest) -> OrganicToolResult:
        def run() -> OrganicToolResult:
            split, warnings = compute_organic(
                request.events,
                request.baselines,
                request.tracked,
                halo_multiplier=request.halo_multiplier,
                confidence_z=request.confidence_z,
                method=request.organic_method,
            )
            return OrganicToolResult(split=split, warnings=_sort(warnings))

        return _guard(run)

    @server.tool(name="retention_effect", description=_RETENTION)
    def retention_effect(request: RetentionRequest) -> RetentionToolResult:
        def run() -> RetentionToolResult:
            result, warnings = compute_retention(
                request.retention,
                horizons=request.retention_horizons_days,
                arpu_per_active_day_usd=request.arpu_per_active_day_usd,
                confidence_z=request.confidence_z,
            )
            return RetentionToolResult(retention=result, warnings=_sort(warnings))

        return _guard(run)

    @server.tool(name="advertising_value", description=_ADVERTISING)
    def advertising_value(request: AdvertisingRequest) -> AdvertisingToolResult:
        def run() -> AdvertisingToolResult:
            result, warnings = compute_advertising(
                request.media,
                cpm_benchmarks_usd=request.cpm_benchmarks_usd,
                impressions_per_mention=request.impressions_per_mention,
                include_in_roi=request.include_in_roi,
            )
            return AdvertisingToolResult(advertising_value=result, warnings=_sort(warnings))

        return _guard(run)

    @server.tool(name="channel_roi", description=_ROI)
    def channel_roi(request: ChannelRoiRequest) -> RoiToolResult:
        def run() -> RoiToolResult:
            result, warnings = compute_channel_roi(request)
            return RoiToolResult(roi=result, warnings=_sort(warnings))

        return _guard(run)

    @server.tool(name="post_event_report", description=_POST)
    def post_event_report(
        bundle: ChannelBundle | None = None,
        input_path: str | None = None,
        event_id: str | None = None,
    ) -> PostEventReport:
        def run() -> PostEventReport:
            return run_post_event_report(_load_bundle(bundle, input_path), event_id)

        return _guard(run)

    return server


def openai_tool_specs() -> list[dict[str, object]]:
    """OpenAI-style function specs generated from the MCP tool schemas."""
    server = build_server()
    tools = asyncio.run(server.list_tools())
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": (tool.description or "").strip(),
                "parameters": tool.input_schema,
            },
        }
        for tool in tools
    ]


def serve() -> None:
    """Run the stdio MCP server. Logging stays on stderr."""
    build_server().run(transport="stdio")


def _load_bundle(bundle: ChannelBundle | None, input_path: str | None) -> ChannelBundle:
    if bundle is not None and input_path:
        raise ValueError("Provide bundle or input_path, not both.")
    if bundle is None and not input_path:
        raise ValueError("Provide bundle or input_path.")
    if input_path:
        return load_bundle(input_path)
    if bundle is None:
        raise ValueError("Provide bundle or input_path.")
    return bundle


def _compute(bundle: ChannelBundle | None, input_path: str | None) -> ChannelReport:
    return run_pipeline(_load_bundle(bundle, input_path))


def _guard(fn):
    try:
        return fn()
    except ValidationError as exc:
        raise ToolError(_validation_message(exc)) from exc
    except (IngestError, ValueError) as exc:
        raise ToolError(str(exc)) from exc


def _validation_message(exc: ValidationError) -> str:
    parts = []
    for error in exc.errors():
        loc = ".".join(str(item) for item in error["loc"])
        parts.append(f"{loc}: {error['msg']}")
    return "validation_error: " + "; ".join(parts)


def _sort(warnings: list[WarningItem]) -> list[WarningItem]:
    return sorted(
        warnings, key=lambda item: (item.code, item.event_id or "", item.metric or "", item.message)
    )

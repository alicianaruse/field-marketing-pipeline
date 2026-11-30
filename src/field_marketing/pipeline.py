"""Turn a validated bundle into a channel report."""

import hashlib
import json
from collections import defaultdict

from field_marketing.advertising import advertising_value
from field_marketing.methodology import (
    ACTIVE_DAY_MODEL,
    AVE_NOTE,
    CPI_READING,
    LIMITATIONS,
    ORGANIC_METHODOLOGY,
    PAYBACK_NOTE,
    VARIANCE_MODEL,
)
from field_marketing.narrative import build_narrative
from field_marketing.numbers import money, safe_div
from field_marketing.organic import estimate_organic_lift
from field_marketing.results import (
    Assumptions,
    ChannelReport,
    EventSummary,
    InputsSummary,
    UnitCost,
    UnitCostBlock,
    WarningItem,
)
from field_marketing.retention import retention_effect
from field_marketing.roi import channel_roi
from field_marketing.schemas import ChannelBundle, ChannelRoiRequest
from field_marketing.version import __version__


def run_pipeline(bundle: ChannelBundle) -> ChannelReport:
    """Compute the channel report. `bundle` must already validate."""
    config = bundle.config
    organic, organic_warnings = estimate_organic_lift(
        bundle.events,
        bundle.baselines,
        bundle.tracked,
        halo_multiplier=config.halo_multiplier,
        confidence_z=config.confidence_z,
        method=config.organic_method,
    )
    retention, retention_warnings = retention_effect(
        bundle.retention,
        horizons=config.retention_horizons_days,
        arpu_per_active_day_usd=config.arpu_per_active_day_usd,
        confidence_z=config.confidence_z,
    )
    media, media_warnings = advertising_value(
        bundle.media,
        cpm_benchmarks_usd=config.cpm_benchmarks_usd,
        impressions_per_mention=config.impressions_per_mention,
        include_in_roi=config.include_ave_in_roi,
    )
    raw_cost = sum(event.costs.total_usd for event in bundle.events)
    tracked_installs = sum(row.installs for row in bundle.tracked)
    tracked_purchases = sum(row.first_purchases for row in bundle.tracked)
    tracked_revenue = sum(row.first_purchase_revenue_usd for row in bundle.tracked)
    organic_known = (
        organic.installs.organic is not None and organic.first_purchases.organic is not None
    )
    roi_request = _roi_request(
        bundle,
        raw_cost=raw_cost,
        tracked_installs=tracked_installs,
        tracked_purchases=tracked_purchases,
        tracked_revenue=tracked_revenue,
        organic_known=organic_known,
        organic_installs=organic.installs.organic,
        organic_purchases=organic.first_purchases.organic,
        field_ltv=retention.observed_ltv_per_user_field_usd,
        modeled_ltv=retention.incremental_ltv_per_user_usd,
        advertising_total=media.total_value_usd,
    )
    roi, roi_warnings = channel_roi(roi_request)
    warnings = _sort_warnings(
        [
            *organic_warnings,
            *retention_warnings,
            *media_warnings,
            *roi_warnings,
            *_structure_warnings(bundle),
            *_outcome_warnings(organic_known, organic, tracked_installs, tracked_purchases),
            *_cohort_size_warning(retention.field_cohort_size, tracked_installs, organic),
            *_budget_warnings(bundle),
        ]
    )
    cpi = _unit_block(
        raw_cost,
        organic.installs.organic.point if organic.installs.organic else None,
        float(tracked_installs),
        "installs",
        organic_known,
    )
    cpftp = _unit_block(
        raw_cost,
        organic.first_purchases.organic.point if organic.first_purchases.organic else None,
        float(tracked_purchases),
        "first_purchases",
        organic_known,
    )
    attendees = sum(row.attendees for row in bundle.attendance)
    engaged = sum(row.engaged for row in bundle.attendance)
    leads = sum(row.leads for row in bundle.attendance)
    report = ChannelReport(
        package_version=__version__,
        input_fingerprint=fingerprint(bundle),
        assumptions=Assumptions(
            currency="USD",
            dataset_label=config.dataset_label,
            dataset_note=config.dataset_note,
            synthetic=config.synthetic,
            halo_multiplier=config.halo_multiplier,
            confidence_z=config.confidence_z,
            organic_method=config.organic_method,
            organic_methodology=ORGANIC_METHODOLOGY,
            cpi_allocation="fully_loaded_and_blended",
            cpi_reading=CPI_READING,
            retention_horizons_days=list(config.retention_horizons_days),
            cpm_benchmarks_usd=dict(config.cpm_benchmarks_usd),
            impressions_per_mention=dict(config.impressions_per_mention),
            contribution_margin=config.contribution_margin,
            default_aov_usd=config.default_aov_usd,
            arpu_per_active_day_usd=config.arpu_per_active_day_usd,
            ltv_horizon_days=config.ltv_horizon_days,
            include_ave_in_roi=config.include_ave_in_roi,
            event_budget_cap_usd=config.event_budget_cap_usd,
            active_day_model=ACTIVE_DAY_MODEL,
            advertising_value_note=AVE_NOTE,
            payback_note=PAYBACK_NOTE,
            variance_model=VARIANCE_MODEL,
            limitations=list(LIMITATIONS),
        ),
        inputs_summary=InputsSummary(
            events=len(bundle.events),
            attendance_rows=len(bundle.attendance),
            tracked_rows=len(bundle.tracked),
            baseline_rows=len(bundle.baselines),
            retention_rows=len(bundle.retention),
            media_rows=len(bundle.media),
            total_cost_usd=money(raw_cost) or 0.0,
            tracked_installs=tracked_installs,
            tracked_first_purchases=tracked_purchases,
            tracked_first_purchase_revenue_usd=money(tracked_revenue) or 0.0,
            attendees=attendees,
            engaged=engaged,
            leads=leads,
            cost_per_attendee_usd=money(safe_div(raw_cost, attendees)),
            cost_per_engaged_usd=money(safe_div(raw_cost, engaged)),
        ),
        events=_event_rows(bundle, organic, raw_tracked=_tracked_by_event(bundle)),
        cpi=cpi,
        cpftp=cpftp,
        organic_split=organic,
        retention=retention,
        advertising_value=media,
        roi=roi,
        warnings=warnings,
    )
    return report.model_copy(update={"narrative": build_narrative(report)})


def fingerprint(bundle: ChannelBundle) -> str:
    """Order-independent hash of the validated inputs."""
    payload = bundle.model_dump(mode="json")
    for key in (
        "events",
        "attendance",
        "tracked",
        "baselines",
        "retention",
        "media",
        "objectives",
        "surveys",
        "survey_themes",
        "logistics",
        "demographics",
        "exhibitors",
        "plans",
    ):
        payload[key] = sorted(
            payload[key],
            key=lambda row: json.dumps(row, sort_keys=True, separators=(",", ":")),
        )
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _roi_request(
    bundle: ChannelBundle,
    *,
    raw_cost: float,
    tracked_installs: int,
    tracked_purchases: int,
    tracked_revenue: float,
    organic_known: bool,
    organic_installs,
    organic_purchases,
    field_ltv: float | None,
    modeled_ltv: float | None,
    advertising_total: float,
) -> ChannelRoiRequest:
    if organic_known and organic_installs is not None and organic_purchases is not None:
        installs = organic_installs.point
        installs_low = organic_installs.low
        installs_high = organic_installs.high
        purchases = organic_purchases.point
        purchases_low = organic_purchases.low
        purchases_high = organic_purchases.high
    else:
        installs = installs_low = installs_high = 0
        purchases = purchases_low = purchases_high = 0
    return ChannelRoiRequest(
        cost_usd=raw_cost,
        tracked_first_purchase_revenue_usd=tracked_revenue,
        tracked_first_purchases=tracked_purchases,
        tracked_installs=tracked_installs,
        organic_known=organic_known,
        organic_installs=installs,
        organic_installs_low=installs_low,
        organic_installs_high=installs_high,
        organic_first_purchases=purchases,
        organic_first_purchases_low=purchases_low,
        organic_first_purchases_high=purchases_high,
        field_ltv_per_user_usd=field_ltv,
        modeled_incremental_ltv_per_user_usd=modeled_ltv,
        advertising_value_usd=advertising_total,
        contribution_margin=bundle.config.contribution_margin,
        default_aov_usd=bundle.config.default_aov_usd,
        ltv_horizon_days=bundle.config.ltv_horizon_days,
        include_ave_in_roi=bundle.config.include_ave_in_roi,
    )


def _unit_block(
    cost: float,
    organic_count: float | None,
    inorganic_count: float,
    outcome: str,
    organic_known: bool,
) -> UnitCostBlock:
    organic_known_count = organic_count if organic_known else None
    blended_count = None
    if organic_known_count is not None:
        blended_count = organic_known_count + inorganic_count
    return UnitCostBlock(
        organic=UnitCost(
            outcome=outcome,
            outcome_count=organic_known_count,
            cost_usd=money(cost) or 0.0,
            unit_cost_usd=money(safe_div(cost, organic_known_count or 0)),
            allocation="fully_loaded",
            formula=f"total_cost_usd / organic_{outcome}, fully loaded",
        ),
        inorganic=UnitCost(
            outcome=outcome,
            outcome_count=inorganic_count,
            cost_usd=money(cost) or 0.0,
            unit_cost_usd=money(safe_div(cost, inorganic_count)),
            allocation="fully_loaded",
            formula=f"total_cost_usd / tracked_{outcome}, fully loaded",
        ),
        blended=UnitCost(
            outcome=outcome,
            outcome_count=blended_count,
            cost_usd=money(cost) or 0.0,
            unit_cost_usd=money(safe_div(cost, blended_count or 0)),
            allocation="blended",
            formula=f"total_cost_usd / (organic_{outcome} + tracked_{outcome})",
        ),
        reading=CPI_READING,
    )


def _event_rows(
    bundle: ChannelBundle, organic, raw_tracked: dict[str, dict[str, float]]
) -> list[EventSummary]:
    attendance = {row.event_id: row for row in bundle.attendance}
    organic_index = {(row.event_id, row.metric): row for row in organic.by_event}
    summaries: list[EventSummary] = []
    for event in sorted(bundle.events, key=lambda item: (item.start_date, item.event_id)):
        tracked = raw_tracked[event.event_id]
        install_row = organic_index[(event.event_id, "installs")]
        purchase_row = organic_index[(event.event_id, "first_purchases")]
        organic_installs = None if install_row.organic is None else install_row.organic.point
        organic_purchases = None if purchase_row.organic is None else purchase_row.organic.point
        cost = event.costs.total_usd
        headcount = attendance[event.event_id]
        summaries.append(
            EventSummary(
                event_id=event.event_id,
                name=event.name,
                event_type=event.event_type,
                region=event.region,
                start_date=event.start_date,
                end_date=event.end_date,
                cost_usd=money(cost) or 0.0,
                attendees=headcount.attendees,
                engaged=headcount.engaged,
                leads=headcount.leads,
                tracked_installs=int(tracked["installs"]),
                tracked_first_purchases=int(tracked["first_purchases"]),
                tracked_first_purchase_revenue_usd=money(tracked["revenue"]) or 0.0,
                organic_installs=organic_installs,
                organic_first_purchases=organic_purchases,
                blended_cpi_usd=_blended_unit(cost, tracked["installs"], organic_installs),
                blended_cpftp_usd=_blended_unit(
                    cost, tracked["first_purchases"], organic_purchases
                ),
                budget_cap_usd=bundle.config.event_budget_cap_usd,
                over_budget=_exceeds_budget(cost, bundle.config.event_budget_cap_usd),
            )
        )
    return summaries


def _blended_unit(cost: float, tracked: float, organic: float | None) -> float | None:
    if organic is None:
        return None
    return money(safe_div(cost, tracked + organic))


def _tracked_by_event(bundle: ChannelBundle) -> dict[str, dict[str, float]]:
    totals: dict[str, dict[str, float]] = {
        event.event_id: {"installs": 0, "first_purchases": 0, "revenue": 0.0}
        for event in bundle.events
    }
    for row in bundle.tracked:
        bucket = totals[row.event_id]
        bucket["installs"] += row.installs
        bucket["first_purchases"] += row.first_purchases
        bucket["revenue"] += row.first_purchase_revenue_usd
    return totals


def _exceeds_budget(cost: float, cap: float | None) -> bool:
    return cap is not None and cost > cap


def _budget_warnings(bundle: ChannelBundle) -> list[WarningItem]:
    cap = bundle.config.event_budget_cap_usd
    if cap is None:
        return []
    warnings: list[WarningItem] = []
    for event in sorted(bundle.events, key=lambda item: item.event_id):
        total = event.costs.total_usd
        if not _exceeds_budget(total, cap):
            continue
        warnings.append(
            WarningItem(
                code="event_over_budget",
                event_id=event.event_id,
                message=(
                    f"{event.name} costs ${total:,.2f}, which is above the "
                    f"${cap:,.2f} per-event budget cap."
                ),
            )
        )
    return warnings


def _structure_warnings(bundle: ChannelBundle) -> list[WarningItem]:
    warnings: list[WarningItem] = []
    by_region: dict[str, list] = defaultdict(list)
    for event in bundle.events:
        by_region[event.region].append(event)
    for region, group in sorted(by_region.items()):
        if len(group) < 2:
            continue
        ids = sorted(event.event_id for event in group)
        names = " and ".join(ids) if len(ids) == 2 else ", ".join(ids)
        warnings.append(
            WarningItem(
                code="shared_region_variance_assumed_independent",
                message=(
                    f"Events {names} share region {region}. Rolled-up intervals assume "
                    "independent counts, so the combined interval can be too narrow."
                ),
            )
        )
        ordered = sorted(group, key=lambda event: (event.start_date, event.event_id))
        for index, left in enumerate(ordered):
            for right in ordered[index + 1 :]:
                overlaps = left.start_date <= right.end_date and right.start_date <= left.end_date
                if overlaps:
                    warnings.append(
                        WarningItem(
                            code="overlapping_events_same_region",
                            message=(
                                f"{left.event_id} and {right.event_id} overlap in region {region}. "
                                "Their baseline windows may count the same people twice."
                            ),
                        )
                    )
    return warnings


def _outcome_warnings(
    organic_known, organic, tracked_installs: int, tracked_purchases: int
) -> list[WarningItem]:
    warnings: list[WarningItem] = []
    if (
        organic_known
        and organic.installs.organic is not None
        and organic.installs.organic.point == 0
    ):
        warnings.append(
            WarningItem(
                code="zero_organic_outcomes",
                message="Estimated organic installs are 0, so organic CPI is undefined.",
                metric="installs",
            )
        )
    if (
        organic_known
        and organic.first_purchases.organic is not None
        and organic.first_purchases.organic.point == 0
    ):
        warnings.append(
            WarningItem(
                code="zero_organic_outcomes",
                message="Estimated organic first purchases are 0, so organic CPFTP is undefined.",
                metric="first_purchases",
            )
        )
    if tracked_installs == 0:
        warnings.append(
            WarningItem(
                code="zero_inorganic_outcomes",
                message="Tracked installs are 0, so inorganic CPI is undefined.",
                metric="installs",
            )
        )
    if tracked_purchases == 0:
        warnings.append(
            WarningItem(
                code="zero_inorganic_outcomes",
                message="Tracked first purchases are 0, so inorganic CPFTP is undefined.",
                metric="first_purchases",
            )
        )
    return warnings


def _cohort_size_warning(
    field_size: int | None, tracked_installs: int, organic
) -> list[WarningItem]:
    if field_size is None or organic.installs.organic is None:
        return []
    blended = tracked_installs + organic.installs.organic.point
    if blended <= 0:
        return []
    gap = abs(field_size - blended) / blended
    if gap <= 0.05:
        return []
    return [
        WarningItem(
            code="field_cohort_size_differs_from_blended_installs",
            message=(
                f"The field retention cohort has {field_size} users and blended installs are "
                f"{blended:.4f}. Organic-inclusive ROI applies the cohort LTV per user to every "
                "blended install, which assumes the cohort represents those acquisitions."
            ),
        )
    ]


def _sort_warnings(warnings: list[WarningItem]) -> list[WarningItem]:
    ordered = sorted(
        warnings, key=lambda item: (item.code, item.event_id or "", item.metric or "", item.message)
    )
    unique: list[WarningItem] = []
    seen: set[tuple[str, str, str, str]] = set()
    for item in ordered:
        key = (item.code, item.event_id or "", item.metric or "", item.message)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique

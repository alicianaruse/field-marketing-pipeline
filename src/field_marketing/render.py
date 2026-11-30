"""JSON and Markdown renderings of a channel report."""

import json

from field_marketing.narrative import _count, _money, _pct, _rate
from field_marketing.results import ChannelReport, CountEstimate, RoiView


def render_json(report: ChannelReport) -> str:
    payload = report.model_dump(mode="json")
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def render_markdown(report: ChannelReport) -> str:
    summary = report.inputs_summary
    assumptions = report.assumptions
    lines: list[str] = [
        "# Field marketing channel report",
        "",
        f"Currency: USD. Dataset: {assumptions.dataset_label}. "
        f"Fingerprint: `{report.input_fingerprint}`. "
        f"Schema: {report.report_schema_version}. Package: {report.package_version}.",
        "",
        assumptions.dataset_note,
        "",
        "## Reading",
        "",
    ]
    lines.extend(f"- {sentence}" for sentence in report.narrative)
    lines.extend(
        [
            "",
            "## Assumptions",
            "",
            f"- Halo multiplier: {assumptions.halo_multiplier}",
            f"- Confidence z: {assumptions.confidence_z}",
            f"- Organic method: {assumptions.organic_method}",
            f"- Contribution margin: {assumptions.contribution_margin}",
            f"- ARPU per active day: {_money(assumptions.arpu_per_active_day_usd)}",
            f"- LTV horizon: {assumptions.ltv_horizon_days} days",
            "- Advertising value in ROI: " + ("yes" if assumptions.include_ave_in_roi else "no"),
            "- Per-event budget cap: "
            + (
                "none"
                if assumptions.event_budget_cap_usd is None
                else _money(assumptions.event_budget_cap_usd)
            ),
            f"- CPM benchmarks (USD): {_benchmarks(assumptions.cpm_benchmarks_usd)}",
            "",
            assumptions.organic_methodology,
            "",
            assumptions.active_day_model,
            "",
            assumptions.advertising_value_note,
            "",
            assumptions.payback_note,
            "",
            "### Limitations",
            "",
        ]
    )
    lines.extend(f"- {item}" for item in assumptions.limitations)
    lines.extend(
        [
            "",
            "## Cost and reach",
            "",
            f"- Events: {summary.events}",
            f"- Total cost: {_money(summary.total_cost_usd)}",
            f"- Attendees: {summary.attendees:,} ({_money(summary.cost_per_attendee_usd)} per attendee)",
            f"- Engaged: {summary.engaged:,} ({_money(summary.cost_per_engaged_usd)} per engaged person)",
            f"- Leads: {summary.leads:,}",
            "",
            "## CPI and CPFTP",
            "",
            assumptions.cpi_reading,
            "",
            _unit_table(report),
            "",
            "## Organic and inorganic split",
            "",
            f"Variance model: `{report.organic_split.variance_model}`. "
            f"Install method: `{report.organic_split.installs.method}`. "
            f"First-purchase method: `{report.organic_split.first_purchases.method}`.",
            "",
            "| Outcome | Tracked | Organic point | Unfloored interval | Confidence |",
            "| --- | ---: | ---: | --- | --- |",
            _organic_row("Installs", report.organic_split.installs),
            _organic_row("First purchases", report.organic_split.first_purchases),
            "",
            "Tracked counts are observed. Organic points are floored at zero. Intervals are not.",
            "",
            "| Event | Metric | Method | Baseline | Tracked | Organic point | Interval |",
            "| --- | --- | --- | --- | ---: | ---: | --- |",
        ]
    )
    for row in report.organic_split.by_event:
        baseline = row.baseline_region or "n/a"
        role = row.baseline_role or "n/a"
        lines.append(
            "| "
            + " | ".join(
                [
                    row.event_id,
                    row.metric,
                    row.method or "n/a",
                    f"{baseline} ({role})",
                    _count(row.tracked),
                    _count(None if row.organic is None else row.organic.point),
                    _span(row.organic),
                ]
            )
            + " |"
        )
    lines.extend(["", "## Retention", "", report.retention.active_day_model, ""])
    lines.append(
        "| Horizon | Field | Baseline | Other channel | Difference | Interval | Confidence |"
    )
    lines.append("| --- | ---: | ---: | ---: | ---: | --- | --- |")
    for row in report.retention.horizons:
        lines.append(
            "| "
            + " | ".join(
                [
                    f"D{row.day}",
                    _pct(row.field_rate),
                    _pct(row.baseline_rate),
                    _pct(row.other_channel_rate),
                    _pct(row.difference_vs_baseline),
                    _rate_span(row.difference_low, row.difference_high),
                    row.confidence,
                ]
            )
            + " |"
        )
    retention = report.retention
    lines.extend(
        [
            "",
            f"- Field cohort size: {_count(retention.field_cohort_size)}",
            f"- Baseline cohort size: {_count(retention.baseline_cohort_size)}",
            f"- Other channel ({retention.other_channel_label or 'n/a'}) size: "
            f"{_count(retention.other_channel_cohort_size)}",
            f"- Expected active days, field: {_rate(retention.expected_active_days_field)}",
            f"- Expected active days, baseline: {_rate(retention.expected_active_days_baseline)}",
            f"- Incremental LTV from the retention gap: "
            f"{_money(retention.incremental_ltv_per_user_usd)} per user "
            f"({retention.incremental_ltv_basis}), "
            f"{_money(retention.modeled_incremental_ltv_total_usd)} on the field cohort",
            f"- Observed LTV per field user: {_money(retention.observed_ltv_per_user_field_usd)}",
            f"- Observed LTV per baseline user: {_money(retention.observed_ltv_per_user_baseline_usd)}",
            f"- Observed LTV difference: {_money(retention.observed_ltv_difference_per_user_usd)} per user",
            "",
            "The retention-gap LTV is the modeled active-day difference. "
            "The observed LTV difference also includes spend that is not explained by the retention curve. "
            "Organic-inclusive ROI uses observed gross LTV per acquired user when that revenue is present, "
            "because that is the comparable 'value of users this channel acquired' figure.",
            "",
            "## Advertising value",
            "",
            report.advertising_value.estimate_note,
            "",
            f"Total estimated advertising value: {_money(report.advertising_value.total_value_usd)} "
            f"on {report.advertising_value.total_impressions:,} impressions "
            f"and {report.advertising_value.mention_count:,} mentions.",
            "",
            "| Mention | Outlet | Type | Impressions | Estimated inputs | CPM | Value |",
            "| --- | --- | --- | ---: | --- | ---: | ---: |",
        ]
    )
    for line in report.advertising_value.lines:
        lines.append(
            "| "
            + " | ".join(
                [
                    line.mention_id,
                    line.outlet.replace("|", "/"),
                    line.source_type,
                    f"{line.impressions:,}",
                    "yes" if line.impressions_are_estimated else "no",
                    _money(line.cpm_usd),
                    _money(line.value_usd),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## Return on channel cost",
            "",
            report.roi.scenario_note,
            "",
            report.roi.payback_note,
            "",
            f"Average order value: ${report.roi.aov_usd:,.4f} ({report.roi.aov_source}). "
            f"LTV used for the organic-inclusive view: "
            f"{_money(report.roi.ltv_per_acquired_user_usd)} ({report.roi.ltv_source}). "
            f"Day-0 first-purchase revenue: {_money(report.roi.day0_first_purchase_revenue_usd)}.",
            "",
            "| View | Revenue | ROAS | ROAS at organic low | ROAS at organic high | ROI | Payback |",
            "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
            _roi_row(report.roi.paid_only),
            _roi_row(report.roi.blended),
            _roi_row(report.roi.organic_inclusive),
            "",
            f"- Paid only: {report.roi.paid_only.formula}",
            f"- Blended: {report.roi.blended.formula}",
            f"- Organic inclusive: {report.roi.organic_inclusive.formula}",
            "",
            "## Events",
            "",
            "| Event | Type | Region | Cost | Budget | Tracked installs | Organic installs | Blended CPI | Tracked FTP | Organic FTP |",
            "| --- | --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for event in report.events:
        lines.append(
            "| "
            + " | ".join(
                [
                    event.name.replace("|", "/"),
                    event.event_type,
                    event.region,
                    _money(event.cost_usd),
                    (
                        "over cap"
                        if event.over_budget
                        else "no cap"
                        if event.budget_cap_usd is None
                        else "within cap"
                    ),
                    _count(event.tracked_installs),
                    _count(event.organic_installs),
                    _money(event.blended_cpi_usd),
                    _count(event.tracked_first_purchases),
                    _count(event.organic_first_purchases),
                ]
            )
            + " |"
        )
    lines.extend(["", "## Warnings", ""])
    if not report.warnings:
        lines.append("None.")
    else:
        for warning in report.warnings:
            where = ""
            if warning.event_id or warning.metric:
                where = f" ({warning.event_id or ''} {warning.metric or ''})".rstrip()
            lines.append(f"- `{warning.code}`{where}: {warning.message}")
    lines.append("")
    return "\n".join(lines)


def _unit_table(report: ChannelReport) -> str:
    header = "| Metric | Organic, fully loaded | Inorganic, fully loaded | Blended |"
    rule = "| --- | ---: | ---: | ---: |"
    return "\n".join(
        [
            header,
            rule,
            _unit_line("CPI", report.cpi),
            _unit_line("CPFTP", report.cpftp),
        ]
    )


def _unit_line(label: str, block) -> str:
    return (
        f"| {label} | {_money(block.organic.unit_cost_usd)} | "
        f"{_money(block.inorganic.unit_cost_usd)} | {_money(block.blended.unit_cost_usd)} |"
    )


def _organic_row(label: str, breakdown) -> str:
    organic = breakdown.organic
    return (
        f"| {label} | {_count(breakdown.tracked_total)} | "
        f"{_count(None if organic is None else organic.point)} | {_span(organic)} | "
        f"{'unknown' if organic is None else organic.confidence} |"
    )


def _roi_row(view: RoiView) -> str:
    return (
        f"| {view.name} | {_money(view.revenue_usd)} | {_rate(view.roas)} | "
        f"{_rate(view.roas_at_organic_low)} | {_rate(view.roas_at_organic_high)} | "
        f"{_rate(view.roi)} | {_payback(view)} |"
    )


def _payback(view: RoiView) -> str:
    if view.pays_back_within_horizon is True and view.payback_days is not None:
        return f"{view.payback_days:.2f} days"
    if view.pays_back_within_horizon is False:
        return "does not pay back"
    return "n/a"


def _span(estimate: CountEstimate | None) -> str:
    if estimate is None:
        return "unknown"
    return f"{_count(estimate.low)} to {_count(estimate.high)}"


def _rate_span(low: float | None, high: float | None) -> str:
    if low is None or high is None:
        return "n/a"
    return f"{_pct(low)} to {_pct(high)}"


def _benchmarks(values: dict[str, float]) -> str:
    return ", ".join(f"{key} {_money(value)}" for key, value in values.items())

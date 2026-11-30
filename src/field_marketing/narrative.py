"""Short, deterministic reading of a report. Numbers come from the report itself."""

from field_marketing.results import ChannelReport, CountEstimate


def build_narrative(report: ChannelReport) -> list[str]:
    summary = report.inputs_summary
    synthetic = "synthetic example " if report.assumptions.synthetic else ""
    lines = [
        (
            f"This {synthetic}field-marketing report covers {summary.events} events and "
            f"{_money(summary.total_cost_usd)} of cost. All money is USD. "
            f"{_budget_sentence(report)}"
        ),
        _organic_sentence(report),
        _unit_cost_sentence(report),
        _retention_sentence(report),
        _advertising_sentence(report),
        _roi_sentence(report),
    ]
    if report.warnings:
        codes = ", ".join(item.code for item in report.warnings)
        lines.append(f"Warnings on this run: {codes}.")
    return lines


def _budget_sentence(report: ChannelReport) -> str:
    cap = report.assumptions.event_budget_cap_usd
    if cap is None:
        return "No per-event budget cap is set."
    over = [event.event_id for event in report.events if event.over_budget]
    if not over:
        return f"Every event is within the {_money(cap)} per-event budget cap."
    listed = ", ".join(over)
    if len(over) == 1:
        return f"1 event exceeds the {_money(cap)} per-event budget cap: {listed}."
    return f"{len(over)} events exceed the {_money(cap)} per-event budget cap: {listed}."


def _organic_sentence(report: ChannelReport) -> str:
    installs = report.organic_split.installs
    purchases = report.organic_split.first_purchases
    halo = report.assumptions.halo_multiplier
    if installs.organic is None or purchases.organic is None:
        return (
            "Organic lift is unknown because at least one outcome is missing a baseline. "
            "Unknown is not the same as zero. Use the paid-only view."
        )
    return (
        f"Tracked installs are {_count(installs.tracked_total)} and estimated organic installs "
        f"are {_interval(installs.organic)}. Tracked first purchases are "
        f"{_count(purchases.tracked_total)} and estimated organic first purchases are "
        f"{_interval(purchases.organic)}. Halo multiplier is {halo}. "
        "The organic point is floored at zero; the interval is not."
    )


def _unit_cost_sentence(report: ChannelReport) -> str:
    return (
        f"Fully loaded inorganic CPI is {_money(report.cpi.inorganic.unit_cost_usd)} and "
        f"fully loaded organic CPI is {_money(report.cpi.organic.unit_cost_usd)}. "
        f"Blended CPI is {_money(report.cpi.blended.unit_cost_usd)}. "
        f"Fully loaded inorganic CPFTP is {_money(report.cpftp.inorganic.unit_cost_usd)}, "
        f"organic CPFTP is {_money(report.cpftp.organic.unit_cost_usd)}, and blended CPFTP is "
        f"{_money(report.cpftp.blended.unit_cost_usd)}. "
        "The fully loaded figures are alternative readings of the same spend, not additive."
    )


def _retention_sentence(report: ChannelReport) -> str:
    retention = report.retention
    by_day = {row.day: row for row in retention.horizons}
    bits = []
    for day in sorted(by_day):
        row = by_day[day]
        if row.difference_vs_baseline is None:
            bits.append(f"D{day} difference is unknown")
        else:
            bits.append(
                f"D{day} field {_pct(row.field_rate)} vs baseline {_pct(row.baseline_rate)} "
                f"(difference {_pct(row.difference_vs_baseline)}, {row.confidence})"
            )
    ltv = _money(retention.incremental_ltv_per_user_usd)
    return (
        "Retention versus baseline: "
        + "; ".join(bits)
        + f". Incremental LTV implied by the retention-rate gap is {ltv} per field user "
        f"({retention.incremental_ltv_basis})."
    )


def _advertising_sentence(report: ChannelReport) -> str:
    included = (
        "included in ROI" if report.advertising_value.included_in_roi else "excluded from ROI"
    )
    return (
        f"Advertising value equivalency is {_money(report.advertising_value.total_value_usd)}. "
        f"This is an estimate from impressions and CPM benchmarks, and it is {included}."
    )


def _roi_sentence(report: ChannelReport) -> str:
    roi = report.roi
    return (
        f"Paid-only ROAS is {_rate(roi.paid_only.roas)} on tracked first purchases "
        f"({_payback(roi.paid_only.payback_days, roi.paid_only.pays_back_within_horizon)}). "
        f"Blended ROAS is {_rate(roi.blended.roas)} "
        f"({_payback(roi.blended.payback_days, roi.blended.pays_back_within_horizon)}). "
        f"Organic-inclusive ROAS is {_rate(roi.organic_inclusive.roas)} using {roi.ltv_source} "
        f"({_payback(roi.organic_inclusive.payback_days, roi.organic_inclusive.pays_back_within_horizon)}). "
        "Compare paid-only with channels that count only tracked conversions, and "
        "organic-inclusive with channels that claim the full value of acquired users."
    )


def _interval(estimate: CountEstimate) -> str:
    return (
        f"{_count(estimate.point)} with unfloored interval {_count(estimate.low)} to "
        f"{_count(estimate.high)} ({estimate.confidence}, {estimate.direction})"
    )


def _payback(span: float | None, pays: bool | None) -> str:
    if pays is True and span == 0:
        return "pays back on day 0"
    if pays is True and span is not None:
        return f"payback {span:.2f} days"
    if pays is False:
        return "does not pay back within the horizon"
    return "payback unknown"


def _money(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"${value:,.2f}"


def _count(value: float | None) -> str:
    if value is None:
        return "n/a"
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    return f"{value:,.4f}"


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.2f}%"


def _rate(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.6f}"

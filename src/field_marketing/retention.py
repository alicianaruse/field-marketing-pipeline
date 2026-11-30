"""Retention versus a baseline cohort, and the LTV that gap implies."""

import math

from field_marketing.methodology import ACTIVE_DAY_MODEL
from field_marketing.numbers import classify_interval, money, rate
from field_marketing.results import RetentionHorizon, RetentionResult, WarningItem
from field_marketing.schemas import RetentionCohort


def retention_effect(
    cohorts: list[RetentionCohort],
    *,
    horizons: list[int],
    arpu_per_active_day_usd: float,
    confidence_z: float,
) -> tuple[RetentionResult, list[WarningItem]]:
    warnings: list[WarningItem] = []
    if not cohorts:
        warnings.append(
            WarningItem(
                code="no_retention_cohorts",
                message="No retention cohorts were provided, so retention lift and modeled LTV are unknown.",
            )
        )
    field = _pool([row for row in cohorts if row.source == "field"])
    baseline = _pool([row for row in cohorts if row.source == "baseline"])
    other = _pool([row for row in cohorts if row.source == "other_channel"])
    if cohorts and field is None:
        warnings.append(
            WarningItem(
                code="no_field_cohort",
                message="Retention rows exist but none have source=field.",
            )
        )
    if cohorts and baseline is None:
        warnings.append(
            WarningItem(
                code="no_baseline_cohort",
                message="No baseline retention cohort was provided, so the retention difference is unknown.",
            )
        )

    horizon_rows: list[RetentionHorizon] = []
    field_rates: dict[int, float] = {}
    baseline_rates: dict[int, float] = {}
    for day in horizons:
        field_rate = _rate(field, day)
        baseline_rate = _rate(baseline, day)
        other_rate = _rate(other, day)
        if field_rate is not None:
            field_rates[day] = field_rate
        if baseline_rate is not None:
            baseline_rates[day] = baseline_rate
        difference = None
        low = None
        high = None
        standard_error = None
        confidence = "unknown"
        direction = "unknown"
        if (
            field is not None
            and baseline is not None
            and field_rate is not None
            and baseline_rate is not None
        ):
            difference = field_rate - baseline_rate
            standard_error = _proportion_se(field_rate, field.size, baseline_rate, baseline.size)
            low = difference - confidence_z * standard_error
            high = difference + confidence_z * standard_error
            confidence, direction = classify_interval(low, high, difference)
        horizon_rows.append(
            RetentionHorizon(
                day=day,
                field_rate=rate(field_rate),
                baseline_rate=rate(baseline_rate),
                other_channel_rate=rate(other_rate),
                difference_vs_baseline=rate(difference),
                difference_low=rate(low),
                difference_high=rate(high),
                standard_error=rate(standard_error),
                confidence=confidence,  # type: ignore[arg-type]
                direction=direction,  # type: ignore[arg-type]
            )
        )

    active_field = _active_days(field_rates, horizons) if field is not None else None
    active_baseline = _active_days(baseline_rates, horizons) if baseline is not None else None
    modeled = None
    modeled_total = None
    if active_field is not None and active_baseline is not None:
        modeled = (active_field - active_baseline) * arpu_per_active_day_usd
        if field is not None:
            modeled_total = modeled * field.size

    observed_field = _ltv(field)
    observed_baseline = _ltv(baseline)
    observed_other = _ltv(other)
    observed_diff = None
    if observed_field is not None and observed_baseline is not None:
        observed_diff = observed_field - observed_baseline

    if modeled is not None:
        basis = "modeled_from_retention_rate_difference"
        headline = modeled
    else:
        basis = "unavailable"
        headline = None

    other_label = None
    if other is not None:
        labels = sorted(
            {
                row.channel_label
                for row in cohorts
                if row.source == "other_channel" and row.channel_label
            }
        )
        other_label = ", ".join(labels) if labels else "other_channel"

    result = RetentionResult(
        horizons=horizon_rows,
        field_cohort_size=field.size if field else None,
        baseline_cohort_size=baseline.size if baseline else None,
        other_channel_cohort_size=other.size if other else None,
        other_channel_label=other_label,
        expected_active_days_field=rate(active_field),
        expected_active_days_baseline=rate(active_baseline),
        modeled_incremental_ltv_per_user_usd=money(modeled),
        modeled_incremental_ltv_total_usd=money(modeled_total),
        observed_ltv_per_user_field_usd=money(observed_field),
        observed_ltv_per_user_baseline_usd=money(observed_baseline),
        observed_ltv_per_user_other_channel_usd=money(observed_other),
        observed_ltv_difference_per_user_usd=money(observed_diff),
        incremental_ltv_per_user_usd=money(headline),
        incremental_ltv_basis=basis,
        arpu_per_active_day_usd=arpu_per_active_day_usd,
        active_day_model=ACTIVE_DAY_MODEL,
    )
    return result, warnings


class _Pooled:
    def __init__(self, size: int, retained: dict[int, int], revenue: float | None) -> None:
        self.size = size
        self.retained = retained
        self.revenue = revenue


def _pool(rows: list[RetentionCohort]) -> _Pooled | None:
    if not rows:
        return None
    size = sum(row.cohort_size for row in rows)
    days = {int(day) for row in rows for day in row.retained}
    retained = {day: sum(row.retained_on(day) for row in rows) for day in days}
    if all(row.cumulative_revenue_usd is None for row in rows):
        revenue = None
    else:
        revenue = sum(row.cumulative_revenue_usd or 0 for row in rows)
    return _Pooled(size, retained, revenue)


def _rate(pooled: _Pooled | None, day: int) -> float | None:
    if pooled is None or day not in pooled.retained or pooled.size == 0:
        return None
    return pooled.retained[day] / pooled.size


def _ltv(pooled: _Pooled | None) -> float | None:
    if pooled is None or pooled.revenue is None or pooled.size == 0:
        return None
    return pooled.revenue / pooled.size


def _proportion_se(p1: float, n1: int, p2: float, n2: int) -> float:
    return math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)


def _active_days(rates: dict[int, float], horizons: list[int]) -> float:
    active = 0.0
    previous = 0
    for day in sorted(horizons):
        active += (day - previous) * rates[day]
        previous = day
    return active

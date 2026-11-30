"""Organic lift from a baseline comparison, with tracked outcomes removed.

Gross incremental = (event rate - baseline rate) * event exposure * halo.
Organic point = max(0, gross incremental - tracked).
The interval is not floored.
"""

import math
from dataclasses import dataclass

from field_marketing.methodology import ORGANIC_METHODOLOGY, VARIANCE_MODEL
from field_marketing.numbers import classify_interval
from field_marketing.numbers import count as round_count
from field_marketing.numbers import rate as round_rate
from field_marketing.results import (
    CountEstimate,
    EventOrganic,
    OrganicMetricBreakdown,
    OrganicSplit,
    WarningItem,
)
from field_marketing.schemas import (
    BaselineObservation,
    Event,
    OrganicMethod,
    OutcomeMetric,
    TrackedConversion,
)

METRICS: tuple[OutcomeMetric, ...] = ("installs", "first_purchases")


@dataclass(frozen=True)
class Gauss:
    point: float
    standard_error: float

    def band(self, z: float) -> tuple[float, float]:
        half = z * self.standard_error
        return self.point - half, self.point + half


def estimate_organic_lift(
    events: list[Event],
    baselines: list[BaselineObservation],
    tracked: list[TrackedConversion],
    *,
    halo_multiplier: float,
    confidence_z: float,
    method: OrganicMethod,
) -> tuple[OrganicSplit, list[WarningItem]]:
    warnings: list[WarningItem] = []
    if halo_multiplier == 0:
        warnings.append(
            _warn(
                "halo_multiplier_is_zero",
                "halo_multiplier is 0, so gross incremental lift is forced to 0 before tracking is subtracted.",
            )
        )
    elif halo_multiplier > 2:
        warnings.append(
            _warn(
                "large_halo_multiplier",
                f"halo_multiplier is {halo_multiplier}, which dominates the organic estimate. "
                "Treat the result as a scenario, not a measurement.",
            )
        )
    warnings.extend(_duplicate_codes(tracked))
    warnings.extend(_window_and_region_warnings(events, baselines))

    by_key = {(row.event_id, row.metric, row.role): row for row in baselines}
    ordered = sorted(events, key=lambda event: (event.start_date, event.event_id))
    rows: list[EventOrganic] = []
    covered: dict[str, list[tuple[Gauss, float]]] = {metric: [] for metric in METRICS}

    for event in ordered:
        for metric in METRICS:
            tracked_count = _tracked_count(tracked, event.event_id, metric)
            event_row, baseline_row, used_method, problem = _select(
                by_key, event.event_id, metric, method
            )
            if problem or event_row is None or baseline_row is None or used_method is None:
                warnings.append(
                    _warn(
                        "missing_baseline",
                        f"No usable {method} baseline for {event.event_id} {metric} ({problem}). "
                        "Organic lift for this row is unknown, not zero.",
                        event_id=event.event_id,
                        metric=metric,
                    )
                )
                rows.append(
                    _empty_row(event, metric, tracked_count, event_row, baseline_row, used_method)
                )
                continue
            estimate = _incremental(event_row, baseline_row, halo_multiplier)
            if estimate.point < 0:
                warnings.append(
                    _warn(
                        "negative_incremental",
                        f"{event.event_id} {metric} is below its baseline. Organic is floored at 0 "
                        "and the negative gross incremental is reported unfloored.",
                        event_id=event.event_id,
                        metric=metric,
                    )
                )
            if tracked_count > estimate.point:
                warnings.append(
                    _warn(
                        "tracked_exceeds_incremental",
                        f"Tracked {metric} for {event.event_id} exceed gross incremental lift. "
                        "Organic is floored at 0. Tracking may include people who would have "
                        "converted anyway.",
                        event_id=event.event_id,
                        metric=metric,
                    )
                )
            organic = Gauss(estimate.point - tracked_count, estimate.standard_error)
            rows.append(
                EventOrganic(
                    event_id=event.event_id,
                    metric=metric,
                    method=used_method,
                    event_region=event.region,
                    baseline_region=baseline_row.region,
                    baseline_role=baseline_row.role,
                    event_observation_id=event_row.observation_id,
                    baseline_observation_id=baseline_row.observation_id,
                    event_rate=round_rate(event_row.count / event_row.exposure),
                    baseline_rate=round_rate(baseline_row.count / baseline_row.exposure),
                    exposure=event_row.exposure,
                    exposure_unit=event_row.exposure_unit,
                    tracked=float(tracked_count),
                    incremental=_as_count(estimate, confidence_z, floor_point=False),
                    organic=_as_count(organic, confidence_z, floor_point=True),
                )
            )
            covered[metric].append((estimate, float(tracked_count)))

    installs = _rollup("installs", ordered, tracked, covered["installs"], rows, confidence_z)
    purchases = _rollup(
        "first_purchases", ordered, tracked, covered["first_purchases"], rows, confidence_z
    )
    if installs.events_missing_baseline or purchases.events_missing_baseline:
        missing_ids = sorted({row.event_id for row in rows if row.organic is None})
        covered_events = len(ordered) - len(missing_ids)
        if covered_events == 0:
            warnings.append(
                _warn(
                    "organic_unknown",
                    "No event has a usable baseline, so channel organic lift is unknown.",
                )
            )
        else:
            warnings.append(
                _warn(
                    "partial_organic_coverage",
                    "Organic totals cover only events with a baseline: missing "
                    f"{missing_ids}. Their tracked outcomes stay in the inorganic total "
                    "and are not subtracted from other events.",
                )
            )
    split = OrganicSplit(
        halo_multiplier=halo_multiplier,
        confidence_z=confidence_z,
        variance_model=VARIANCE_MODEL,
        methodology=ORGANIC_METHODOLOGY,
        installs=installs,
        first_purchases=purchases,
        by_event=rows,
    )
    return split, warnings


def _incremental(
    event_row: BaselineObservation,
    baseline_row: BaselineObservation,
    halo: float,
) -> Gauss:
    if event_row.exposure_unit != baseline_row.exposure_unit:
        raise ValueError(
            f"exposure_unit mismatch for {event_row.event_id} {event_row.metric}: "
            f"{event_row.exposure_unit} vs {baseline_row.exposure_unit}"
        )
    event_rate = event_row.count / event_row.exposure
    baseline_rate = baseline_row.count / baseline_row.exposure
    point = (event_rate - baseline_rate) * event_row.exposure * halo
    variance = (event_row.count / event_row.exposure**2) + (
        baseline_row.count / baseline_row.exposure**2
    )
    standard_error = event_row.exposure * halo * math.sqrt(variance)
    return Gauss(point, standard_error)


def _rollup(
    metric: str,
    events: list[Event],
    tracked: list[TrackedConversion],
    covered: list[tuple[Gauss, float]],
    rows: list[EventOrganic],
    z: float,
) -> OrganicMetricBreakdown:
    tracked_total = float(sum(_tracked_count(tracked, event.event_id, metric) for event in events))
    missing = sum(1 for row in rows if row.metric == metric and row.organic is None)
    methods = sorted({row.method for row in rows if row.metric == metric and row.method})
    if not methods:
        method_name = "unavailable"
    elif len(methods) == 1:
        method_name = methods[0]
    else:
        method_name = "mixed"
    if not covered:
        return OrganicMetricBreakdown(
            metric=metric,
            tracked_total=tracked_total,
            tracked_subtracted=0,
            tracked_not_in_baseline=tracked_total,
            incremental=None,
            organic=None,
            method=method_name,
            events_covered=0,
            events_missing_baseline=missing,
        )
    point = sum(item.point for item, _tracked in covered)
    standard_error = math.sqrt(sum(item.standard_error**2 for item, _tracked in covered))
    incremental = Gauss(point, standard_error)
    tracked_subtracted = sum(tracked_count for _item, tracked_count in covered)
    organic = Gauss(point - tracked_subtracted, standard_error)
    return OrganicMetricBreakdown(
        metric=metric,
        tracked_total=tracked_total,
        tracked_subtracted=tracked_subtracted,
        tracked_not_in_baseline=tracked_total - tracked_subtracted,
        incremental=_as_count(incremental, z, floor_point=False),
        organic=_as_count(organic, z, floor_point=True),
        method=method_name,
        events_covered=len(covered),
        events_missing_baseline=missing,
    )


def _as_count(estimate: Gauss, z: float, *, floor_point: bool) -> CountEstimate:
    low, high = estimate.band(z)
    confidence, direction = classify_interval(low, high, estimate.point)
    shown = max(0.0, estimate.point) if floor_point else estimate.point
    return CountEstimate(
        point=round_count(shown) or 0.0,
        unfloored=round_count(estimate.point) or 0.0,
        low=round_count(low) or 0.0,
        high=round_count(high) or 0.0,
        standard_error=round_count(estimate.standard_error) or 0.0,
        confidence=confidence,  # type: ignore[arg-type]
        direction=direction,  # type: ignore[arg-type]
    )


def _select(
    by_key: dict[tuple[str, str, str], BaselineObservation],
    event_id: str,
    metric: str,
    method: OrganicMethod,
) -> tuple[BaselineObservation | None, BaselineObservation | None, str | None, str | None]:
    event_row = by_key.get((event_id, metric, "event"))
    control = by_key.get((event_id, metric, "control"))
    pre = by_key.get((event_id, metric, "pre"))
    if event_row is None:
        return None, None, None, "missing event-region observation"
    if method == "event_vs_control":
        if control is None:
            return event_row, None, None, "missing control observation"
        return event_row, control, "event_vs_control", None
    if method == "pre_post":
        if pre is None:
            return event_row, None, None, "missing pre observation"
        return event_row, pre, "pre_post", None
    if control is not None:
        return event_row, control, "event_vs_control", None
    if pre is not None:
        return event_row, pre, "pre_post", None
    return event_row, None, None, "missing control and pre observations"


def _tracked_count(rows: list[TrackedConversion], event_id: str, metric: str) -> int:
    matched = [row for row in rows if row.event_id == event_id]
    if metric == "installs":
        return sum(row.installs for row in matched)
    return sum(row.first_purchases for row in matched)


def _empty_row(
    event: Event,
    metric: str,
    tracked_count: int,
    event_row: BaselineObservation | None,
    baseline_row: BaselineObservation | None,
    used_method: str | None,
) -> EventOrganic:
    return EventOrganic(
        event_id=event.event_id,
        metric=metric,
        method=used_method,
        event_region=event.region,
        baseline_region=baseline_row.region if baseline_row else None,
        baseline_role=baseline_row.role if baseline_row else None,
        event_observation_id=event_row.observation_id if event_row else None,
        baseline_observation_id=baseline_row.observation_id if baseline_row else None,
        event_rate=None,
        baseline_rate=None,
        exposure=event_row.exposure if event_row else None,
        exposure_unit=event_row.exposure_unit if event_row else None,
        tracked=float(tracked_count),
        incremental=None,
        organic=None,
    )


def _duplicate_codes(rows: list[TrackedConversion]) -> list[WarningItem]:
    seen: dict[tuple[str, str], str] = {}
    warnings: list[WarningItem] = []
    reported: set[tuple[str, str]] = set()
    for row in rows:
        key = (row.source, row.code)
        if key in seen and key not in reported:
            reported.add(key)
            warnings.append(
                _warn(
                    "duplicate_tracking_code",
                    f"Tracking code {row.code} ({row.source}) appears on more than one row.",
                )
            )
        seen[key] = row.event_id
    return warnings


def _window_and_region_warnings(
    events: list[Event],
    baselines: list[BaselineObservation],
) -> list[WarningItem]:
    warnings: list[WarningItem] = []
    events_by_id = {event.event_id: event for event in events}
    for row in baselines:
        event = events_by_id.get(row.event_id)
        if event is None or row.role != "event":
            continue
        overlaps = row.window_start <= event.end_date and event.start_date <= row.window_end
        if not overlaps:
            warnings.append(
                _warn(
                    "baseline_window_outside_event",
                    f"Event-region window for {row.observation_id} does not overlap the event dates.",
                    event_id=event.event_id,
                    metric=row.metric,
                )
            )
    for row in baselines:
        event = events_by_id.get(row.event_id)
        if event is None or row.role != "control":
            continue
        if row.region == event.region:
            warnings.append(
                _warn(
                    "control_region_matches_event_region",
                    f"Control observation {row.observation_id} uses the event region {event.region}.",
                    event_id=event.event_id,
                    metric=row.metric,
                )
            )
    return warnings


def _warn(
    code: str,
    message: str,
    event_id: str | None = None,
    metric: str | None = None,
) -> WarningItem:
    return WarningItem(code=code, message=message, event_id=event_id, metric=metric)  # type: ignore[arg-type]

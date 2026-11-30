"""Post-event report: Cvent-style sections plus field-marketing estimates.

Insights and the repeat / adjust / stop verdict are rule-based. The same inputs
always produce the same sentences.
"""

from pydantic import BaseModel, ConfigDict, Field

from field_marketing.numbers import money, rate, safe_div
from field_marketing.pipeline import run_pipeline
from field_marketing.results import ChannelReport, EventSummary, RoiView
from field_marketing.roi import channel_roi
from field_marketing.schemas import (
    ChannelBundle,
    ChannelRoiRequest,
    DemographicSlice,
    Event,
    EventObjective,
    ExhibitorFeedback,
    LogisticsNote,
    SurveySummary,
    SurveyTheme,
)

_MODEL = ConfigDict(extra="forbid")

SOURCES = [
    {
        "title": "How to Create a Post-Event Report That Proves ROI",
        "author": "Hope Salvatori",
        "publisher": "Cvent",
        "date": "2024-08-15",
        "url": "https://www.cvent.com/en/blog/events/post-event-report",
        "used_for": (
            "Section order: event summary, marketing, logistics, attendance and registration "
            "(including attrition), sponsor and exhibitor notes, budget, and the ROI question "
            "of whether to repeat the event."
        ),
    },
    {
        "title": "Post-Event Report Metrics for Attendance, Engagement & ROI",
        "author": "fielddrive",
        "publisher": "fielddrive",
        "date": "2025",
        "url": "https://www.fielddrive.com/blog/post-event-report-metrics",
        "used_for": (
            "NPS is promoters minus detractors, reported with the response count. "
            "Survey response rate is completions divided by invitations. "
            "Financial ROI uses attributable value and is labeled separately from lead volume."
        ),
    },
    {
        "title": "How to Write a Post-Event Report: Template + Metrics to Include",
        "author": "Events.com",
        "publisher": "Events.com",
        "date": "2025",
        "url": "https://events.com/blog/post-event-report/",
        "used_for": ("Budget versus actual by cost category, and ROI as (value - cost) / cost."),
    },
]


class KpiResult(BaseModel):
    model_config = _MODEL

    objective_id: str
    name: str
    metric: str
    direction: str
    target: float
    actual: float | None
    variance: float | None
    status: str


class FunnelStage(BaseModel):
    model_config = _MODEL

    name: str
    count: float | None
    rate_from_previous: float | None
    note: str = ""


class SurveyBlock(BaseModel):
    model_config = _MODEL

    invitations: int
    responses: int
    response_rate: float | None
    promoters: int
    passives: int
    detractors: int
    nps: float | None
    satisfaction_mean: float | None
    would_return_rate: float | None
    themes: list[dict[str, str | int]]


class BudgetBlock(BaseModel):
    model_config = _MODEL

    currency: str = "USD"
    planned_usd: float | None
    actual_usd: float
    variance_usd: float | None
    variance_rate: float | None
    line_items_usd: dict[str, float]
    cap_usd: float | None
    over_cap: bool
    tracked_revenue_usd: float
    first_order_position: str
    organic_inclusive_position: str | None


class Insight(BaseModel):
    model_config = _MODEL

    code: str
    scope: str
    event_id: str | None = None
    severity: str
    message: str


class Recommendation(BaseModel):
    model_config = _MODEL

    code: str
    event_id: str | None = None
    action: str
    because: str


class EventPostEvent(BaseModel):
    model_config = _MODEL

    event_id: str
    name: str
    event_type: str
    region: str
    start_date: str
    end_date: str
    verdict: str
    verdict_score: float
    objectives: list[KpiResult]
    objectives_met: int
    objectives_scored: int
    registered: int
    attendees: int
    show_rate: float | None
    attrition_rate: float | None
    attendance_note: str
    engaged: int
    engagement_rate: float | None
    leads: int
    lead_rate: float | None
    demographics: list[dict[str, str | int]]
    survey: SurveyBlock | None
    funnel: list[FunnelStage]
    tracked_installs: int
    organic_installs: float | None
    organic_installs_low: float | None
    organic_installs_high: float | None
    organic_installs_confidence: str | None
    tracked_first_purchases: int
    organic_first_purchases: float | None
    organic_first_purchases_low: float | None
    organic_first_purchases_high: float | None
    organic_first_purchases_confidence: str | None
    media_mentions: int
    media_impressions: int
    advertising_value_usd: float
    logistics: dict[str, str | list[str]] | None
    exhibitor: dict[str, str] | None
    budget: BudgetBlock
    roi_paid_only: RoiView | None
    roi_blended: RoiView | None
    roi_organic_inclusive: RoiView | None
    what_worked: list[str]
    what_did_not: list[str]
    insights: list[Insight]
    recommendations: list[Recommendation]


class SeriesPostEvent(BaseModel):
    model_config = _MODEL

    event_count: int
    verdict: str
    verdict_score: float
    total_cost_usd: float
    planned_cost_usd: float | None
    attendees: int
    registered_for_show_rate: int
    attended_from_registration: int
    walk_up_attendees: int
    show_rate: float | None
    attrition_rate: float | None
    engaged: int
    engagement_rate: float | None
    leads: int
    tracked_installs: int
    organic_installs: float | None
    organic_installs_low: float | None
    organic_installs_high: float | None
    organic_installs_confidence: str | None
    tracked_first_purchases: int
    organic_first_purchases: float | None
    organic_first_purchases_confidence: str | None
    survey: SurveyBlock | None
    objectives_met: int
    objectives_scored: int
    events_over_cap: int
    budget_cap_usd: float | None
    advertising_value_usd: float
    tracked_revenue_usd: float
    first_order_position: str
    roi_paid_only: RoiView
    roi_blended: RoiView
    roi_organic_inclusive: RoiView
    funnel: list[FunnelStage]


class PostEventReport(BaseModel):
    """Stakeholder post-event report. Money is USD. Organic figures are estimates."""

    model_config = _MODEL

    report_schema_version: str = "1"
    package_version: str
    currency: str = "USD"
    dataset_label: str
    synthetic: bool
    input_fingerprint: str
    focused_event_id: str | None = None
    series: SeriesPostEvent
    events: list[EventPostEvent]
    insights: list[Insight]
    recommendations: list[Recommendation]
    sources: list[dict[str, str]] = Field(default_factory=lambda: [dict(row) for row in SOURCES])
    rule_notes: list[str]


def build_post_event_report(
    bundle: ChannelBundle,
    channel: ChannelReport | None = None,
    event_id: str | None = None,
) -> PostEventReport:
    """Build the post-event report. Pass a channel report to avoid computing it twice."""
    if event_id is not None and event_id not in {event.event_id for event in bundle.events}:
        raise ValueError(f"unknown event_id {event_id}")
    report = channel if channel is not None else run_pipeline(bundle)
    events = [_event_report(bundle, report, summary) for summary in report.events]
    series = _series_report(bundle, report, events)
    insights = _sort_insights(
        [*series_insights(series, report), *(item for event in events for item in event.insights)]
    )
    recommendations = _sort_recommendations(
        [
            *series_recommendations(series),
            *(item for event in events for item in event.recommendations),
        ]
    )
    if event_id is not None:
        events = [event for event in events if event.event_id == event_id]
        insights = [item for item in insights if item.event_id in {None, event_id}]
        recommendations = [item for item in recommendations if item.event_id in {None, event_id}]
    return PostEventReport(
        package_version=report.package_version,
        dataset_label=report.assumptions.dataset_label,
        synthetic=report.assumptions.synthetic,
        input_fingerprint=report.input_fingerprint,
        focused_event_id=event_id,
        series=series,
        events=events,
        insights=insights,
        recommendations=recommendations,
        rule_notes=list(RULE_NOTES),
    )


def run_post_event_report(bundle: ChannelBundle, event_id: str | None = None) -> PostEventReport:
    return build_post_event_report(bundle, event_id=event_id)


RULE_NOTES = [
    "Show rate is attendees divided by pre-registrations. Attrition is 1 minus that rate, matching Cvent's no-show reading. It is omitted when nobody pre-registered.",
    "If attendees exceed pre-registrations, attrition is 0 and the extra people are walk-ups.",
    "Series show rate uses only events that took pre-registrations. Walk-up events are counted in attendance, not in that rate.",
    "NPS is (promoters - detractors) / responses, on a -100 to 100 scale. Promoters are scores 9-10, passives 7-8, detractors 0-6. The response count is always shown.",
    "A survey response rate under 20% marks NPS as directional.",
    "An objective with direction at_least is met when actual >= target. at_most is met when actual <= target.",
    "Budget variance is actual cost minus the planned budget. The per-event cap is a separate check.",
    "First-order position compares tracked first-purchase revenue with cost. Organic-inclusive position uses the channel's organic-inclusive view and is an estimate.",
    "Verdict score weights objectives met, show rate, NPS, staying inside the cap, and whether organic-inclusive ROAS is at least 1. Repeat at 0.75 or above, adjust from 0.45, otherwise stop.",
    "Recommendations are templates tied to those rules. They do not call a model.",
]


def _event_report(
    bundle: ChannelBundle, report: ChannelReport, summary: EventSummary
) -> EventPostEvent:
    event = next(item for item in bundle.events if item.event_id == summary.event_id)
    attendance = next(item for item in bundle.attendance if item.event_id == summary.event_id)
    show_rate, attrition, attendance_note = _attendance_rates(
        attendance.registered, attendance.attendees
    )
    engagement_rate = safe_div(attendance.engaged, attendance.attendees)
    lead_rate = safe_div(attendance.leads, attendance.engaged)
    survey = _survey_block(
        next((item for item in bundle.surveys if item.event_id == summary.event_id), None),
        [item for item in bundle.survey_themes if item.event_id == summary.event_id],
    )
    actuals = _actuals(
        summary,
        attendance.registered,
        attendance.attendees,
        attendance.engaged,
        attendance.leads,
        show_rate,
        attrition,
        engagement_rate,
        survey,
    )
    objectives = [
        _score_objective(item, actuals)
        for item in bundle.objectives
        if item.event_id == summary.event_id
    ]
    objectives = sorted(objectives, key=lambda item: item.objective_id)
    scored = [item for item in objectives if item.status != "unknown"]
    met = sum(1 for item in scored if item.status == "met")
    organic_installs = _organic_row(report, summary.event_id, "installs")
    organic_purchases = _organic_row(report, summary.event_id, "first_purchases")
    media_lines = [
        line for line in report.advertising_value.lines if line.event_id == summary.event_id
    ]
    plan = next((item for item in bundle.plans if item.event_id == summary.event_id), None)
    budget = _budget_block(
        event,
        summary,
        plan.planned_budget_usd if plan else None,
        report.assumptions.event_budget_cap_usd,
        report.roi.organic_inclusive.roas
        if _event_organic_known(organic_installs, organic_purchases)
        else None,
    )
    roi_paid, roi_blended, roi_inclusive = _event_roi(
        bundle, report, summary, organic_installs, organic_purchases, media_lines
    )
    if roi_inclusive is not None:
        budget = budget.model_copy(
            update={
                "organic_inclusive_position": _position(roi_inclusive.revenue_usd, summary.cost_usd)
            }
        )
    logistics = next((item for item in bundle.logistics if item.event_id == summary.event_id), None)
    exhibitor = next(
        (item for item in bundle.exhibitors if item.event_id == summary.event_id), None
    )
    demographics = [
        {"segment": item.segment, "count": item.count}
        for item in sorted(bundle.demographics, key=lambda row: (row.event_id, row.segment))
        if item.event_id == summary.event_id
    ]
    worked, missed = _worked_and_missed(
        objectives, show_rate, engagement_rate, survey, summary.over_budget, logistics, exhibitor
    )
    insights = _event_insights(
        summary,
        show_rate,
        attendance_note,
        engagement_rate,
        survey,
        objectives,
        budget,
        organic_purchases,
        logistics,
        exhibitor,
        demographics,
        attendance.attendees,
    )
    verdict_score = _verdict_score(
        met,
        len(scored),
        show_rate,
        None if survey is None else survey.nps,
        summary.over_budget,
        None if roi_inclusive is None else roi_inclusive.roas,
    )
    verdict = _verdict(verdict_score)
    recommendations = _recommendations_for(
        summary.event_id,
        insights,
        verdict,
    )
    return EventPostEvent(
        event_id=summary.event_id,
        name=summary.name,
        event_type=summary.event_type,
        region=summary.region,
        start_date=summary.start_date.isoformat(),
        end_date=summary.end_date.isoformat(),
        verdict=verdict,
        verdict_score=rate(verdict_score) or 0.0,
        objectives=objectives,
        objectives_met=met,
        objectives_scored=len(scored),
        registered=attendance.registered,
        attendees=attendance.attendees,
        show_rate=rate(show_rate),
        attrition_rate=rate(attrition),
        attendance_note=attendance_note,
        engaged=attendance.engaged,
        engagement_rate=rate(engagement_rate),
        leads=attendance.leads,
        lead_rate=rate(lead_rate),
        demographics=demographics,
        survey=survey,
        funnel=_funnel(
            registered=attendance.registered,
            attendees=attendance.attendees,
            engaged=attendance.engaged,
            leads=attendance.leads,
            tracked_installs=summary.tracked_installs,
            organic_installs=summary.organic_installs,
            tracked_purchases=summary.tracked_first_purchases,
            organic_purchases=summary.organic_first_purchases,
        ),
        tracked_installs=summary.tracked_installs,
        organic_installs=None if organic_installs is None else organic_installs.point,
        organic_installs_low=None if organic_installs is None else organic_installs.low,
        organic_installs_high=None if organic_installs is None else organic_installs.high,
        organic_installs_confidence=None
        if organic_installs is None
        else organic_installs.confidence,
        tracked_first_purchases=summary.tracked_first_purchases,
        organic_first_purchases=None if organic_purchases is None else organic_purchases.point,
        organic_first_purchases_low=None if organic_purchases is None else organic_purchases.low,
        organic_first_purchases_high=None if organic_purchases is None else organic_purchases.high,
        organic_first_purchases_confidence=(
            None if organic_purchases is None else organic_purchases.confidence
        ),
        media_mentions=sum(line.mention_count for line in media_lines),
        media_impressions=sum(line.impressions for line in media_lines),
        advertising_value_usd=money(sum(line.value_usd for line in media_lines)) or 0.0,
        logistics=None
        if logistics is None
        else {
            "venue_fit": logistics.venue_fit,
            "issues": list(logistics.issues),
            "notes": logistics.notes,
        },
        exhibitor=None
        if exhibitor is None
        else {
            "foot_traffic": exhibitor.foot_traffic,
            "lead_quality": exhibitor.lead_quality,
            "setup": exhibitor.setup,
            "notes": exhibitor.notes,
        },
        budget=budget,
        roi_paid_only=roi_paid,
        roi_blended=roi_blended,
        roi_organic_inclusive=roi_inclusive,
        what_worked=worked,
        what_did_not=missed,
        insights=insights,
        recommendations=recommendations,
    )


def _series_report(
    bundle: ChannelBundle, report: ChannelReport, events: list[EventPostEvent]
) -> SeriesPostEvent:
    registered = 0
    attended_from_registration = 0
    walk_up = 0
    for event in events:
        if event.registered == 0:
            walk_up += event.attendees
            continue
        registered += event.registered
        attended_from_registration += min(event.attendees, event.registered)
        if event.attendees > event.registered:
            walk_up += event.attendees - event.registered
    show_rate = safe_div(attended_from_registration, registered)
    attrition = None if show_rate is None else 1 - show_rate
    survey = _pooled_survey(bundle.surveys, bundle.survey_themes)
    scored = sum(event.objectives_scored for event in events)
    met = sum(event.objectives_met for event in events)
    planned_values = [
        event.budget.planned_usd for event in events if event.budget.planned_usd is not None
    ]
    planned = None if not planned_values else money(sum(planned_values))
    organic = report.organic_split.installs.organic
    purchases = report.organic_split.first_purchases.organic
    score = _verdict_score(
        met,
        scored,
        show_rate,
        None if survey is None else survey.nps,
        report.assumptions.event_budget_cap_usd is not None
        and any(event.budget.over_cap for event in events),
        report.roi.organic_inclusive.roas,
    )
    return SeriesPostEvent(
        event_count=len(events),
        verdict=_verdict(score),
        verdict_score=rate(score) or 0.0,
        total_cost_usd=report.inputs_summary.total_cost_usd,
        planned_cost_usd=planned,
        attendees=report.inputs_summary.attendees,
        registered_for_show_rate=registered,
        attended_from_registration=attended_from_registration,
        walk_up_attendees=walk_up,
        show_rate=rate(show_rate),
        attrition_rate=rate(attrition),
        engaged=report.inputs_summary.engaged,
        engagement_rate=rate(
            safe_div(report.inputs_summary.engaged, report.inputs_summary.attendees)
        ),
        leads=report.inputs_summary.leads,
        tracked_installs=report.inputs_summary.tracked_installs,
        organic_installs=None if organic is None else organic.point,
        organic_installs_low=None if organic is None else organic.low,
        organic_installs_high=None if organic is None else organic.high,
        organic_installs_confidence=None if organic is None else organic.confidence,
        tracked_first_purchases=report.inputs_summary.tracked_first_purchases,
        organic_first_purchases=None if purchases is None else purchases.point,
        organic_first_purchases_confidence=None if purchases is None else purchases.confidence,
        survey=survey,
        objectives_met=met,
        objectives_scored=scored,
        events_over_cap=sum(1 for event in events if event.budget.over_cap),
        budget_cap_usd=report.assumptions.event_budget_cap_usd,
        advertising_value_usd=report.advertising_value.total_value_usd,
        tracked_revenue_usd=report.inputs_summary.tracked_first_purchase_revenue_usd,
        first_order_position=_position(
            report.inputs_summary.tracked_first_purchase_revenue_usd,
            report.inputs_summary.total_cost_usd,
        ),
        roi_paid_only=report.roi.paid_only,
        roi_blended=report.roi.blended,
        roi_organic_inclusive=report.roi.organic_inclusive,
        funnel=_funnel(
            registered=registered,
            attendees=report.inputs_summary.attendees,
            engaged=report.inputs_summary.engaged,
            leads=report.inputs_summary.leads,
            tracked_installs=report.inputs_summary.tracked_installs,
            organic_installs=None if organic is None else organic.point,
            tracked_purchases=report.inputs_summary.tracked_first_purchases,
            organic_purchases=None if purchases is None else purchases.point,
        ),
    )


def _attendance_rates(registered: int, attendees: int) -> tuple[float | None, float | None, str]:
    if registered <= 0:
        return (
            None,
            None,
            "No pre-registration. Attendance is walk-up, so attrition is not defined.",
        )
    if attendees > registered:
        return (
            attendees / registered,
            0.0,
            "Attendance exceeded pre-registration. Attrition is 0 and the extra people are walk-ups.",
        )
    show_rate = attendees / registered
    return show_rate, 1 - show_rate, "Show rate is attendees divided by pre-registrations."


def _survey_block(survey: SurveySummary | None, themes: list[SurveyTheme]) -> SurveyBlock | None:
    if survey is None and not themes:
        return None
    if survey is None:
        return None
    nps = None
    if survey.responses:
        nps = (survey.promoters - survey.detractors) / survey.responses * 100
    would = None
    if survey.would_return is not None and survey.responses:
        would = survey.would_return / survey.responses
    return SurveyBlock(
        invitations=survey.invitations,
        responses=survey.responses,
        response_rate=rate(safe_div(survey.responses, survey.invitations)),
        promoters=survey.promoters,
        passives=survey.passives,
        detractors=survey.detractors,
        nps=rate(nps) if nps is not None else None,
        satisfaction_mean=rate(survey.satisfaction_mean),
        would_return_rate=rate(would),
        themes=[
            {"theme": item.theme, "sentiment": item.sentiment, "mentions": item.mentions}
            for item in sorted(themes, key=lambda row: (-row.mentions, row.theme_id))
        ],
    )


def _pooled_survey(surveys: list[SurveySummary], themes: list[SurveyTheme]) -> SurveyBlock | None:
    if not surveys:
        return None
    invitations = sum(item.invitations for item in surveys)
    responses = sum(item.responses for item in surveys)
    promoters = sum(item.promoters for item in surveys)
    passives = sum(item.passives for item in surveys)
    detractors = sum(item.detractors for item in surveys)
    nps = None if responses == 0 else (promoters - detractors) / responses * 100
    weighted = [
        (item.satisfaction_mean, item.responses)
        for item in surveys
        if item.satisfaction_mean is not None and item.responses
    ]
    satisfaction = None
    if weighted:
        satisfaction = sum(value * weight for value, weight in weighted) / sum(
            weight for _value, weight in weighted
        )
    returns = [item for item in surveys if item.would_return is not None]
    would = None
    if returns and responses:
        would = sum(item.would_return or 0 for item in returns) / responses
    return SurveyBlock(
        invitations=invitations,
        responses=responses,
        response_rate=rate(safe_div(responses, invitations)),
        promoters=promoters,
        passives=passives,
        detractors=detractors,
        nps=rate(nps) if nps is not None else None,
        satisfaction_mean=rate(satisfaction),
        would_return_rate=rate(would),
        themes=[
            {"theme": item.theme, "sentiment": item.sentiment, "mentions": item.mentions}
            for item in sorted(themes, key=lambda row: (-row.mentions, row.theme_id))
        ],
    )


def _actuals(
    summary: EventSummary,
    registered: int,
    attendees: int,
    engaged: int,
    leads: int,
    show_rate: float | None,
    attrition: float | None,
    engagement_rate: float | None,
    survey: SurveyBlock | None,
) -> dict[str, float | None]:
    return {
        "attendees": float(attendees),
        "registered": float(registered),
        "show_rate": show_rate,
        "attrition_rate": attrition,
        "engaged": float(engaged),
        "engagement_rate": engagement_rate,
        "leads": float(leads),
        "nps": None if survey is None else survey.nps,
        "satisfaction_mean": None if survey is None else survey.satisfaction_mean,
        "survey_response_rate": None if survey is None else survey.response_rate,
        "cost_usd": summary.cost_usd,
        "tracked_installs": float(summary.tracked_installs),
        "tracked_first_purchases": float(summary.tracked_first_purchases),
    }


def _score_objective(objective: EventObjective, actuals: dict[str, float | None]) -> KpiResult:
    actual = actuals.get(objective.metric)
    if actual is None:
        status = "unknown"
        variance = None
    else:
        variance = actual - objective.target
        if objective.direction == "at_least":
            status = "met" if actual >= objective.target else "missed"
        else:
            status = "met" if actual <= objective.target else "missed"
    return KpiResult(
        objective_id=objective.objective_id,
        name=objective.name,
        metric=objective.metric,
        direction=objective.direction,
        target=objective.target,
        actual=rate(actual)
        if actual is not None and _is_rate(objective.metric)
        else (
            money(actual)
            if actual is not None and objective.metric in {"cost_usd", "nps", "satisfaction_mean"}
            else (actual if actual is None or actual != int(actual) else float(int(actual)))
        ),
        variance=None if variance is None else round(variance, 4),
        status=status,
    )


def _is_rate(metric: str) -> bool:
    return metric in {"show_rate", "attrition_rate", "engagement_rate", "survey_response_rate"}


def _organic_row(report: ChannelReport, event_id: str, metric: str):
    for row in report.organic_split.by_event:
        if row.event_id == event_id and row.metric == metric:
            return row.organic
    return None


def _event_organic_known(installs, purchases) -> bool:
    return installs is not None and purchases is not None


def _budget_block(
    event: Event,
    summary: EventSummary,
    planned: float | None,
    cap: float | None,
    _inclusive_roas: float | None,
) -> BudgetBlock:
    costs = event.costs
    lines = {
        "booth_fee_usd": money(costs.booth_fee_usd) or 0.0,
        "staffing_usd": money(costs.staffing_usd) or 0.0,
        "travel_usd": money(costs.travel_usd) or 0.0,
        "swag_usd": money(costs.swag_usd) or 0.0,
        "sponsorship_usd": money(costs.sponsorship_usd) or 0.0,
        "production_usd": money(costs.production_usd) or 0.0,
        "other_usd": money(costs.other_usd) or 0.0,
    }
    variance = None if planned is None else summary.cost_usd - planned
    return BudgetBlock(
        planned_usd=money(planned),
        actual_usd=summary.cost_usd,
        variance_usd=money(variance),
        variance_rate=rate(safe_div(variance, planned))
        if variance is not None and planned
        else None,
        line_items_usd={key: value for key, value in lines.items() if value},
        cap_usd=cap,
        over_cap=summary.over_budget,
        tracked_revenue_usd=summary.tracked_first_purchase_revenue_usd,
        first_order_position=_position(
            summary.tracked_first_purchase_revenue_usd, summary.cost_usd
        ),
        organic_inclusive_position=None,
    )


def _position(value: float | None, cost: float) -> str:
    if value is None:
        return "unknown"
    if value > cost:
        return "in_the_black"
    if value < cost:
        return "in_the_red"
    return "break_even"


def _event_roi(bundle, report, summary, organic_installs, organic_purchases, media_lines):
    if not _event_organic_known(organic_installs, organic_purchases):
        return None, None, None
    ave = sum(line.value_usd for line in media_lines)
    request = ChannelRoiRequest(
        cost_usd=summary.cost_usd,
        tracked_first_purchase_revenue_usd=summary.tracked_first_purchase_revenue_usd,
        tracked_first_purchases=summary.tracked_first_purchases,
        tracked_installs=summary.tracked_installs,
        organic_known=True,
        organic_installs=organic_installs.point,
        organic_installs_low=organic_installs.low,
        organic_installs_high=organic_installs.high,
        organic_first_purchases=organic_purchases.point,
        organic_first_purchases_low=organic_purchases.low,
        organic_first_purchases_high=organic_purchases.high,
        field_ltv_per_user_usd=report.roi.ltv_per_acquired_user_usd,
        modeled_incremental_ltv_per_user_usd=report.retention.incremental_ltv_per_user_usd,
        advertising_value_usd=ave,
        contribution_margin=bundle.config.contribution_margin,
        default_aov_usd=report.roi.aov_usd or bundle.config.default_aov_usd,
        ltv_horizon_days=bundle.config.ltv_horizon_days,
        include_ave_in_roi=bundle.config.include_ave_in_roi,
    )
    result, _warnings = channel_roi(request)
    return result.paid_only, result.blended, result.organic_inclusive


def _funnel(**counts) -> list[FunnelStage]:
    ordered = [
        (
            "pre_registered",
            counts["registered"],
            "Pre-registration only. Walk-ups are not in this stage.",
        ),
        ("attended", counts["attendees"], "All attendance, including walk-ups."),
        ("engaged", counts["engaged"], "Conversation, demo, or badge scan."),
        ("leads", counts["leads"], "Captured leads."),
        (
            "tracked_installs",
            counts["tracked_installs"],
            "Inorganic installs from QR, promo codes, and links.",
        ),
        (
            "organic_installs",
            counts["organic_installs"],
            "Estimated organic installs. Not a subset of leads.",
        ),
        ("tracked_first_purchases", counts["tracked_purchases"], "Inorganic first purchases."),
        (
            "organic_first_purchases",
            counts["organic_purchases"],
            "Estimated organic first purchases.",
        ),
    ]
    stages: list[FunnelStage] = []
    previous: float | None = None
    for name, count, note in ordered:
        conversion = None
        if (
            previous is not None
            and previous > 0
            and count is not None
            and name
            not in {
                "organic_installs",
                "organic_first_purchases",
                "attended",
            }
        ):
            conversion = rate(count / previous)
        if name == "attended" and counts["registered"] > 0 and count is not None:
            conversion = rate(min(count, counts["registered"]) / counts["registered"])
        stages.append(
            FunnelStage(
                name=name,
                count=None if count is None else float(count),
                rate_from_previous=conversion,
                note=note,
            )
        )
        if name not in {"organic_installs", "organic_first_purchases"} and count is not None:
            previous = float(count)
    return stages


def _verdict_score(
    met: int,
    scored: int,
    show_rate: float | None,
    nps: float | None,
    over_cap: bool,
    inclusive_roas: float | None,
) -> float:
    points = 0.0
    weight = 0.0
    if scored:
        points += met / scored
        weight += 1
    if show_rate is not None:
        weight += 1
        if show_rate >= 0.75:
            points += 1
        elif show_rate >= 0.6:
            points += 0.5
    if nps is not None:
        weight += 1
        if nps >= 30:
            points += 1
        elif nps >= 0:
            points += 0.5
    weight += 1
    if not over_cap:
        points += 1
    if inclusive_roas is not None:
        weight += 1
        if inclusive_roas >= 1:
            points += 1
        elif inclusive_roas >= 0.5:
            points += 0.5
    if weight == 0:
        return 0.0
    return points / weight


def _verdict(score: float) -> str:
    if score >= 0.75:
        return "repeat"
    if score >= 0.45:
        return "adjust"
    return "stop"


def _worked_and_missed(
    objectives: list[KpiResult],
    show_rate: float | None,
    engagement_rate: float | None,
    survey: SurveyBlock | None,
    over_budget: bool,
    logistics: LogisticsNote | None,
    exhibitor: ExhibitorFeedback | None,
) -> tuple[list[str], list[str]]:
    worked: list[str] = []
    missed: list[str] = []
    for item in objectives:
        if item.status == "met":
            worked.append(f"Met {item.name}.")
        elif item.status == "missed":
            missed.append(f"Missed {item.name}.")
    if show_rate is not None and show_rate >= 0.85:
        worked.append("Most pre-registered people attended.")
    elif show_rate is not None and show_rate < 0.7:
        missed.append("Many pre-registered people did not attend.")
    if engagement_rate is not None and engagement_rate >= 0.5:
        worked.append("At least half of attendees were engaged.")
    elif engagement_rate is not None and engagement_rate < 0.25:
        missed.append("Engagement was thin relative to attendance.")
    if survey is not None and survey.nps is not None and survey.nps >= 30:
        worked.append("NPS cleared 30.")
    elif survey is not None and survey.nps is not None and survey.nps < 0:
        missed.append("NPS was negative.")
    if over_budget:
        missed.append("Actual cost was over the per-event cap.")
    if logistics is not None and logistics.issues:
        missed.append("On-site issues: " + ", ".join(logistics.issues) + ".")
    elif logistics is not None and logistics.venue_fit == "good" and not logistics.issues:
        worked.append("The venue fit and no on-site issues were logged.")
    if exhibitor is not None and exhibitor.lead_quality == "high":
        worked.append("The booth team rated lead quality high.")
    if exhibitor is not None and exhibitor.lead_quality == "low":
        missed.append("The booth team rated lead quality low.")
    return worked, missed


def _insight(
    code: str, event_id: str | None, severity: str, message: str, scope: str = "event"
) -> Insight:
    return Insight(code=code, scope=scope, event_id=event_id, severity=severity, message=message)


def _event_insights(
    summary: EventSummary,
    show_rate: float | None,
    attendance_note: str,
    engagement_rate: float | None,
    survey: SurveyBlock | None,
    objectives: list[KpiResult],
    budget: BudgetBlock,
    organic_purchases,
    logistics: LogisticsNote | None,
    exhibitor: ExhibitorFeedback | None,
    demographics: list[DemographicSlice] | list[dict],
    attendees: int,
) -> list[Insight]:
    event_id = summary.event_id
    insights: list[Insight] = []
    if "walk-up" in attendance_note.lower() and show_rate is None:
        insights.append(
            _insight(
                "walk_up_event",
                event_id,
                "info",
                "This activation did not take pre-registration, so attrition is not reported.",
            )
        )
    elif show_rate is not None and show_rate > 1:
        insights.append(
            _insight(
                "walk_ups_exceeded_registration",
                event_id,
                "info",
                "Attendance beat pre-registration. Count the surplus as walk-up traffic.",
            )
        )
    elif show_rate is not None and show_rate < 0.7:
        insights.append(
            _insight(
                "high_attrition",
                event_id,
                "act",
                f"Show rate was {show_rate:.0%}. Cvent reads the rest as attrition, or no-shows.",
            )
        )
    elif show_rate is not None and show_rate >= 0.85:
        insights.append(
            _insight(
                "strong_show_rate",
                event_id,
                "info",
                f"Show rate was {show_rate:.0%}. Keep the confirmation pattern.",
            )
        )
    if engagement_rate is not None and engagement_rate < 0.25:
        insights.append(
            _insight(
                "thin_engagement",
                event_id,
                "act",
                "Fewer than a quarter of attendees had a conversation or demo.",
            )
        )
    elif engagement_rate is not None and engagement_rate >= 0.5:
        insights.append(
            _insight(
                "strong_engagement",
                event_id,
                "info",
                "At least half of attendees engaged.",
            )
        )
    if survey is not None and survey.nps is not None:
        thin = survey.response_rate is not None and survey.response_rate < 0.2
        sample = (
            f"NPS {survey.nps:.2f} from {survey.responses} of {survey.invitations} invitations."
        )
        if survey.nps >= 50:
            insights.append(
                _insight("nps_strong", event_id, "info", sample + " That is a strong score.")
            )
        elif survey.nps >= 30:
            insights.append(
                _insight("nps_healthy", event_id, "info", sample + " That clears a 30-point bar.")
            )
        elif survey.nps >= 0:
            insights.append(
                _insight("nps_modest", event_id, "watch", sample + " Positive, but modest.")
            )
        else:
            insights.append(
                _insight(
                    "nps_negative", event_id, "act", sample + " Do not repeat the format unchanged."
                )
            )
        if thin:
            insights.append(
                _insight(
                    "thin_survey",
                    event_id,
                    "watch",
                    "Survey response rate is under 20%. Treat NPS as directional, not a census.",
                )
            )
    for item in objectives:
        if item.status == "missed":
            insights.append(
                _insight(
                    "objective_missed",
                    event_id,
                    "watch",
                    f"Missed {item.name}: actual {item.actual} versus target {item.target} ({item.direction}).",
                )
            )
    if budget.over_cap:
        insights.append(
            _insight(
                "over_event_cap",
                event_id,
                "act",
                f"Actual cost {budget.actual_usd:.2f} USD is over the {budget.cap_usd:.2f} USD cap.",
            )
        )
    if budget.variance_rate is not None and budget.variance_rate > 0.1:
        insights.append(
            _insight(
                "over_plan",
                event_id,
                "watch",
                "Actual spend was more than 10% above the planned budget.",
            )
        )
    elif budget.variance_rate is not None and budget.variance_rate < -0.1:
        insights.append(
            _insight(
                "under_plan",
                event_id,
                "info",
                "Actual spend landed more than 10% under the planned budget.",
            )
        )
    if organic_purchases is not None and organic_purchases.confidence == "low":
        insights.append(
            _insight(
                "organic_purchases_uncertain",
                event_id,
                "watch",
                "The organic first-purchase interval includes zero or is too wide to treat the point estimate as proven.",
            )
        )
    if logistics is not None and logistics.issues:
        insights.append(
            _insight(
                "logistics_issues",
                event_id,
                "watch",
                "Logged on-site issues: " + ", ".join(logistics.issues) + ".",
            )
        )
    if exhibitor is not None and exhibitor.foot_traffic == "low":
        insights.append(
            _insight(
                "low_foot_traffic",
                event_id,
                "watch",
                "The booth team rated foot traffic low.",
            )
        )
    coded = sum(int(item["count"]) for item in demographics)
    if demographics and coded < attendees:
        insights.append(
            _insight(
                "demographics_partial",
                event_id,
                "info",
                f"Demographic slices cover {coded} of {attendees} attendees. The rest are uncoded.",
            )
        )
    return _sort_insights(insights)


def series_insights(series: SeriesPostEvent, report: ChannelReport) -> list[Insight]:
    insights: list[Insight] = []
    if series.show_rate is not None and series.show_rate < 0.7:
        insights.append(
            _insight(
                "series_high_attrition",
                None,
                "act",
                f"Series show rate was {series.show_rate:.0%} among events that took registration.",
                scope="series",
            )
        )
    if series.survey is not None and series.survey.nps is not None:
        insights.append(
            _insight(
                "series_nps",
                None,
                "info" if series.survey.nps >= 30 else "watch" if series.survey.nps >= 0 else "act",
                (
                    f"Pooled NPS is {series.survey.nps:.2f} from {series.survey.responses} responses "
                    f"({series.survey.response_rate:.0%} of invitations)."
                    if series.survey.response_rate is not None
                    else f"Pooled NPS is {series.survey.nps:.2f}."
                ),
                scope="series",
            )
        )
    if series.events_over_cap:
        insights.append(
            _insight(
                "series_over_cap",
                None,
                "act",
                f"{series.events_over_cap} event(s) exceeded the per-event budget cap.",
                scope="series",
            )
        )
    if series.first_order_position == "in_the_red":
        insights.append(
            _insight(
                "series_first_order_red",
                None,
                "watch",
                "Tracked first-purchase revenue is below cost. That is the paid-only reading, not the organic-inclusive one.",
                scope="series",
            )
        )
    if report.roi.organic_inclusive.roas is not None and report.roi.organic_inclusive.roas >= 1:
        insights.append(
            _insight(
                "series_inclusive_pays",
                None,
                "info",
                "Organic-inclusive ROAS is at least 1. That estimate includes organic lift and field LTV, and it is not cash in on day 0.",
                scope="series",
            )
        )
    if report.advertising_value.total_value_usd and not report.advertising_value.included_in_roi:
        insights.append(
            _insight(
                "ave_excluded",
                None,
                "info",
                "Advertising value is reported as an estimate and is excluded from ROI.",
                scope="series",
            )
        )
    return insights


def _recommendations_for(
    event_id: str | None, insights: list[Insight], verdict: str
) -> list[Recommendation]:
    actions = {
        "high_attrition": (
            "Add a reminder and a simpler way to get there before the next date.",
            "Show rate was under 70%.",
        ),
        "thin_engagement": (
            "Give people one clear reason to stop, and shorten the pitch.",
            "Engagement was under 25% of attendance.",
        ),
        "nps_negative": (
            "Change the format before repeating this activation.",
            "NPS was below zero.",
        ),
        "thin_survey": (
            "Ask a three-question survey on site instead of a long follow-up.",
            "Fewer than 20% of invited people answered.",
        ),
        "over_event_cap": (
            "Cut or re-quote the over-cap lines before booking a repeat.",
            "Actual cost exceeded the per-event cap.",
        ),
        "over_plan": (
            "Name the line that ran over plan and cap it next time.",
            "Spend was more than 10% over the approved budget.",
        ),
        "organic_purchases_uncertain": (
            "Quote the organic purchase interval, not only the point.",
            "The organic first-purchase estimate is low confidence.",
        ),
        "logistics_issues": (
            "Fix the logged on-site issues in the run-of-show.",
            "The logistics note lists problems from the floor.",
        ),
        "low_foot_traffic": (
            "Move the booth or change the hook if foot traffic stays low.",
            "The exhibitor rated foot traffic low.",
        ),
        "objective_missed": (
            "Reset or resource the missed goals before copying this plan.",
            "At least one KPI missed its target.",
        ),
    }
    recommendations: list[Recommendation] = []
    seen: set[str] = set()
    for insight in insights:
        if insight.code in actions and insight.code not in seen:
            seen.add(insight.code)
            action, because = actions[insight.code]
            recommendations.append(
                Recommendation(code=insight.code, event_id=event_id, action=action, because=because)
            )
    decision = {
        "repeat": "Repeat this activation with the same shape.",
        "adjust": "Repeat only after the flagged changes.",
        "stop": "Do not repeat this activation in its current shape.",
    }[verdict]
    recommendations.append(
        Recommendation(
            code=f"verdict_{verdict}",
            event_id=event_id,
            action=decision,
            because=f"The rule score maps to {verdict}.",
        )
    )
    return recommendations


def series_recommendations(series: SeriesPostEvent) -> list[Recommendation]:
    return [
        Recommendation(
            code=f"series_verdict_{series.verdict}",
            event_id=None,
            action={
                "repeat": "Keep this series shape for the next cycle.",
                "adjust": "Keep the series, and change the events flagged adjust or stop.",
                "stop": "Do not run this series again without a new plan.",
            }[series.verdict],
            because=f"The series rule score maps to {series.verdict}.",
        )
    ]


def _sort_insights(insights: list[Insight]) -> list[Insight]:
    severity = {"act": 0, "watch": 1, "info": 2}
    return sorted(
        insights,
        key=lambda item: (
            item.event_id or "",
            severity.get(item.severity, 9),
            item.code,
            item.message,
        ),
    )


def _sort_recommendations(items: list[Recommendation]) -> list[Recommendation]:
    return sorted(items, key=lambda item: (item.event_id or "", item.code))

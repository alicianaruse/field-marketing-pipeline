"""Input contracts for the field-marketing pipeline.

Every money field is USD. Validators reject the rows that cannot be computed.
Softer problems, such as a wide interval or a shared region, become warnings
on the report rather than load errors.
"""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

EventType = Literal[
    "irl_event",
    "booth",
    "meetup",
    "street_team",
    "sponsorship",
    "campus",
    "ambassador",
]
TrackedSource = Literal["qr", "promo_code", "tracked_link"]
MediaType = Literal["social", "press", "earned_media", "influencer"]
BaselineRole = Literal["event", "control", "pre"]
OutcomeMetric = Literal["installs", "first_purchases"]
CohortSource = Literal["field", "baseline", "other_channel"]
OrganicMethod = Literal["auto", "event_vs_control", "pre_post"]

NonNegFloat = Annotated[float, Field(ge=0)]
NonNegInt = Annotated[int, Field(ge=0)]
PosInt = Annotated[int, Field(gt=0)]
PosFloat = Annotated[float, Field(gt=0)]
IdToken = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")]

DEFAULT_CPM_USD: dict[str, float] = {
    "social": 7.5,
    "press": 22.0,
    "earned_media": 15.0,
    "influencer": 12.0,
}
DEFAULT_IMPRESSIONS_PER_MENTION: dict[str, int] = {
    "social": 2500,
    "press": 40000,
    "earned_media": 20000,
    "influencer": 15000,
}

_MODEL = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _blank_to_none(data: object, keys: tuple[str, ...]) -> object:
    if not isinstance(data, dict):
        return data
    cleaned = dict(data)
    for key in keys:
        if cleaned.get(key) == "":
            cleaned[key] = None
    return cleaned


def merge_benchmarks(
    cpm: dict[str, float],
    impressions: dict[str, int],
) -> tuple[dict[str, float], dict[str, int]]:
    """Fill missing CPM and impression defaults, then sort the keys."""
    merged_cpm = dict(DEFAULT_CPM_USD)
    merged_cpm.update(cpm)
    merged_impressions = dict(DEFAULT_IMPRESSIONS_PER_MENTION)
    merged_impressions.update(impressions)
    for key, value in merged_cpm.items():
        if value < 0:
            raise ValueError(f"CPM for {key} must be >= 0")
    for key, value in merged_impressions.items():
        if value < 0:
            raise ValueError(f"impressions_per_mention for {key} must be >= 0")
    return (
        {key: merged_cpm[key] for key in sorted(merged_cpm)},
        {key: merged_impressions[key] for key in sorted(merged_impressions)},
    )


class EventCosts(BaseModel):
    """Component costs for one activation. The total is the sum of the parts."""

    model_config = _MODEL

    booth_fee_usd: NonNegFloat = Field(0, description="Venue or booth rental, USD.")
    staffing_usd: NonNegFloat = Field(0, description="Paid staff and contractor time, USD.")
    travel_usd: NonNegFloat = Field(0, description="Travel and lodging, USD.")
    swag_usd: NonNegFloat = Field(0, description="Swag, samples, and printed material, USD.")
    sponsorship_usd: NonNegFloat = Field(0, description="Sponsorship or rights fee, USD.")
    production_usd: NonNegFloat = Field(0, description="Build, freight, and production, USD.")
    other_usd: NonNegFloat = Field(0, description="Any other direct cost, USD.")

    @property
    def total_usd(self) -> float:
        return (
            self.booth_fee_usd
            + self.staffing_usd
            + self.travel_usd
            + self.swag_usd
            + self.sponsorship_usd
            + self.production_usd
            + self.other_usd
        )


class Event(BaseModel):
    """One field activation: a booth, meetup, street team, sponsorship, or similar."""

    model_config = _MODEL

    event_id: IdToken
    name: str = Field(min_length=1, max_length=200)
    event_type: EventType
    region: IdToken = Field(description="Exact region token. Matching is case-sensitive.")
    start_date: date
    end_date: date
    costs: EventCosts
    notes: str = ""

    @model_validator(mode="before")
    @classmethod
    def nest_flat_costs(cls, data: object) -> object:
        if not isinstance(data, dict) or "costs" in data:
            return data
        cost_keys = (
            "booth_fee_usd",
            "staffing_usd",
            "travel_usd",
            "swag_usd",
            "sponsorship_usd",
            "production_usd",
            "other_usd",
        )
        if not any(key in data for key in cost_keys):
            return data
        cleaned = dict(data)
        cleaned["costs"] = {key: cleaned.pop(key) for key in cost_keys if key in cleaned}
        return cleaned

    @model_validator(mode="after")
    def dates_in_order(self) -> Self:
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class Attendance(BaseModel):
    """Headcount for one event. Engaged means a conversation, demo, or badge scan."""

    model_config = _MODEL

    event_id: IdToken
    registered: NonNegInt = 0
    attendees: NonNegInt
    engaged: NonNegInt = 0
    leads: NonNegInt = 0


class TrackedConversion(BaseModel):
    """Outcomes tied to a QR code, promo code, or tracked link. These are inorganic."""

    model_config = _MODEL

    event_id: IdToken
    source: TrackedSource
    code: IdToken
    scans_or_clicks: NonNegInt
    installs: NonNegInt = Field(description="Attributed installs or signups.")
    first_purchases: NonNegInt
    first_purchase_revenue_usd: NonNegFloat

    @model_validator(mode="after")
    def purchases_fit_installs(self) -> Self:
        if self.first_purchases > self.installs:
            raise ValueError("first_purchases cannot exceed installs on a tracked row")
        return self


class BaselineObservation(BaseModel):
    """A count of installs or first purchases over a window, with an exposure denominator.

    role=event is the event region during the activation. role=control is the
    holdout region in that same window. role=pre is the event region before the
    activation. Pair rows with event_id.
    """

    model_config = _MODEL

    observation_id: IdToken
    metric: OutcomeMetric
    role: BaselineRole
    region: IdToken
    event_id: IdToken
    count: NonNegInt
    exposure: PosFloat = Field(description="Analyst-supplied denominator. Must be > 0.")
    exposure_unit: IdToken = Field(
        description="Unit label, for example thousand_person_days. Paired rows must match."
    )
    window_start: date
    window_end: date

    @model_validator(mode="after")
    def dates_in_order(self) -> Self:
        if self.window_end < self.window_start:
            raise ValueError("window_end must be on or after window_start")
        return self


class RetentionCohort(BaseModel):
    """A cohort of acquired users and how many were still active at each horizon.

    CSV rows may use retained_d1, retained_d7, retained_d30. JSON may use those
    columns or a retained object whose keys are horizon days.
    """

    model_config = _MODEL

    cohort_id: IdToken
    source: CohortSource
    event_id: IdToken | None = None
    channel_label: str = ""
    cohort_size: PosInt
    retained: dict[str, NonNegInt] = Field(
        description="Map of horizon day to retained users. Keys are day numbers as strings."
    )
    cumulative_revenue_usd: NonNegFloat | None = Field(
        None,
        description="Observed cumulative revenue for the whole cohort, USD. Omit to model LTV.",
    )

    @model_validator(mode="before")
    @classmethod
    def collect_retained(cls, data: object) -> object:
        data = _blank_to_none(data, ("event_id", "cumulative_revenue_usd"))
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        if cleaned.get("channel_label") in (None, ""):
            cleaned["channel_label"] = ""
        retained = cleaned.get("retained") or {}
        if not isinstance(retained, dict):
            raise ValueError("retained must be an object of day to count")
        normalized: dict[str, int] = {}
        for key, value in retained.items():
            day = _day_key(key)
            if value in (None, ""):
                continue
            normalized[day] = int(value)
        for key in list(cleaned):
            if not key.startswith("retained_d"):
                continue
            day = _day_key(key.removeprefix("retained_d"))
            value = cleaned.pop(key)
            if value in (None, ""):
                continue
            normalized[day] = int(value)
        cleaned["retained"] = normalized
        return cleaned

    @model_validator(mode="after")
    def retained_fits_cohort(self) -> Self:
        for day, retained in self.retained.items():
            if int(day) <= 0:
                raise ValueError(f"retention horizon {day} must be positive")
            if retained > self.cohort_size:
                raise ValueError(f"retained day {day} exceeds cohort_size on {self.cohort_id}")
        return self

    def retained_on(self, day: int) -> int:
        key = str(day)
        if key not in self.retained:
            raise KeyError(key)
        return self.retained[key]


class MediaMention(BaseModel):
    """An earned mention. Leave impressions empty to use the configured fallback."""

    model_config = _MODEL

    mention_id: IdToken
    event_id: IdToken | None = None
    source_type: MediaType
    impressions: NonNegInt | None = None
    mention_count: PosInt = 1
    outlet: str = Field(min_length=1, max_length=200)

    @model_validator(mode="before")
    @classmethod
    def blanks(cls, data: object) -> object:
        return _blank_to_none(data, ("event_id", "impressions"))


class PipelineConfig(BaseModel):
    """Knobs that change the estimates. Every value is echoed on the report."""

    model_config = _MODEL

    dataset_label: str = "unlabeled"
    dataset_note: str = ""
    synthetic: bool = Field(
        False,
        description="True when every row is fictional. The sample dataset sets this.",
    )
    currency: Literal["USD"] = "USD"
    halo_multiplier: NonNegFloat = Field(
        1.0,
        description="Scales gross incremental lift before tracked outcomes are subtracted.",
    )
    confidence_z: NonNegFloat = Field(1.96, description="Interval half-width in standard errors.")
    retention_horizons_days: list[PosInt] = Field(default_factory=lambda: [1, 7, 30])
    cpm_benchmarks_usd: dict[str, NonNegFloat] = Field(default_factory=dict)
    impressions_per_mention: dict[str, NonNegInt] = Field(default_factory=dict)
    contribution_margin: float = Field(
        1.0,
        gt=0,
        le=1,
        description="Share of revenue that is contribution. 1 keeps ROI on gross revenue.",
    )
    default_aov_usd: NonNegFloat = Field(
        40,
        description="Used only when no tracked first purchase is available to compute AOV.",
    )
    arpu_per_active_day_usd: NonNegFloat = Field(
        1.5,
        description="Revenue per expected active day in the modeled retention LTV.",
    )
    ltv_horizon_days: PosInt = 30
    include_ave_in_roi: bool = False
    organic_method: OrganicMethod = "auto"
    event_budget_cap_usd: NonNegFloat | None = Field(
        1000,
        description=(
            "Per-event cost cap in USD. Events above the cap are flagged. "
            "Null disables the check. The default is 1000."
        ),
    )

    @model_validator(mode="after")
    def normalize(self) -> Self:
        horizons = list(self.retention_horizons_days)
        if len(horizons) != len(set(horizons)):
            raise ValueError("retention_horizons_days must be unique")
        self.retention_horizons_days = sorted(horizons)
        cpm, impressions = merge_benchmarks(
            dict(self.cpm_benchmarks_usd),
            dict(self.impressions_per_mention),
        )
        self.cpm_benchmarks_usd = cpm
        self.impressions_per_mention = impressions
        return self


ObjectiveMetric = Literal[
    "attendees",
    "registered",
    "show_rate",
    "attrition_rate",
    "engaged",
    "engagement_rate",
    "leads",
    "nps",
    "satisfaction_mean",
    "survey_response_rate",
    "cost_usd",
    "tracked_installs",
    "tracked_first_purchases",
]
ObjectiveDirection = Literal["at_least", "at_most"]
VenueFit = Literal["good", "adequate", "poor"]
TrafficLevel = Literal["low", "adequate", "high"]
SetupEase = Literal["smooth", "minor_issues", "difficult"]
ThemeSentiment = Literal["positive", "negative", "mixed"]


class EventObjective(BaseModel):
    """A goal set before the event. Actuals are computed, not typed in."""

    model_config = _MODEL

    objective_id: IdToken
    event_id: IdToken
    name: str = Field(min_length=1, max_length=160)
    metric: ObjectiveMetric
    target: float
    direction: ObjectiveDirection = "at_least"


class SurveySummary(BaseModel):
    """Pre-bucketed post-event survey. Promoters, passives, and detractors must sum to responses.

    NPS uses the standard buckets: promoters 9–10, passives 7–8, detractors 0–6.
    This model does not rescore individual answers.
    """

    model_config = _MODEL

    survey_id: IdToken
    event_id: IdToken
    invitations: NonNegInt
    responses: NonNegInt
    promoters: NonNegInt
    passives: NonNegInt
    detractors: NonNegInt
    satisfaction_mean: float | None = Field(
        None, ge=1, le=5, description="Mean satisfaction on a 1 to 5 scale."
    )
    would_return: NonNegInt | None = None

    @model_validator(mode="after")
    def buckets_match_responses(self) -> Self:
        if self.responses > self.invitations:
            raise ValueError(f"{self.survey_id}: responses cannot exceed invitations")
        counted = self.promoters + self.passives + self.detractors
        if counted != self.responses:
            raise ValueError(
                f"{self.survey_id}: promoters + passives + detractors must equal responses"
            )
        if self.would_return is not None and self.would_return > self.responses:
            raise ValueError(f"{self.survey_id}: would_return cannot exceed responses")
        return self


class SurveyTheme(BaseModel):
    """A coded open-text theme. Counts are already tallied."""

    model_config = _MODEL

    theme_id: IdToken
    event_id: IdToken
    theme: str = Field(min_length=1, max_length=160)
    sentiment: ThemeSentiment
    mentions: PosInt


class LogisticsNote(BaseModel):
    """Venue and on-site operations. issues may be a pipe-separated CSV cell."""

    model_config = _MODEL

    event_id: IdToken
    venue_fit: VenueFit
    issues: list[str] = Field(default_factory=list)
    notes: str = ""

    @model_validator(mode="before")
    @classmethod
    def split_issues(cls, data: object) -> object:
        if not isinstance(data, dict) or not isinstance(data.get("issues"), str):
            return data
        cleaned = dict(data)
        raw = cleaned["issues"].strip()
        cleaned["issues"] = [part.strip() for part in raw.split("|") if part.strip()]
        return cleaned


class DemographicSlice(BaseModel):
    """One slice of the audience. Slices for an event should not sum past attendance."""

    model_config = _MODEL

    event_id: IdToken
    segment: str = Field(min_length=1, max_length=80)
    count: NonNegInt


class ExhibitorFeedback(BaseModel):
    """Sponsor or booth-operator read of the activation. One row per event."""

    model_config = _MODEL

    event_id: IdToken
    foot_traffic: TrafficLevel
    lead_quality: TrafficLevel
    setup: SetupEase
    notes: str = ""


class EventPlan(BaseModel):
    """Approved spend for one event, in USD, before actuals."""

    model_config = _MODEL

    event_id: IdToken
    planned_budget_usd: NonNegFloat


class ChannelBundle(BaseModel):
    """A complete channel extract: costs, outcomes, baselines, retention, and media."""

    model_config = _MODEL

    events: list[Event]
    attendance: list[Attendance]
    tracked: list[TrackedConversion]
    baselines: list[BaselineObservation]
    retention: list[RetentionCohort]
    media: list[MediaMention]
    objectives: list[EventObjective] = Field(default_factory=list)
    surveys: list[SurveySummary] = Field(default_factory=list)
    survey_themes: list[SurveyTheme] = Field(default_factory=list)
    logistics: list[LogisticsNote] = Field(default_factory=list)
    demographics: list[DemographicSlice] = Field(default_factory=list)
    exhibitors: list[ExhibitorFeedback] = Field(default_factory=list)
    plans: list[EventPlan] = Field(default_factory=list)
    config: PipelineConfig = Field(default_factory=PipelineConfig)

    @model_validator(mode="after")
    def references_resolve(self) -> Self:
        cross_check(self)
        return self


class OrganicLiftRequest(BaseModel):
    """Inputs for the organic-lift tool, without costs or media."""

    model_config = _MODEL

    events: list[Event]
    baselines: list[BaselineObservation]
    tracked: list[TrackedConversion] = Field(default_factory=list)
    halo_multiplier: NonNegFloat = 1.0
    confidence_z: NonNegFloat = 1.96
    organic_method: OrganicMethod = "auto"

    @model_validator(mode="after")
    def references_resolve(self) -> Self:
        _check_events(self.events)
        _check_tracked(self.tracked, {event.event_id for event in self.events})
        _check_baselines(self.baselines, {event.event_id: event for event in self.events})
        return self


class RetentionRequest(BaseModel):
    """Inputs for the retention tool."""

    model_config = _MODEL

    retention: list[RetentionCohort]
    retention_horizons_days: list[PosInt] = Field(default_factory=lambda: [1, 7, 30])
    arpu_per_active_day_usd: NonNegFloat = 1.5
    confidence_z: NonNegFloat = 1.96

    @model_validator(mode="after")
    def horizons_present(self) -> Self:
        horizons = list(self.retention_horizons_days)
        if len(horizons) != len(set(horizons)):
            raise ValueError("retention_horizons_days must be unique")
        self.retention_horizons_days = sorted(horizons)
        _check_retention(self.retention, set(), self.retention_horizons_days, require_events=False)
        return self


class AdvertisingRequest(BaseModel):
    """Inputs for the advertising-value tool. Partial CPM maps inherit the defaults."""

    model_config = _MODEL

    media: list[MediaMention]
    cpm_benchmarks_usd: dict[str, NonNegFloat] = Field(default_factory=dict)
    impressions_per_mention: dict[str, NonNegInt] = Field(default_factory=dict)
    include_in_roi: bool = False

    @model_validator(mode="after")
    def fill_benchmarks(self) -> Self:
        cpm, impressions = merge_benchmarks(
            dict(self.cpm_benchmarks_usd),
            dict(self.impressions_per_mention),
        )
        self.cpm_benchmarks_usd = cpm
        self.impressions_per_mention = impressions
        _check_media(self.media, set(), require_events=False)
        return self


class ChannelRoiRequest(BaseModel):
    """Numeric inputs for a standalone ROI calculation.

    Organic low and high are the unfloored interval endpoints. The point counts
    must already be floored at zero. Bands clamp negative endpoints at zero.
    """

    model_config = _MODEL

    cost_usd: NonNegFloat
    tracked_first_purchase_revenue_usd: NonNegFloat
    tracked_first_purchases: NonNegInt
    tracked_installs: NonNegInt
    organic_known: bool = True
    organic_installs: NonNegFloat = 0
    organic_installs_low: float = 0
    organic_installs_high: float = 0
    organic_first_purchases: NonNegFloat = 0
    organic_first_purchases_low: float = 0
    organic_first_purchases_high: float = 0
    field_ltv_per_user_usd: NonNegFloat | None = None
    modeled_incremental_ltv_per_user_usd: NonNegFloat | None = None
    advertising_value_usd: NonNegFloat = 0
    contribution_margin: float = Field(1.0, gt=0, le=1)
    default_aov_usd: NonNegFloat = 40
    ltv_horizon_days: PosInt = 30
    include_ave_in_roi: bool = False

    @model_validator(mode="after")
    def intervals_ordered(self) -> Self:
        if self.organic_installs_high < self.organic_installs_low:
            raise ValueError("organic_installs_high must be >= organic_installs_low")
        if self.organic_first_purchases_high < self.organic_first_purchases_low:
            raise ValueError("organic_first_purchases_high must be >= organic_first_purchases_low")
        if self.tracked_first_purchases > self.tracked_installs:
            raise ValueError("tracked_first_purchases cannot exceed tracked_installs")
        return self


def cross_check(bundle: ChannelBundle) -> None:
    """Reject dangling ids, duplicate keys, and baseline pairs that cannot be differenced."""
    _check_events(bundle.events)
    events = {event.event_id: event for event in bundle.events}
    _check_attendance(bundle.attendance, events)
    _check_tracked(bundle.tracked, set(events))
    _check_baselines(bundle.baselines, events)
    _check_retention(
        bundle.retention,
        set(events),
        bundle.config.retention_horizons_days,
        require_events=True,
    )
    _check_media(bundle.media, set(events), require_events=True)
    _check_post_event(bundle, set(events))


def _check_events(events: list[Event]) -> None:
    if not events:
        raise ValueError("events must not be empty")
    ids = [event.event_id for event in events]
    duplicates = _duplicates(ids)
    if duplicates:
        raise ValueError(f"duplicate event_id: {duplicates}")


def _check_attendance(rows: list[Attendance], events: dict[str, Event]) -> None:
    ids = [row.event_id for row in rows]
    duplicates = _duplicates(ids)
    if duplicates:
        raise ValueError(f"duplicate attendance for event_id: {duplicates}")
    missing = sorted(set(events) - set(ids))
    extra = sorted(set(ids) - set(events))
    if missing:
        raise ValueError(f"missing attendance for: {missing}")
    if extra:
        raise ValueError(f"attendance references unknown events: {extra}")


def _check_tracked(rows: list[TrackedConversion], event_ids: set[str]) -> None:
    unknown = sorted({row.event_id for row in rows if row.event_id not in event_ids})
    if unknown:
        raise ValueError(f"tracked conversions reference unknown events: {unknown}")


def _check_baselines(rows: list[BaselineObservation], events: dict[str, Event]) -> None:
    obs_dupes = _duplicates([row.observation_id for row in rows])
    if obs_dupes:
        raise ValueError(f"duplicate observation_id: {obs_dupes}")
    seen: set[tuple[str, str, str]] = set()
    indexed: dict[tuple[str, str, str], BaselineObservation] = {}
    for row in rows:
        event = events.get(row.event_id)
        if event is None:
            raise ValueError(
                f"baseline {row.observation_id} references unknown event {row.event_id}"
            )
        key = (row.event_id, row.metric, row.role)
        if key in seen:
            raise ValueError(f"duplicate baseline role for {key}")
        seen.add(key)
        indexed[key] = row
        if row.role in ("event", "pre") and row.region != event.region:
            raise ValueError(
                f"baseline {row.observation_id} region {row.region} does not match "
                f"event region {event.region}"
            )
    for event in events.values():
        for metric in ("installs", "first_purchases"):
            event_row = indexed.get((event.event_id, metric, "event"))
            for role in ("control", "pre"):
                other = indexed.get((event.event_id, metric, role))
                if event_row and other and event_row.exposure_unit != other.exposure_unit:
                    raise ValueError(
                        f"exposure_unit mismatch for {event.event_id} {metric} "
                        f"between event and {role}"
                    )


def _check_retention(
    rows: list[RetentionCohort],
    event_ids: set[str],
    horizons: list[int],
    *,
    require_events: bool,
) -> None:
    dupes = _duplicates([row.cohort_id for row in rows])
    if dupes:
        raise ValueError(f"duplicate cohort_id: {dupes}")
    for row in rows:
        if require_events and row.event_id and row.event_id not in event_ids:
            raise ValueError(f"cohort {row.cohort_id} references unknown event {row.event_id}")
        missing = [day for day in horizons if str(day) not in row.retained]
        if missing:
            raise ValueError(f"cohort {row.cohort_id} is missing retention days {missing}")
    for source in ("field", "baseline", "other_channel"):
        group = [row for row in rows if row.source == source]
        present = [row.cumulative_revenue_usd is not None for row in group]
        if present and any(present) and not all(present):
            raise ValueError(
                f"{source} cohorts must all include cumulative_revenue_usd or all omit it"
            )


def _check_media(rows: list[MediaMention], event_ids: set[str], *, require_events: bool) -> None:
    dupes = _duplicates([row.mention_id for row in rows])
    if dupes:
        raise ValueError(f"duplicate mention_id: {dupes}")
    if not require_events:
        return
    unknown = sorted(
        {row.event_id for row in rows if row.event_id and row.event_id not in event_ids}
    )
    if unknown:
        raise ValueError(f"media mentions reference unknown events: {unknown}")


def _check_post_event(bundle: ChannelBundle, event_ids: set[str]) -> None:
    """Referential checks for the optional post-event inputs."""
    _require_known(
        "objective",
        [row.objective_id for row in bundle.objectives],
        [row.event_id for row in bundle.objectives],
        event_ids,
    )
    _require_known(
        "survey",
        [row.survey_id for row in bundle.surveys],
        [row.event_id for row in bundle.surveys],
        event_ids,
    )
    if _duplicates([row.event_id for row in bundle.surveys]):
        raise ValueError("only one survey summary is allowed per event")
    _require_known(
        "survey theme",
        [row.theme_id for row in bundle.survey_themes],
        [row.event_id for row in bundle.survey_themes],
        event_ids,
    )
    if _duplicates([row.event_id for row in bundle.logistics]):
        raise ValueError("only one logistics note is allowed per event")
    unknown_logistics = sorted(
        {row.event_id for row in bundle.logistics if row.event_id not in event_ids}
    )
    if unknown_logistics:
        raise ValueError(f"logistics reference unknown events: {unknown_logistics}")
    demo_keys = [(row.event_id, row.segment) for row in bundle.demographics]
    if len(demo_keys) != len(set(demo_keys)):
        raise ValueError("duplicate demographic segment for an event")
    unknown_demo = sorted(
        {row.event_id for row in bundle.demographics if row.event_id not in event_ids}
    )
    if unknown_demo:
        raise ValueError(f"demographics reference unknown events: {unknown_demo}")
    if _duplicates([row.event_id for row in bundle.exhibitors]):
        raise ValueError("only one exhibitor note is allowed per event")
    unknown_exhibitor = sorted(
        {row.event_id for row in bundle.exhibitors if row.event_id not in event_ids}
    )
    if unknown_exhibitor:
        raise ValueError(f"exhibitor feedback references unknown events: {unknown_exhibitor}")
    if _duplicates([row.event_id for row in bundle.plans]):
        raise ValueError("only one planned budget is allowed per event")
    unknown_plans = sorted({row.event_id for row in bundle.plans if row.event_id not in event_ids})
    if unknown_plans:
        raise ValueError(f"plans reference unknown events: {unknown_plans}")
    attendance = {row.event_id: row.attendees for row in bundle.attendance}
    totals: dict[str, int] = {}
    for row in bundle.demographics:
        totals[row.event_id] = totals.get(row.event_id, 0) + row.count
    for event_id, total in sorted(totals.items()):
        if total > attendance.get(event_id, 0):
            raise ValueError(
                f"demographic counts for {event_id} ({total}) exceed attendees "
                f"({attendance.get(event_id, 0)})"
            )


def _require_known(label: str, ids: list[str], event_refs: list[str], event_ids: set[str]) -> None:
    dupes = _duplicates(ids)
    if dupes:
        raise ValueError(f"duplicate {label} id: {dupes}")
    unknown = sorted({event_id for event_id in event_refs if event_id not in event_ids})
    if unknown:
        raise ValueError(f"{label} references unknown events: {unknown}")


def _duplicates(values: list[str]) -> list[str]:
    seen: set[str] = set()
    dupes: list[str] = []
    for value in values:
        if value in seen and value not in dupes:
            dupes.append(value)
        seen.add(value)
    return dupes


def _day_key(value: object) -> str:
    try:
        day = int(str(value))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"retention day {value!r} is not an integer") from exc
    return str(day)

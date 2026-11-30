"""Report objects. Field names are the contract an agent should read."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Confidence = Literal["high", "medium", "low", "unknown"]
Direction = Literal["positive", "negative", "indeterminate", "flat", "unknown"]
WarningCode = Literal[
    "shared_region_variance_assumed_independent",
    "overlapping_events_same_region",
    "tracked_exceeds_incremental",
    "negative_incremental",
    "missing_baseline",
    "impressions_estimated",
    "no_retention_cohorts",
    "no_field_cohort",
    "no_baseline_cohort",
    "field_cohort_size_differs_from_blended_installs",
    "large_halo_multiplier",
    "halo_multiplier_is_zero",
    "zero_cost",
    "organic_unknown",
    "control_region_matches_event_region",
    "baseline_window_outside_event",
    "ave_included_in_roi",
    "partial_organic_coverage",
    "zero_organic_outcomes",
    "zero_inorganic_outcomes",
    "duplicate_tracking_code",
    "organic_inclusive_without_ltv",
    "event_over_budget",
]

_MODEL = ConfigDict(extra="forbid")


class WarningItem(BaseModel):
    model_config = _MODEL

    code: WarningCode
    message: str
    event_id: str | None = None
    metric: str | None = None


class CountEstimate(BaseModel):
    """A point estimate and an unfloored interval.

    For organic counts, `point` is floored at zero and `unfloored` is not.
    `low` and `high` are always the unfloored interval. Confidence and direction
    describe that unfloored interval, not the floored point.
    """

    model_config = _MODEL

    point: float
    unfloored: float
    low: float
    high: float
    standard_error: float
    confidence: Confidence
    direction: Direction


class UnitCost(BaseModel):
    model_config = _MODEL

    outcome: str
    outcome_count: float | None
    cost_usd: float
    unit_cost_usd: float | None
    allocation: Literal["fully_loaded", "blended"]
    formula: str


class UnitCostBlock(BaseModel):
    model_config = _MODEL

    organic: UnitCost
    inorganic: UnitCost
    blended: UnitCost
    reading: str


class OrganicMetricBreakdown(BaseModel):
    model_config = _MODEL

    metric: str
    tracked_total: float
    tracked_subtracted: float
    tracked_not_in_baseline: float
    incremental: CountEstimate | None
    organic: CountEstimate | None
    method: str
    events_covered: int
    events_missing_baseline: int


class EventOrganic(BaseModel):
    model_config = _MODEL

    event_id: str
    metric: str
    method: str | None
    event_region: str
    baseline_region: str | None
    baseline_role: str | None
    event_observation_id: str | None
    baseline_observation_id: str | None
    event_rate: float | None
    baseline_rate: float | None
    exposure: float | None
    exposure_unit: str | None
    tracked: float
    incremental: CountEstimate | None
    organic: CountEstimate | None


class OrganicSplit(BaseModel):
    model_config = _MODEL

    halo_multiplier: float
    confidence_z: float
    variance_model: str
    methodology: str
    installs: OrganicMetricBreakdown
    first_purchases: OrganicMetricBreakdown
    by_event: list[EventOrganic]


class RetentionHorizon(BaseModel):
    model_config = _MODEL

    day: int
    field_rate: float | None
    baseline_rate: float | None
    other_channel_rate: float | None
    difference_vs_baseline: float | None
    difference_low: float | None
    difference_high: float | None
    standard_error: float | None
    confidence: Confidence
    direction: Direction


class RetentionResult(BaseModel):
    model_config = _MODEL

    horizons: list[RetentionHorizon]
    field_cohort_size: int | None
    baseline_cohort_size: int | None
    other_channel_cohort_size: int | None
    other_channel_label: str | None
    expected_active_days_field: float | None
    expected_active_days_baseline: float | None
    modeled_incremental_ltv_per_user_usd: float | None
    modeled_incremental_ltv_total_usd: float | None
    observed_ltv_per_user_field_usd: float | None
    observed_ltv_per_user_baseline_usd: float | None
    observed_ltv_per_user_other_channel_usd: float | None
    observed_ltv_difference_per_user_usd: float | None
    incremental_ltv_per_user_usd: float | None
    incremental_ltv_basis: str
    arpu_per_active_day_usd: float
    active_day_model: str


class AdvertisingLine(BaseModel):
    model_config = _MODEL

    mention_id: str
    event_id: str | None
    source_type: str
    outlet: str
    mention_count: int
    impressions: int
    impressions_are_estimated: bool
    cpm_usd: float
    value_usd: float


class AdvertisingResult(BaseModel):
    model_config = _MODEL

    total_value_usd: float
    total_impressions: int
    mention_count: int
    by_source_type_usd: dict[str, float]
    lines: list[AdvertisingLine]
    included_in_roi: bool
    cpm_benchmarks_usd: dict[str, float]
    estimate_note: str


class RoiView(BaseModel):
    model_config = _MODEL

    name: str
    revenue_usd: float | None
    contribution_usd: float | None
    cost_usd: float
    roas: float | None
    roi: float | None
    roas_at_organic_low: float | None
    roas_at_organic_high: float | None
    roi_at_organic_low: float | None
    roi_at_organic_high: float | None
    payback_days: float | None
    pays_back_within_horizon: bool | None
    payback_days_at_organic_low: float | None
    payback_days_at_organic_high: float | None
    pays_back_at_organic_low: bool | None
    pays_back_at_organic_high: bool | None
    formula: str


class RoiResult(BaseModel):
    model_config = _MODEL

    contribution_margin: float
    aov_usd: float
    aov_source: str
    ltv_per_acquired_user_usd: float | None
    ltv_source: str
    day0_first_purchase_revenue_usd: float | None
    advertising_value_usd: float
    advertising_value_included: bool
    organic_interval_clamped_at_zero: bool
    ltv_horizon_days: int
    scenario_note: str
    payback_note: str
    paid_only: RoiView
    blended: RoiView
    organic_inclusive: RoiView


class EventSummary(BaseModel):
    model_config = _MODEL

    event_id: str
    name: str
    event_type: str
    region: str
    start_date: date
    end_date: date
    cost_usd: float
    attendees: int
    engaged: int
    leads: int
    tracked_installs: int
    tracked_first_purchases: int
    tracked_first_purchase_revenue_usd: float
    organic_installs: float | None
    organic_first_purchases: float | None
    blended_cpi_usd: float | None
    blended_cpftp_usd: float | None
    budget_cap_usd: float | None
    over_budget: bool


class InputsSummary(BaseModel):
    model_config = _MODEL

    events: int
    attendance_rows: int
    tracked_rows: int
    baseline_rows: int
    retention_rows: int
    media_rows: int
    total_cost_usd: float
    tracked_installs: int
    tracked_first_purchases: int
    tracked_first_purchase_revenue_usd: float
    attendees: int
    engaged: int
    leads: int
    cost_per_attendee_usd: float | None
    cost_per_engaged_usd: float | None


class Assumptions(BaseModel):
    model_config = _MODEL

    currency: Literal["USD"]
    dataset_label: str
    dataset_note: str
    synthetic: bool
    halo_multiplier: float
    confidence_z: float
    organic_method: str
    organic_methodology: str
    cpi_allocation: str
    cpi_reading: str
    retention_horizons_days: list[int]
    cpm_benchmarks_usd: dict[str, float]
    impressions_per_mention: dict[str, int]
    contribution_margin: float
    default_aov_usd: float
    arpu_per_active_day_usd: float
    ltv_horizon_days: int
    include_ave_in_roi: bool
    event_budget_cap_usd: float | None
    active_day_model: str
    advertising_value_note: str
    payback_note: str
    variance_model: str
    limitations: list[str]


class ChannelReport(BaseModel):
    """Full channel report. Money is USD. Organic figures and advertising value are estimates."""

    model_config = _MODEL

    report_schema_version: str = "1"
    package_version: str
    currency: Literal["USD"] = "USD"
    input_fingerprint: str
    assumptions: Assumptions
    inputs_summary: InputsSummary
    events: list[EventSummary]
    cpi: UnitCostBlock
    cpftp: UnitCostBlock
    organic_split: OrganicSplit
    retention: RetentionResult
    advertising_value: AdvertisingResult
    roi: RoiResult
    warnings: list[WarningItem]
    narrative: list[str] = Field(default_factory=list)

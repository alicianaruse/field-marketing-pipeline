"""Text an agent can read without opening the README.

These strings are copied into every report so the numbers travel with the
assumptions that produced them.
"""

ORGANIC_METHODOLOGY = (
    "Gross incremental outcomes equal (event-region rate - baseline rate) "
    "times event exposure times the halo multiplier. The rate is count divided "
    "by exposure. Exposure is an analyst-supplied denominator, such as thousand "
    "person-days, and is not inferred from the dates. The preferred baseline is a "
    "control region observed over the same window. If no control row exists, the "
    "baseline is the pre-period for that event. Inorganic outcomes are tracked "
    "installs or first purchases from QR codes, promo codes, and tracked links. "
    "Organic equals max(0, gross incremental - tracked outcomes on events that "
    "have a baseline). The reported interval is the unfloored estimate plus or "
    "minus z times the standard error, so it may fall below zero. Counts are "
    "treated as independent Poisson draws and exposure is treated as known. "
    "Rolled-up standard errors add in quadrature."
)

ACTIVE_DAY_MODEL = (
    "Expected active days treat retention as a step function. The days after the "
    "previous horizon through the current horizon are valued at the retention rate "
    "measured at the current horizon. With horizons of 1, 7, and 30 that is 1 day "
    "at D1, 6 days at D7, and 23 days at D30. Modeled incremental LTV is the "
    "difference in expected active days times ARPU per active day. This is the "
    "LTV implied by the retention-rate difference, not a fitted survival curve."
)

CPI_READING = (
    "Organic and inorganic unit costs are fully loaded alternative readings of the "
    "same channel spend: each divides total cost by that bucket's outcomes. They "
    "are not additive. Blended divides total cost by organic plus inorganic "
    "outcomes and is the figure to compare with another channel's blended CPI."
)

AVE_NOTE = (
    "Advertising value equivalency is an estimate: impressions divided by 1,000, "
    "times a configurable CPM benchmark. Rows without impressions use "
    "impressions_per_mention times mention count, and those rows are flagged. "
    "This is not cash received, not incremental profit, and not a substitute for "
    "customer revenue. It is excluded from ROI unless include_ave_in_roi is true."
)

PAYBACK_NOTE = (
    "Payback uses contribution after the configured margin. Day-0 contribution is "
    "first-purchase revenue only. In the organic-inclusive view, value after day 0 "
    "is realized in a straight line across ltv_horizon_days. Payback is 0 when "
    "day-0 contribution already covers cost, and it is null when contribution "
    "through the horizon never covers cost. Advertising value is never included "
    "in payback."
)

ROI_SCENARIO_NOTE = (
    "ROAS and payback bands rerun each view at the low and high ends of the "
    "organic interval. Negative organic counts are clamped at zero for those "
    "scenarios. The band is a sensitivity range, not a formal combined confidence "
    "interval for ROAS."
)

VARIANCE_MODEL = "independent_poisson_counts_known_exposure"

LIMITATIONS = [
    "Organic lift is a baseline comparison, not a randomized experiment. Anything else that changed in the event region or the control region is mixed into the estimate.",
    "The Poisson interval ignores uncertainty in the exposure denominator and correlation across events. Shared regions make the rolled-up interval look tighter than it is.",
    "The halo multiplier is an analyst judgment. It scales gross incremental lift before tracked conversions are subtracted.",
    "Tracked conversions are treated as a complete count of inorganic outcomes. Incomplete tracking moves outcomes into the organic estimate.",
    "Fully loaded CPI and CPFTP assign the entire channel cost to each bucket. Do not add the organic unit cost to the inorganic unit cost.",
    "Advertising value equivalency prices impressions at the configured CPMs. Those benchmarks are inputs, not measurements, and the result is not cash.",
    "The retention active-day model is a step function across the configured horizons. It is not a survival curve.",
    "When a field cohort has observed revenue, organic-inclusive ROI values acquisitions at that gross LTV. The retention section still reports, separately, the LTV implied only by the retention-rate gap.",
    "One field LTV is applied to both tracked and organic acquisitions.",
    "Payback spreads post-day-0 value evenly across the LTV horizon. It is a planning sketch.",
    "All money is USD. This package does not convert currencies.",
    "The dataset shipped in examples/ is synthetic. Do not read it as a real program's performance.",
]

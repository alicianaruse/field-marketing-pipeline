# Field marketing channel report

Currency: USD. Dataset: synthetic_example. Fingerprint: `a858cf4672cd5d66`. Schema: 1. Package: 0.1.0.

Fictional field-marketing series created for this repository. Every event, outlet, region, and figure is synthetic. Currency is USD.

## Reading

- This synthetic example field-marketing report covers 6 events and $45,900.00 of cost. All money is USD.
- Tracked installs are 1,125 and estimated organic installs are 665 with unfloored interval 543.3852 to 786.6148 (high, positive). Tracked first purchases are 201 and estimated organic first purchases are 130 with unfloored interval 80.3768 to 179.6232 (medium, positive). Halo multiplier is 1.0. The organic point is floored at zero; the interval is not.
- Fully loaded inorganic CPI is $40.80 and fully loaded organic CPI is $69.02. Blended CPI is $25.64. Fully loaded inorganic CPFTP is $228.36, organic CPFTP is $353.08, and blended CPFTP is $138.67. The fully loaded figures are alternative readings of the same spend, not additive.
- Retention versus baseline: D1 field 50.00% vs baseline 40.00% (difference 10.00%, medium); D7 field 40.00% vs baseline 25.00% (difference 15.00%, high); D30 field 20.00% vs baseline 12.00% (difference 8.00%, medium). Incremental LTV implied by the retention-rate gap is $4.26 per field user (modeled_from_retention_rate_difference).
- Advertising value equivalency is $31,905.00. This is an estimate from impressions and CPM benchmarks, and it is excluded from ROI.
- Paid-only ROAS is 0.246078 on tracked first purchases (does not pay back within the horizon). Blended ROAS is 0.405234 (does not pay back within the horizon). Organic-inclusive ROAS is 1.754902 using observed_field_cohort_gross_ltv (payback 13.22 days). Compare paid-only with channels that count only tracked conversions, and organic-inclusive with channels that claim the full value of acquired users.
- Warnings on this run: impressions_estimated, shared_region_variance_assumed_independent.

## Assumptions

- Halo multiplier: 1.0
- Confidence z: 1.96
- Organic method: auto
- Contribution margin: 1.0
- ARPU per active day: $1.50
- LTV horizon: 30 days
- Advertising value in ROI: no
- CPM benchmarks (USD): earned_media $15.00, influencer $12.00, press $22.00, social $7.50

Gross incremental outcomes equal (event-region rate - baseline rate) times event exposure times the halo multiplier. The rate is count divided by exposure. Exposure is an analyst-supplied denominator, such as thousand person-days, and is not inferred from the dates. The preferred baseline is a control region observed over the same window. If no control row exists, the baseline is the pre-period for that event. Inorganic outcomes are tracked installs or first purchases from QR codes, promo codes, and tracked links. Organic equals max(0, gross incremental - tracked outcomes on events that have a baseline). The reported interval is the unfloored estimate plus or minus z times the standard error, so it may fall below zero. Counts are treated as independent Poisson draws and exposure is treated as known. Rolled-up standard errors add in quadrature.

Expected active days treat retention as a step function. The days after the previous horizon through the current horizon are valued at the retention rate measured at the current horizon. With horizons of 1, 7, and 30 that is 1 day at D1, 6 days at D7, and 23 days at D30. Modeled incremental LTV is the difference in expected active days times ARPU per active day. This is the LTV implied by the retention-rate difference, not a fitted survival curve.

Advertising value equivalency is an estimate: impressions divided by 1,000, times a configurable CPM benchmark. Rows without impressions use impressions_per_mention times mention count, and those rows are flagged. This is not cash received, not incremental profit, and not a substitute for customer revenue. It is excluded from ROI unless include_ave_in_roi is true.

Payback uses contribution after the configured margin. Day-0 contribution is first-purchase revenue only. In the organic-inclusive view, value after day 0 is realized in a straight line across ltv_horizon_days. Payback is 0 when day-0 contribution already covers cost, and it is null when contribution through the horizon never covers cost. Advertising value is never included in payback.

### Limitations

- Organic lift is a baseline comparison, not a randomized experiment. Anything else that changed in the event region or the control region is mixed into the estimate.
- The Poisson interval ignores uncertainty in the exposure denominator and correlation across events. Shared regions make the rolled-up interval look tighter than it is.
- The halo multiplier is an analyst judgment. It scales gross incremental lift before tracked conversions are subtracted.
- Tracked conversions are treated as a complete count of inorganic outcomes. Incomplete tracking moves outcomes into the organic estimate.
- Fully loaded CPI and CPFTP assign the entire channel cost to each bucket. Do not add the organic unit cost to the inorganic unit cost.
- Advertising value equivalency prices impressions at the configured CPMs. Those benchmarks are inputs, not measurements, and the result is not cash.
- The retention active-day model is a step function across the configured horizons. It is not a survival curve.
- When a field cohort has observed revenue, organic-inclusive ROI values acquisitions at that gross LTV. The retention section still reports, separately, the LTV implied only by the retention-rate gap.
- One field LTV is applied to both tracked and organic acquisitions.
- Payback spreads post-day-0 value evenly across the LTV horizon. It is a planning sketch.
- All money is USD. This package does not convert currencies.
- The dataset shipped in examples/ is synthetic. Do not read it as a real program's performance.

## Cost and reach

- Events: 6
- Total cost: $45,900.00
- Attendees: 11,510 ($3.99 per attendee)
- Engaged: 2,480 ($18.51 per engaged person)
- Leads: 870

## CPI and CPFTP

Organic and inorganic unit costs are fully loaded alternative readings of the same channel spend: each divides total cost by that bucket's outcomes. They are not additive. Blended divides total cost by organic plus inorganic outcomes and is the figure to compare with another channel's blended CPI.

| Metric | Organic, fully loaded | Inorganic, fully loaded | Blended |
| --- | ---: | ---: | ---: |
| CPI | $69.02 | $40.80 | $25.64 |
| CPFTP | $353.08 | $228.36 | $138.67 |

## Organic and inorganic split

Variance model: `independent_poisson_counts_known_exposure`. Install method: `mixed`. First-purchase method: `mixed`.

| Outcome | Tracked | Organic point | Unfloored interval | Confidence |
| --- | ---: | ---: | --- | --- |
| Installs | 1,125 | 665 | 543.3852 to 786.6148 | high |
| First purchases | 201 | 130 | 80.3768 to 179.6232 | medium |

Tracked counts are observed. Organic points are floored at zero. Intervals are not.

| Event | Metric | Method | Baseline | Tracked | Organic point | Interval |
| --- | --- | --- | --- | ---: | ---: | --- |
| evt_redcedar_campus | installs | event_vs_control | prairie (control) | 95 | 65 | 27.8116 to 102.1884 |
| evt_redcedar_campus | first_purchases | event_vs_control | prairie (control) | 16 | 12 | -2.1338 to 26.1338 |
| evt_harborlight_meetup | installs | event_vs_control | inland (control) | 70 | 30 | -1.6041 to 61.6041 |
| evt_harborlight_meetup | first_purchases | event_vs_control | inland (control) | 15 | 9 | -4.5793 to 22.5793 |
| evt_harborlight_street | installs | event_vs_control | inland (control) | 170 | 70 | 21.9900 to 118.0100 |
| evt_harborlight_street | first_purchases | event_vs_control | inland (control) | 28 | 20 | 1.2003 to 38.7997 |
| evt_northline_booth | installs | event_vs_control | southline (control) | 450 | 250 | 174.0895 to 325.9105 |
| evt_northline_booth | first_purchases | event_vs_control | southline (control) | 88 | 52 | 20.3959 to 83.6041 |
| evt_lakeshore_ambassadors | installs | event_vs_control | ridge (control) | 70 | 20 | -9.7249 to 49.7249 |
| evt_lakeshore_ambassadors | first_purchases | event_vs_control | ridge (control) | 15 | 6 | -6.2402 to 18.2402 |
| evt_milltown_festival | installs | pre_post | milltown (pre) | 270 | 230 | 171.2000 to 288.8000 |
| evt_milltown_festival | first_purchases | pre_post | milltown (pre) | 39 | 31 | 6.9950 to 55.0050 |

## Retention

Expected active days treat retention as a step function. The days after the previous horizon through the current horizon are valued at the retention rate measured at the current horizon. With horizons of 1, 7, and 30 that is 1 day at D1, 6 days at D7, and 23 days at D30. Modeled incremental LTV is the difference in expected active days times ARPU per active day. This is the LTV implied by the retention-rate difference, not a fitted survival curve.

| Horizon | Field | Baseline | Other channel | Difference | Interval | Confidence |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| D1 | 50.00% | 40.00% | 45.00% | 10.00% | 6.84% to 13.16% | medium |
| D7 | 40.00% | 25.00% | 30.00% | 15.00% | 12.04% to 17.96% | high |
| D30 | 20.00% | 12.00% | 15.00% | 8.00% | 5.66% to 10.34% | medium |

- Field cohort size: 1,790
- Baseline cohort size: 2,000
- Other channel (paid_social) size: 1,000
- Expected active days, field: 7.500000
- Expected active days, baseline: 4.660000
- Incremental LTV from the retention gap: $4.26 per user (modeled_from_retention_rate_difference), $7,625.40 on the field cohort
- Observed LTV per field user: $45.00
- Observed LTV per baseline user: $30.00
- Observed LTV difference: $15.00 per user

The retention-gap LTV is the modeled active-day difference. The observed LTV difference also includes spend that is not explained by the retention curve. Organic-inclusive ROI uses observed gross LTV per acquired user when that revenue is present, because that is the comparable 'value of users this channel acquired' figure.

## Advertising value

Advertising value equivalency is an estimate: impressions divided by 1,000, times a configurable CPM benchmark. Rows without impressions use impressions_per_mention times mention count, and those rows are flagged. This is not cash received, not incremental profit, and not a substitute for customer revenue. It is excluded from ROI unless include_ave_in_roi is true.

Total estimated advertising value: $31,905.00 on 1,800,000 impressions and 74 mentions.

| Mention | Outlet | Type | Impressions | Estimated inputs | CPM | Value |
| --- | --- | --- | ---: | --- | ---: | ---: |
| med_harborlight_social | Harborlight Photo Desk | social | 180,000 | no | $7.50 | $1,350.00 |
| med_lakeshore_influencer | Lakeshore Local Guide | influencer | 90,000 | no | $12.00 | $1,080.00 |
| med_milltown_earned | Milltown Calendar Roundup | earned_media | 80,000 | yes | $15.00 | $1,200.00 |
| med_northline_press | Northline Gazette | press | 1,200,000 | no | $22.00 | $26,400.00 |
| med_redcedar_social | Redcedar Campus Wire | social | 250,000 | no | $7.50 | $1,875.00 |

## Return on channel cost

ROAS and payback bands rerun each view at the low and high ends of the organic interval. Negative organic counts are clamped at zero for those scenarios. The band is a sensitivity range, not a formal combined confidence interval for ROAS.

Payback uses contribution after the configured margin. Day-0 contribution is first-purchase revenue only. In the organic-inclusive view, value after day 0 is realized in a straight line across ltv_horizon_days. Payback is 0 when day-0 contribution already covers cost, and it is null when contribution through the horizon never covers cost. Advertising value is never included in payback.

Average order value: $56.1940 (tracked_first_purchases). LTV used for the organic-inclusive view: $45.00 (observed_field_cohort_gross_ltv). Day-0 first-purchase revenue: $18,600.22.

| View | Revenue | ROAS | ROAS at organic low | ROAS at organic high | ROI | Payback |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| paid_only | $11,295.00 | 0.246078 | 0.246078 | 0.246078 | -0.753922 | does not pay back |
| blended | $18,600.22 | 0.405234 | 0.344481 | 0.465986 | -0.594766 | does not pay back |
| organic_inclusive | $80,550.00 | 1.754902 | 1.635672 | 1.874132 | 0.754902 | 13.22 days |

- Paid only: tracked first-purchase revenue / cost. Organic lift and later LTV are excluded. Use this when comparing with a channel that only counts tracked conversions.
- Blended: (tracked first-purchase revenue + organic first purchases x observed AOV) / cost. Bands move the organic first-purchase count across its interval.
- Organic inclusive: (tracked installs + organic installs) x observed field LTV per user / cost. Day-0 payback cash is still first-purchase revenue. Bands move organic installs and organic first purchases across their intervals. This gross LTV is the figure to compare with another channel that claims the full value of the users it acquired.

## Events

| Event | Type | Region | Cost | Tracked installs | Organic installs | Blended CPI | Tracked FTP | Organic FTP |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Redcedar College quad activation | campus | redcedar | $3,700.00 | 95 | 65 | $23.13 | 16 | 12 |
| Harborlight Hall meetup | meetup | harborlight | $1,800.00 | 70 | 30 | $18.00 | 15 | 9 |
| Harborlight waterfront street team | street_team | harborlight | $3,800.00 | 170 | 70 | $15.83 | 28 | 20 |
| Northline Expo booth | booth | northline | $18,000.00 | 450 | 250 | $25.71 | 88 | 52 |
| Lakeshore ambassador weekend | ambassador | lakeshore | $1,600.00 | 70 | 20 | $17.78 | 15 | 6 |
| Milltown community festival sponsorship | sponsorship | milltown | $17,000.00 | 270 | 230 | $34.00 | 39 | 31 |

## Warnings

- `impressions_estimated`: Impressions were missing and filled from impressions_per_mention for med_milltown_earned.
- `shared_region_variance_assumed_independent`: Events evt_harborlight_meetup and evt_harborlight_street share region harborlight. Rolled-up intervals assume independent counts, so the combined interval can be too narrow.

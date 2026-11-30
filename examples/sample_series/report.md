# Field marketing channel report

Currency: USD. Dataset: synthetic_example. Fingerprint: `b2e93607e5549516`. Schema: 1. Package: 0.1.0.

Fictional small-budget field series. Every event costs under $1,000. Names, regions, and figures are synthetic. Currency is USD.

## Reading

- This synthetic example field-marketing report covers 6 events and $3,355.00 of cost. All money is USD. Every event is within the $1,000.00 per-event budget cap.
- Tracked installs are 93 and estimated organic installs are 57 with unfloored interval 22.9388 to 91.0612 (medium, positive). Tracked first purchases are 19 and estimated organic first purchases are 13 with unfloored interval -1.9269 to 27.9269 (low, indeterminate). Halo multiplier is 1.0. The organic point is floored at zero; the interval is not.
- Fully loaded inorganic CPI is $36.08 and fully loaded organic CPI is $58.86. Blended CPI is $22.37. Fully loaded inorganic CPFTP is $176.58, organic CPFTP is $258.08, and blended CPFTP is $104.84. The fully loaded figures are alternative readings of the same spend, not additive.
- Retention versus baseline: D1 field 50.00% vs baseline 40.00% (difference 10.00%, low); D7 field 40.00% vs baseline 25.00% (difference 15.00%, medium); D30 field 20.00% vs baseline 12.00% (difference 8.00%, medium). Incremental LTV implied by the retention-rate gap is $4.26 per field user (modeled_from_retention_rate_difference).
- Advertising value equivalency is $509.25. This is an estimate from impressions and CPM benchmarks, and it is excluded from ROI.
- Paid-only ROAS is 0.202683 on tracked first purchases (does not pay back within the horizon). Blended ROAS is 0.341360 (does not pay back within the horizon). Organic-inclusive ROAS is 1.430700 using observed_field_cohort_gross_ltv (payback 18.14 days). Compare paid-only with channels that count only tracked conversions, and organic-inclusive with channels that claim the full value of acquired users.
- Warnings on this run: impressions_estimated, shared_region_variance_assumed_independent.

## Assumptions

- Halo multiplier: 1.0
- Confidence z: 1.96
- Organic method: auto
- Contribution margin: 1.0
- ARPU per active day: $1.50
- LTV horizon: 30 days
- Advertising value in ROI: no
- Per-event budget cap: $1,000.00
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
- Total cost: $3,355.00
- Attendees: 322 ($10.42 per attendee)
- Engaged: 162 ($20.71 per engaged person)
- Leads: 56

## CPI and CPFTP

Organic and inorganic unit costs are fully loaded alternative readings of the same channel spend: each divides total cost by that bucket's outcomes. They are not additive. Blended divides total cost by organic plus inorganic outcomes and is the figure to compare with another channel's blended CPI.

| Metric | Organic, fully loaded | Inorganic, fully loaded | Blended |
| --- | ---: | ---: | ---: |
| CPI | $58.86 | $36.08 | $22.37 |
| CPFTP | $258.08 | $176.58 | $104.84 |

## Organic and inorganic split

Variance model: `independent_poisson_counts_known_exposure`. Install method: `mixed`. First-purchase method: `mixed`.

| Outcome | Tracked | Organic point | Unfloored interval | Confidence |
| --- | ---: | ---: | --- | --- |
| Installs | 93 | 57 | 22.9388 to 91.0612 | medium |
| First purchases | 19 | 13 | -1.9269 to 27.9269 | low |

Tracked counts are observed. Organic points are floored at zero. Intervals are not.

| Event | Metric | Method | Baseline | Tracked | Organic point | Interval |
| --- | --- | --- | --- | ---: | ---: | --- |
| evt_redcedar_campus | installs | event_vs_control | prairie (control) | 10 | 6 | -5.7600 to 17.7600 |
| evt_redcedar_campus | first_purchases | event_vs_control | prairie (control) | 2 | 2 | -3.5437 to 7.5437 |
| evt_harborlight_meetup | installs | event_vs_control | inland (control) | 8 | 2 | -7.9941 to 11.9941 |
| evt_harborlight_meetup | first_purchases | event_vs_control | inland (control) | 2 | 2 | -2.8010 to 6.8010 |
| evt_harborlight_street | installs | event_vs_control | inland (control) | 20 | 10 | -5.4331 to 25.4331 |
| evt_harborlight_street | first_purchases | event_vs_control | inland (control) | 3 | 3 | -3.1981 to 9.1981 |
| evt_northline_booth | installs | event_vs_control | southline (control) | 28 | 18 | -0.5942 to 36.5942 |
| evt_northline_booth | first_purchases | event_vs_control | southline (control) | 6 | 2 | -5.8400 to 9.8400 |
| evt_lakeshore_ambassadors | installs | event_vs_control | ridge (control) | 9 | 3 | -6.6020 to 12.6020 |
| evt_lakeshore_ambassadors | first_purchases | event_vs_control | ridge (control) | 2 | 2 | -2.8010 to 6.8010 |
| evt_milltown_festival | installs | pre_post | milltown (pre) | 18 | 18 | 2.3200 to 33.6800 |
| evt_milltown_festival | first_purchases | pre_post | milltown (pre) | 4 | 2 | -4.7896 to 8.7896 |

## Retention

Expected active days treat retention as a step function. The days after the previous horizon through the current horizon are valued at the retention rate measured at the current horizon. With horizons of 1, 7, and 30 that is 1 day at D1, 6 days at D7, and 23 days at D30. Modeled incremental LTV is the difference in expected active days times ARPU per active day. This is the LTV implied by the retention-rate difference, not a fitted survival curve.

| Horizon | Field | Baseline | Other channel | Difference | Interval | Confidence |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| D1 | 50.00% | 40.00% | 45.00% | 10.00% | -0.49% to 20.49% | low |
| D7 | 40.00% | 25.00% | 30.00% | 15.00% | 5.13% to 24.87% | medium |
| D30 | 20.00% | 12.00% | 15.00% | 8.00% | 0.17% to 15.83% | medium |

- Field cohort size: 150
- Baseline cohort size: 200
- Other channel (paid_social) size: 100
- Expected active days, field: 7.500000
- Expected active days, baseline: 4.660000
- Incremental LTV from the retention gap: $4.26 per user (modeled_from_retention_rate_difference), $639.00 on the field cohort
- Observed LTV per field user: $32.00
- Observed LTV per baseline user: $22.00
- Observed LTV difference: $10.00 per user

The retention-gap LTV is the modeled active-day difference. The observed LTV difference also includes spend that is not explained by the retention curve. Organic-inclusive ROI uses observed gross LTV per acquired user when that revenue is present, because that is the comparable 'value of users this channel acquired' figure.

## Advertising value

Advertising value equivalency is an estimate: impressions divided by 1,000, times a configurable CPM benchmark. Rows without impressions use impressions_per_mention times mention count, and those rows are flagged. This is not cash received, not incremental profit, and not a substitute for customer revenue. It is excluded from ROI unless include_ave_in_roi is true.

Total estimated advertising value: $509.25 on 32,500 impressions and 17 mentions.

| Mention | Outlet | Type | Impressions | Estimated inputs | CPM | Value |
| --- | --- | --- | ---: | --- | ---: | ---: |
| med_harborlight_social | Harborlight Photo Desk | social | 3,500 | no | $7.50 | $26.25 |
| med_lakeshore_influencer | Lakeshore Local Guide | influencer | 4,000 | no | $12.00 | $48.00 |
| med_milltown_earned | Milltown Calendar Roundup | earned_media | 4,000 | yes | $15.00 | $60.00 |
| med_northline_press | Northline Gazette | press | 15,000 | no | $22.00 | $330.00 |
| med_redcedar_social | Redcedar Campus Wire | social | 6,000 | no | $7.50 | $45.00 |

## Return on channel cost

ROAS and payback bands rerun each view at the low and high ends of the organic interval. Negative organic counts are clamped at zero for those scenarios. The band is a sensitivity range, not a formal combined confidence interval for ROAS.

Payback uses contribution after the configured margin. Day-0 contribution is first-purchase revenue only. In the organic-inclusive view, value after day 0 is realized in a straight line across ltv_horizon_days. Payback is 0 when day-0 contribution already covers cost, and it is null when contribution through the horizon never covers cost. Advertising value is never included in payback.

Average order value: $35.7895 (tracked_first_purchases). LTV used for the organic-inclusive view: $32.00 (observed_field_cohort_gross_ltv). Day-0 first-purchase revenue: $1,145.26.

| View | Revenue | ROAS | ROAS at organic low | ROAS at organic high | ROI | Payback |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| paid_only | $680.00 | 0.202683 | 0.202683 | 0.202683 | -0.797317 | does not pay back |
| blended | $1,145.26 | 0.341360 | 0.202683 | 0.500593 | -0.658640 | does not pay back |
| organic_inclusive | $4,800.00 | 1.430700 | 1.105825 | 1.755576 | 0.430700 | 18.14 days |

- Paid only: tracked first-purchase revenue / cost. Organic lift and later LTV are excluded. Use this when comparing with a channel that only counts tracked conversions.
- Blended: (tracked first-purchase revenue + organic first purchases x observed AOV) / cost. Bands move the organic first-purchase count across its interval.
- Organic inclusive: (tracked installs + organic installs) x observed field LTV per user / cost. Day-0 payback cash is still first-purchase revenue. Bands move organic installs and organic first purchases across their intervals. This gross LTV is the figure to compare with another channel that claims the full value of the users it acquired.

## Events

| Event | Type | Region | Cost | Budget | Tracked installs | Organic installs | Blended CPI | Tracked FTP | Organic FTP |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Redcedar College quad activation | campus | redcedar | $570.00 | within cap | 10 | 6 | $35.63 | 2 | 2 |
| Harborlight Hall meetup | meetup | harborlight | $270.00 | within cap | 8 | 2 | $27.00 | 2 | 2 |
| Harborlight waterfront street team | street_team | harborlight | $570.00 | within cap | 20 | 10 | $19.00 | 3 | 3 |
| Northline community fair booth | booth | northline | $890.00 | within cap | 28 | 18 | $19.35 | 6 | 2 |
| Lakeshore ambassador weekend | ambassador | lakeshore | $245.00 | within cap | 9 | 3 | $20.42 | 2 | 2 |
| Milltown community festival sponsorship | sponsorship | milltown | $810.00 | within cap | 18 | 18 | $22.50 | 4 | 2 |

## Warnings

- `impressions_estimated`: Impressions were missing and filled from impressions_per_mention for med_milltown_earned.
- `shared_region_variance_assumed_independent`: Events evt_harborlight_meetup and evt_harborlight_street share region harborlight. Rolled-up intervals assume independent counts, so the combined interval can be too narrow.

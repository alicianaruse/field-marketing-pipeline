# Post-event report rules

The post-event report is the stakeholder write-up. The channel report remains the metric dump. Both use USD. Organic installs and organic first purchases stay estimates, with the same intervals as `compute_channel_metrics`.

## What the sections follow

The section order follows Hope Salvatori, "How to Create a Post-Event Report That Proves ROI," Cvent, 15 Aug 2024, <https://www.cvent.com/en/blog/events/post-event-report>:

| Cvent section | In this tool |
| --- | --- |
| Event summary | Executive summary, goals versus results, verdict |
| Marketing efforts | Media mentions, impressions, estimated advertising value, tracked codes |
| Logistics | `logistics.csv`: venue fit and on-site issues |
| Attendance and registration | Show rate, attrition, walk-ups, demographics |
| Attendee feedback | Survey NPS, satisfaction, would-return, coded themes |
| Sponsor and exhibitor data | `exhibitors.csv` |
| Budget breakdown | Line items, planned versus actual, per-event cap |
| ROI summary | Paid-only, blended, and organic-inclusive views, plus repeat / adjust / stop |

NPS and the response count follow fielddrive, "Post-Event Report Metrics for Attendance, Engagement & ROI," <https://www.fielddrive.com/blog/post-event-report-metrics>. NPS is `(promoters - detractors) / responses × 100`. Promoters are scores 9–10, passives 7–8, detractors 0–6. This package takes those buckets as inputs and does not rescore raw surveys. Response rate is responses divided by invitations.

Budget versus actual, by cost line, follows Events.com, "How to Write a Post-Event Report," <https://events.com/blog/post-event-report/>. Variance is actual cost minus the planned budget. ROI is `(value - cost) / cost`. First-order value is tracked first-purchase revenue. Organic-inclusive value adds the estimated organic outcome and field LTV, and the report says so.

## Attendance

Show rate is attendees divided by pre-registrations. Attrition is one minus that rate. Cvent describes attrition as registrants who do not show.

- No pre-registration: show rate and attrition are omitted. Attendance is walk-up.
- Attendance above pre-registration: attrition is 0. The surplus is walk-up.
- The series show rate uses only events that took registration. Walk-up headcount is reported beside it.

## Goals

Each objective has a metric and a direction.

- `at_least`: met when actual is greater than or equal to the target.
- `at_most`: met when actual is less than or equal to the target.
- A missing actual, such as NPS with no survey, is `unknown` and is left out of the met-rate.

Rate targets are fractions. `0.75` means 75%. NPS targets are on the −100 to 100 scale.

## Verdict

Each event, and the series, gets a score from 0 to 1:

| Piece | Full mark | Half mark | Zero |
| --- | --- | --- | --- |
| Share of scored goals met | the share itself |  |  |
| Show rate | 75% or higher | 60% to 75% | under 60% |
| NPS | 30 or higher | 0 to 30 | below 0 |
| Budget cap | inside the cap |  | over the cap |
| Organic-inclusive ROAS | 1 or higher | 0.5 to 1 | under 0.5 |

A piece is skipped when the input is missing, except the cap check, which scores as inside the cap when no cap is set. The score is the sum of the marks divided by the number of pieces used.

- **repeat** at 0.75 or above
- **adjust** from 0.45 up to 0.75
- **stop** below 0.45

## Recommendations

Each recommendation is a fixed sentence for a rule that fired. The codes include `high_attrition`, `thin_engagement`, `nps_negative`, `thin_survey` (response rate under 20%), `over_event_cap`, `over_plan` (more than 10% over the planned budget), `organic_purchases_uncertain`, `logistics_issues`, `low_foot_traffic`, and `objective_missed`. A `verdict_repeat`, `verdict_adjust`, or `verdict_stop` line is always present.

The same inputs always produce the same report.

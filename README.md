# field-marketing-pipeline

An agent-ready pipeline that measures **field marketing** as a channel: IRL events, booths, meetups, street teams, sponsorships, campus activations, and ambassador programs. It reports cost per install, cost per first purchase, the split between tracked and organic outcomes, retention versus a baseline, estimated advertising value, and the return on the channel's own cost.

Every figure is in **USD**. Organic outcomes and advertising value are estimates. The report repeats the assumptions that produced them.

The package is built by Alicia Peas / Alicia Naruse, who works in community and events and is building an AI portfolio. The numbers shipped in this repository are a fictional series, created so the math can be inspected. They are not a real program's results.

## What an agent gets back

Each metric has an organic reading and an inorganic (paid / tracked) reading.

| Question | Where it lands |
| --- | --- |
| What did a tracked install cost, and what did an estimated organic install cost? | `cpi.inorganic`, `cpi.organic`, and `cpi.blended` |
| What did a first purchase cost, on those same three readings? | `cpftp` |
| How many outcomes came from QR codes, promo codes, and tracked links, and how many are estimated lift? | `organic_split`, with an interval and a confidence label |
| Do field-acquired users stay longer than a baseline, and what LTV does that gap imply? | `retention` |
| What is the earned media worth at a CPM benchmark? | `advertising_value` — an estimate, not cash |
| What is the ROI, ROAS, and payback of the channel? | `roi.paid_only`, `roi.blended`, and `roi.organic_inclusive` |

Inorganic outcomes are observed. They are the installs and first purchases tied to a QR code, a promo code, or a tracked link. Organic outcomes are what is left of a baseline comparison after those tracked outcomes are removed.

## Quickstart

Requires Python 3.11+.

```bash
pip install -e ".[dev]"
field-marketing run --input examples/sample_series --format markdown
```

JSON is the default and is what an agent should parse:

```bash
field-marketing run --input examples/sample_series --format json
field-marketing run --input examples/sample_series --format both --out /tmp/field-report
```

The same run from Python:

```python
from field_marketing import load_bundle, run_pipeline

report = run_pipeline(load_bundle("examples/sample_series"))
print(report.cpi.blended.unit_cost_usd)  # 22.37
print(report.roi.organic_inclusive.roas)  # 1.4307
print(report.advertising_value.total_value_usd)  # 509.25
print(report.assumptions.event_budget_cap_usd)  # 1000
```

Overrides apply for one run and are echoed back on the report:

```bash
field-marketing run --input examples/sample_series --halo 1.1 --format json
```

On the sample series, halo 1.0 produces 57 estimated organic installs. Halo 1.1 produces 72, because the multiplier scales gross incremental lift before tracked installs are subtracted.

## Pipeline

```mermaid
flowchart LR
  files["CSV or JSON bundle"] --> ingest["Ingest"]
  ingest --> validate["Pydantic validation"]
  validate --> compute["CPI, organic lift, retention, advertising value, ROI"]
  compute --> report["JSON and Markdown"]
  compute --> tools["OpenAI tool specs and MCP"]
```

Validation failures exit `2` and write a JSON error to stderr. The same inputs always produce the same report, including `input_fingerprint`.

## Sample series

`examples/sample_series` is a fictional spring program. Six activations, all synthetic:

| Event | Type | Cost |
| --- | --- | ---: |
| Redcedar College quad activation | campus | $570 |
| Harborlight Hall meetup | meetup | $270 |
| Harborlight waterfront street team | street team | $570 |
| Northline community fair booth | booth | $890 |
| Lakeshore ambassador weekend | ambassador | $245 |
| Milltown community festival sponsorship | sponsorship | $810 |

Total cost is **$3,355.00**. Every event is under the **$1,000** per-event cap. Regions, outlets, and colleges in the files are made up. Attendance, installs, and press are sized for these small activations: a campus table, a borrowed-room meetup, a two-person street team, a 10-foot fair booth, a swag drop, and a modest community-fair sponsorship. `config.json` sets `"synthetic": true` and `"event_budget_cap_usd": 1000`.

Five events are compared with a control region over the same window. Milltown has no control region, so its organic estimate uses the pre-period in Milltown. That is why the rolled-up method is `mixed`.

## Formulas

Let \(C\) be total channel cost. Let \(I\) be installs and \(F\) be first purchases. The tracked subscript is observed. The organic subscript is the estimate below.

Fully loaded unit costs assign all of \(C\) to one bucket. They answer "what if we only credited this bucket?" They are not two bills you can add.

$$
\mathrm{CPI}_{\text{inorganic}} = \frac{C}{I_{\text{tracked}}}
\qquad
\mathrm{CPI}_{\text{organic}} = \frac{C}{I_{\text{organic}}}
\qquad
\mathrm{CPI}_{\text{blended}} = \frac{C}{I_{\text{tracked}} + I_{\text{organic}}}
$$

CPFTP uses \(F\) in place of \(I\). On the sample:

| | Organic, fully loaded | Inorganic, fully loaded | Blended |
| --- | ---: | ---: | ---: |
| CPI | $58.86 | $36.08 | $22.37 |
| CPFTP | $258.08 | $176.58 | $104.84 |

Use the blended column when you compare field marketing with another channel's blended cost. Use the inorganic column when the other channel only counts tracked conversions.

### Organic lift

For each event and each outcome (installs, then first purchases):

$$
r = \frac{\text{count}}{\text{exposure}}
$$

$$
\Delta = (r_{\text{event}} - r_{\text{baseline}}) \times E_{\text{event}} \times h
$$

$$
\text{Organic} = \max(0,\ \Delta - \text{Tracked})
$$

\(h\) is `halo_multiplier`. Exposure is an analyst-supplied denominator, such as thousand person-days. It is not inferred from the dates. When the event and the baseline use the same exposure, \(\Delta / h\) is the difference in counts. Redcedar installs are \(26 - 10 - 10 = 6\) organic.

The baseline is chosen like this:

1. `auto` uses a control-region row in the same window when one exists.
2. Otherwise `auto` uses the pre-period row for that event.
3. `event_vs_control` and `pre_post` force one of those and leave the row unknown if it is missing.

Unknown is not zero. A missing baseline does not become a zero in the organic total, and its tracked outcomes are not subtracted from other events.

Counts are treated as independent Poisson draws. Exposure is treated as known. The standard error of gross incremental lift is

$$
\mathrm{SE}(\Delta) = E_{\text{event}} \cdot h \cdot \sqrt{\frac{c_{\text{event}}}{E_{\text{event}}^{2}} + \frac{c_{\text{baseline}}}{E_{\text{baseline}}^{2}}}
$$

The reported interval is the unfloored estimate \(\pm z \cdot \mathrm{SE}\), with \(z = 1.96\) unless you change it. Subtracting tracked outcomes shifts the interval and does not change the standard error, because tracking is treated as a census. The point estimate of organic is floored at zero. The interval is not, so it can sit below zero when the data is compatible with no organic lift.

Rolled-up standard errors add in quadrature. That assumes independence. Two events in one region violate it. The sample warns about Harborlight for that reason, and the combined interval is then too narrow.

Confidence uses the unfloored interval:

- **high** — the interval excludes zero, and its width is at most half the absolute unfloored point
- **medium** — the interval excludes zero, and it is wider than that
- **low** — the interval includes zero

`direction` is `positive`, `negative`, `indeterminate`, or `flat`. A medium negative result is a confident shortfall, not a weak win.

On the sample, organic installs are **57**, interval **22.94 to 91.06**, confidence **medium**. Organic first purchases are **13**, interval **−1.93 to 27.93**, confidence **low**. That purchase interval includes zero, so the data does not separate organic first purchases from none. Quote the interval with the point.

### Where this estimate breaks

- It is a baseline comparison, not a randomized experiment. Another campaign, a holiday, or bad weather in either region is mixed into \(\Delta\).
- The halo multiplier is a judgment. \(h > 1\) means you believe the measured window missed spillover. It scales gross lift before tracking is removed, so it can create organic that tracking did not see.
- If tracking is incomplete, missed tracked outcomes are called organic.
- If tracking captures people who would have converted anyway, tracked counts can exceed \(\Delta\). Organic is then floored at zero and the report warns `tracked_exceeds_incremental`.
- The Poisson interval ignores uncertainty in the exposure denominator.

### Retention and the LTV it implies

Cohorts are pooled within `field`, `baseline`, and `other_channel` by summing users and retained users. At horizon \(d\),

$$
p = \frac{\text{retained}}{n}
\qquad
\mathrm{SE}(p_f - p_b) = \sqrt{\frac{p_f(1-p_f)}{n_f} + \frac{p_b(1-p_b)}{n_b}}
$$

Expected active days are a step function. Days after the previous horizon through the current horizon are valued at the rate measured at the current horizon. For 1, 7, and 30 that is 1 day at D1, 6 days at D7, and 23 days at D30:

$$
\text{Active days} = \sum_i (h_i - h_{i-1})\, p_{h_i}
$$

$$
\text{Incremental LTV} = (\text{Active days}_f - \text{Active days}_b) \times \text{ARPU}
$$

That incremental LTV is what the retention gap implies. It is not a fitted survival curve. On the sample, with ARPU **$1.50** per active day, field users have 7.5 expected active days and the baseline has 4.66, so the gap is **$4.26 per field user** ($639.00 on the 150-person field cohort).

| Horizon | Field | Baseline | Other channel (paid social) | Difference | Confidence |
| --- | ---: | ---: | ---: | ---: | --- |
| D1 | 50% | 40% | 45% | +10 pp | low |
| D7 | 40% | 25% | 30% | +15 pp | medium |
| D30 | 20% | 12% | 15% | +8 pp | medium |

D1 is low confidence because the field cohort is 150 people and the interval includes values near zero. The point difference is still 10 percentage points.

If the cohort file includes `cumulative_revenue_usd`, the report also shows observed LTV per user. On the sample that is **$32** for field users and **$22** for the baseline, a **$10** observed gap. The observed gap includes spend the retention curve does not explain. It is not added on top of the $4.26 model.

### Advertising value

$$
\mathrm{AVE} = \sum \frac{\text{impressions}}{1000} \times \mathrm{CPM}_{\text{type}}
$$

This is an **estimate** of what the impressions would have cost to buy. It is not cash received, not incremental profit, and not a substitute for customer revenue. Rows that omit impressions use `impressions_per_mention × mention_count` and are flagged. The sample CPMs (social $7.50, press $22, earned media $15, influencer $12) are placeholders in the config, not a measured rate card. Partial CPM maps inherit the defaults for the types you leave out.

The sample's estimated advertising value is **$509.25**, from campus posts, a short street-team gallery, one neighborhood press item, one local guide, and a calendar mention whose impressions were filled from the config. That estimate is excluded from ROI unless `include_ave_in_roi` is true. Payback never uses it.

### Return on the channel

Let \(m\) be `contribution_margin` (1.0 uses gross revenue). Contribution is revenue times \(m\).

$$
\mathrm{ROAS} = \frac{\text{Revenue}}{C}
\qquad
\mathrm{ROI} = \frac{\text{Contribution} - C}{C}
$$

Average order value is tracked first-purchase revenue divided by tracked first purchases. The sample AOV is **$35.7895**. Organic first purchases are valued at that AOV. If there are no tracked purchases, `default_aov_usd` is used instead and the report says so.

| View | Revenue | What it counts | Sample ROAS | Sample payback |
| --- | ---: | --- | ---: | --- |
| `paid_only` | $680.00 | Tracked first purchases only | 0.202683 | does not pay back |
| `blended` | $1,145.26 | Tracked first purchases plus organic first purchases × AOV | 0.341360 | does not pay back |
| `organic_inclusive` | $4,800.00 | (tracked + organic installs) × observed field LTV of $32 | 1.430700 | 18.14 days |

`paid_only` is the comparison for a channel that only counts tracked conversions. `organic_inclusive` is the comparison for a channel that claims the full value of the users it acquired. When observed cohort revenue is missing, the inclusive view falls back to blended first-purchase revenue plus the modeled retention premium, and `ltv_source` says `first_order_plus_modeled_retention_premium`.

Payback uses customer contribution only. Day 0 is first-purchase revenue. In the inclusive view, the rest of LTV is spread evenly across `ltv_horizon_days` (30 by default):

$$
\text{Payback days} = H \times \frac{C - D_0}{V - D_0}
$$

when day-0 contribution is below cost and total contribution covers cost by the horizon. Otherwise payback is 0 (already covered on day 0) or null (it does not pay back inside the horizon).

ROAS bands rerun each view at the low and high ends of the organic interval, clamping negative counts at zero. On the sample, organic-inclusive ROAS runs from **1.105825** to **1.755576**. That is a sensitivity band, not a combined confidence interval for ROAS. "Low" means the low organic scenario, which can be a longer payback.

`event_budget_cap_usd` defaults to **1000**. Any event whose cost components sum to more than the cap is flagged with warning `event_over_budget`, and that event's `over_budget` field is true. Set the cap to `null` to skip the check. The sample series is entirely within the cap, so the warning does not fire there.

## Calling it from an agent

The tools are `compute_channel_metrics`, `estimate_organic_lift`, `retention_effect`, `advertising_value`, `channel_roi`, and `post_event_report`. [docs/AGENT.md](docs/AGENT.md) is the system-prompt snippet: which tool to call, how to read an interval, and which numbers must not be added together.

OpenAI-style function specs are generated from the MCP server, so the two stay aligned:

```bash
field-marketing tools
```

MCP stdio:

```bash
field-marketing mcp
```

```json
{
  "mcpServers": {
    "field-marketing": {
      "command": "field-marketing",
      "args": ["mcp"]
    }
  }
}
```

Pass either a `bundle` object or an `input_path`. Do not pass both. A trimmed call:

```json
{
  "name": "compute_channel_metrics",
  "arguments": {
    "input_path": "examples/sample_series"
  }
}
```

Before quoting a result, read `assumptions`, `warnings`, and the interval. If `assumptions.synthetic` is true, say the dataset is fictional. If organic confidence is low, lead with `roi.paid_only` and show the interval. Do not add fully loaded organic CPI to fully loaded inorganic CPI. Do not call advertising value revenue.

## Example output

The full Markdown report is [examples/sample_series/report.md](examples/sample_series/report.md). The full JSON report is [examples/sample_series/report.json](examples/sample_series/report.json). Headline from that run:

> This synthetic example field-marketing report covers 6 events and $3,355.00 of cost. All money is USD. Every event is within the $1,000.00 per-event budget cap.
>
> Tracked installs are 93 and estimated organic installs are 57 with unfloored interval 22.9388 to 91.0612 (medium, positive). Tracked first purchases are 19 and estimated organic first purchases are 13 with unfloored interval -1.9269 to 27.9269 (low, indeterminate). Halo multiplier is 1.0.
>
> Blended CPI is $22.37. Blended CPFTP is $104.84.
>
> Advertising value equivalency is $509.25. This is an estimate, and it is excluded from ROI.
>
> Paid-only ROAS is 0.202683. Blended ROAS is 0.341360. Organic-inclusive ROAS is 1.430700, with payback at 18.14 days.

The JSON echoes the method, the halo, the CPM table, the variance model, and the limitations next to the numbers. `input_fingerprint` for this series is `afc424ca5d343023`.

## Post-event report

`field-marketing post-event` writes the stakeholder report for the series, and for each event. It follows the outline in Hope Salvatori's Cvent article, [How to Create a Post-Event Report That Proves ROI](https://www.cvent.com/en/blog/events/post-event-report) (15 Aug 2024): an executive summary with goals and a repeat decision, marketing and media, logistics, attendance and registration (including attrition), exhibitor notes, a budget breakdown, and ROI. Survey NPS and the response count follow the reporting practice in [fielddrive's metrics guide](https://www.fielddrive.com/blog/post-event-report-metrics). Budget versus plan, by cost line, follows the [Events.com template](https://events.com/blog/post-event-report/). The rule list is in [docs/POST_EVENT.md](docs/POST_EVENT.md).

```bash
field-marketing post-event --input examples/sample_series --format markdown
field-marketing post-event --input examples/sample_series --format html --out /tmp/post_event.html
field-marketing post-event --input examples/sample_series --format all --out /tmp/post-event
```

Optional inputs, one file each, sit next to the channel files: `objectives.csv`, `surveys.csv`, `survey_themes.csv`, `logistics.csv`, `demographics.csv`, `exhibitors.csv`, and `plans.csv`. Leave a file out and that section stays empty. NPS is computed from promoter, passive, and detractor counts. Those three counts must add up to the number of responses.

On the fictional series the post-event verdict is **repeat** (rule score 0.84). Pre-registered show rate is **86%** (attrition 14%). Walk-up attendance is 172. Pooled NPS is **25.00** from 68 responses. **10 of 14** goals were met. No event exceeds the $1,000 cap. Planned spend was $3,250 and actual spend was $3,355. Tracked first-purchase cash is in the red. Organic-inclusive ROAS is 1.4307, with payback at 18.14 days. Milltown is the event to change: its NPS is **−40** from 5 responses, and its verdict is **adjust**.

The full write-up is [examples/sample_series/post_event.md](examples/sample_series/post_event.md). Recommendations are templates tied to the rules. They do not call a model.

Two warnings fire on the sample, on purpose:

- `impressions_estimated` — the Milltown mention had no impression count.
- `shared_region_variance_assumed_independent` — the meetup and the street team are both in Harborlight, on different weeks.

## Input files

A directory contains one file per entity. JSON and CSV are both accepted. Supplying both for the same entity is an error.

| File | Required columns |
| --- | --- |
| `events.json` or `events.csv` | id, name, type, region, dates, cost components |
| `attendance.csv` | attendees, and optionally registered, engaged, leads |
| `tracked_conversions.csv` | source (`qr`, `promo_code`, `tracked_link`), code, installs, first purchases, revenue |
| `baselines.csv` | metric, role (`event`, `control`, `pre`), region, count, exposure, exposure unit, window |
| `retention.csv` | source (`field`, `baseline`, `other_channel`), cohort size, `retained_d1` / `retained_d7` / `retained_d30`, optional cumulative revenue |
| `media_mentions.csv` | source type, outlet, mention count, optional impressions |
| `config.json` | halo, z, horizons, CPM benchmarks, margin, ARPU, whether AVE enters ROI |

A single JSON bundle uses the same keys: `events`, `attendance`, `tracked`, `baselines`, `retention`, `media`, `config`.

Event types: `irl_event`, `booth`, `meetup`, `street_team`, `sponsorship`, `campus`, `ambassador`.

Cost is the sum of booth, staffing, travel, swag, sponsorship, production, and other. There is no separate total to keep in sync. Currency other than USD is rejected. `first_purchases` cannot exceed `installs` on a tracked row. Retained users cannot exceed the cohort. An event-region or pre-period baseline must use the event's region, and paired rows must share an exposure unit.

## Development

```bash
pip install -e ".[dev]"
ruff check .
ruff format --check .
pytest
```

GitHub Actions runs that same lint and `pytest` on Python 3.11 and 3.12.

The tests check the sample headlines against the formulas above, including the hand identity "organic = event count − baseline count − tracked" where exposure matches. They also check that a missing baseline stays unknown, that halo scales gross lift before tracking is removed, and that advertising value stays out of payback even when it is added to ROAS.

## Sources

- Hope Salvatori, "How to Create a Post-Event Report That Proves ROI." Cvent, 15 Aug 2024. <https://www.cvent.com/en/blog/events/post-event-report>
- fielddrive, "Post-Event Report Metrics for Attendance, Engagement & ROI." <https://www.fielddrive.com/blog/post-event-report-metrics>
- Events.com, "How to Write a Post-Event Report: Template + Metrics to Include." <https://events.com/blog/post-event-report/>

## License

[MIT](LICENSE). Copyright 2026 Alicia Peas / Alicia Naruse.

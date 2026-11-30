# Calling the field marketing pipeline

Use this as the system-prompt snippet when an agent measures field marketing. Money is USD. The sample dataset in `examples/sample_series` is synthetic.

## Tools

Prefer one call to `compute_channel_metrics`. Use the narrower tools when you already have part of the answer and only need to recompute one piece.

| Tool | When to call it |
| --- | --- |
| `compute_channel_metrics` | Full report. Pass `bundle` or `input_path`, not both. |
| `estimate_organic_lift` | Only the organic versus tracked split. |
| `retention_effect` | Only D1/D7/D30 (or the horizons you pass) and the retention-implied LTV. |
| `advertising_value` | Only the impressions × CPM estimate. |
| `channel_roi` | Recompute ROI, ROAS, and payback from counts you already have. |
| `post_event_report` | Stakeholder post-event report for the series, or one event if you pass `event_id`. |

`input_path` may be a directory of CSV/JSON files or one JSON bundle. A directory needs `events`, `attendance`, `tracked` (or `tracked_conversions`), `baselines`, `retention`, and `media` (or `media_mentions`). `config.json` is optional.

Serve the same tools over MCP stdio:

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

OpenAI-style function specs, generated from those MCP tools:

```bash
field-marketing tools
```

## How to read the report

Read these fields before you quote a number:

- `assumptions.currency` is USD. Do not convert.
- `assumptions.synthetic` is true on the shipped example. Say that the figures are fictional.
- `assumptions.halo_multiplier` scales gross incremental lift before tracked outcomes are subtracted. Say the value you used.
- `assumptions.include_ave_in_roi` is false unless someone turned it on. Advertising value is then not part of ROAS.
- `warnings` change how hard you should lean on a figure. Repeat any warning that touches the number you cite.
- `input_fingerprint` identifies the inputs. The same inputs always produce the same report.

Organic counts are estimates. Inorganic counts are observed QR codes, promo codes, and tracked links.

For an organic `CountEstimate`:

- `point` is floored at zero.
- `unfloored`, `low`, and `high` are not floored. The interval may be negative.
- `confidence` is `high` when the interval excludes zero and its width is at most half the absolute unfloored point, `medium` when it excludes zero but is wider, and `low` when it includes zero.
- `direction` describes the unfloored estimate: `positive`, `negative`, `indeterminate`, or `flat`.

Quote the point with the interval and the confidence. If confidence is `low`, or direction is `indeterminate`, say the data does not separate organic lift from zero. Do not drop the interval.

`cpi.organic` and `cpi.inorganic` are fully loaded. Each divides the whole channel cost by that bucket. They are alternative readings, not two costs you can add. `cpi.blended` is the channel CPI. The same is true of CPFTP.

Retention:

- `retention.incremental_ltv_per_user_usd` is the LTV implied by the retention-rate gap (active-day difference times ARPU). It is a model.
- `retention.observed_ltv_difference_per_user_usd` is observed spend per field user minus observed spend per baseline user. It includes more than the retention curve.
- Do not add those two together.

ROI views:

- `roi.paid_only` is tracked first-purchase revenue only. Compare it with a channel that counts only tracked conversions.
- `roi.blended` adds estimated organic first purchases at the tracked average order value.
- `roi.organic_inclusive` values each blended acquisition at the field cohort's observed gross LTV when that revenue exists. Compare it with a channel that claims the full value of the users it acquired. If cohort revenue is missing, this view is first-purchase revenue plus the modeled retention premium, and `roi.ltv_source` says so.
- `roas_at_organic_low` and `roas_at_organic_high` rerun the view at the ends of the organic interval. They are a sensitivity band, not a formal confidence interval for ROAS. "Low" means the low organic count, which can be a worse ROAS and a longer payback.
- Payback ignores advertising value even when that estimate is included in ROAS.

Advertising value is an estimate: impressions / 1000 × the configured CPM. Say "estimated advertising value," not revenue, earned cash, or incremental profit.

Unknown organic lift is not zero. If `organic` is null, use the paid-only view and say the baseline was missing.

`assumptions.event_budget_cap_usd` defaults to 1000. When it is a number, compare each event's `cost_usd` with it. `events[].over_budget` is true when the event is over the cap, and the warning code is `event_over_budget`. A null cap means the check is off. Say so if you are quoting a program that was supposed to stay inside a budget.

## Post-event report

Call `post_event_report` when someone wants the write-up, not only the metric dump. Pass `bundle` or `input_path`. Pass `event_id` to keep one event's sections. The series summary is always included.

Read, in this order:

1. `series.verdict` is `repeat`, `adjust`, or `stop`. It is a rule score, not a judgment call. The rules are in `docs/POST_EVENT.md`.
2. `series.survey.nps` together with `series.survey.responses` and `series.survey.response_rate`. Do not quote NPS without the sample size. Under a 20% response rate, call it directional.
3. `series.show_rate` and `series.attrition_rate` cover events that took pre-registration. `series.walk_up_attendees` is everyone else.
4. `series.first_order_position` is tracked cash versus cost. `series.roi_organic_inclusive` is the estimate that includes organic lift and field LTV. Say which one you are using.
5. `events[].objectives` statuses are `met`, `missed`, or `unknown`.
6. `events[].budget.over_cap` is the $1,000 check (or whatever cap was set). `variance_usd` is actual minus planned.
7. `recommendations` are fixed templates. Quote the `action` and the `because`. Do not invent extra advice.

The sample series is synthetic. Say so when `synthetic` is true.

## Minimal bundle

```json
{
  "events": [
    {
      "event_id": "evt_one",
      "name": "Sample meetup",
      "event_type": "meetup",
      "region": "alpha",
      "start_date": "2026-03-01",
      "end_date": "2026-03-01",
      "costs": {"staffing_usd": 1000}
    }
  ],
  "attendance": [{"event_id": "evt_one", "attendees": 40, "engaged": 15, "leads": 4}],
  "tracked": [
    {
      "event_id": "evt_one",
      "source": "qr",
      "code": "SAMPLE",
      "scans_or_clicks": 30,
      "installs": 20,
      "first_purchases": 4,
      "first_purchase_revenue_usd": 200
    }
  ],
  "baselines": [],
  "retention": [],
  "media": [],
  "config": {"synthetic": true, "halo_multiplier": 1.0}
}
```

An empty `baselines` list makes organic lift unknown. Add `role` `event` and `control` (or `pre`) rows, with the same `exposure_unit`, before quoting an organic CPI.

"""Markdown and HTML renderings of a post-event report."""

import json
from html import escape

from field_marketing.post_event import PostEventReport
from field_marketing.results import RoiView


def render_post_event_json(report: PostEventReport) -> str:
    return json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"


def render_post_event_markdown(report: PostEventReport) -> str:
    series = report.series
    lines = [
        "# Post-event report",
        "",
        f"Currency: USD. Dataset: {report.dataset_label}. "
        f"Fingerprint: `{report.input_fingerprint}`.",
        "",
        _synthetic(report),
        "",
        "## Executive summary",
        "",
        (
            f"The series verdict is **{series.verdict}** "
            f"(rule score {series.verdict_score:.2f}). "
            f"{series.event_count} events cost {_money(series.total_cost_usd)}. "
            f"{series.attendees:,} people attended, {series.engaged:,} engaged, "
            f"and {series.leads:,} leads were captured."
        ),
        "",
        (
            f"Pre-registered show rate: {_pct(series.show_rate)} "
            f"(attrition {_pct(series.attrition_rate)}). "
            f"Walk-up attendance: {series.walk_up_attendees:,}."
        ),
        "",
        _survey_line(series.survey),
        "",
        (
            f"Tracked installs {series.tracked_installs:,}. "
            f"Estimated organic installs {_count(series.organic_installs)} "
            f"({series.organic_installs_confidence or 'unknown'}). "
            f"Tracked first purchases {series.tracked_first_purchases:,}. "
            f"Estimated organic first purchases {_count(series.organic_first_purchases)} "
            f"({series.organic_first_purchases_confidence or 'unknown'})."
        ),
        "",
        (
            f"Goals met: {series.objectives_met} of {series.objectives_scored}. "
            f"Events over the per-event cap: {series.events_over_cap}. "
            f"First-order cash position: {series.first_order_position.replace('_', ' ')}. "
            f"Advertising value {_money(series.advertising_value_usd)} is an estimate."
        ),
        "",
        _roi_table(
            [
                ("Paid only", series.roi_paid_only),
                ("Blended", series.roi_blended),
                ("Organic inclusive", series.roi_organic_inclusive),
            ]
        ),
        "",
        "## Goals versus results",
        "",
    ]
    for event in report.events:
        lines.append(f"### {event.name}")
        lines.append("")
        if not event.objectives:
            lines.append("No objectives were recorded.")
        else:
            lines.append("| Goal | Metric | Target | Actual | Status |")
            lines.append("| --- | --- | ---: | ---: | --- |")
            for goal in event.objectives:
                lines.append(
                    f"| {goal.name} | {goal.metric} | {goal.target} | "
                    f"{_plain(goal.actual)} | {goal.status} |"
                )
        lines.append("")
    lines.extend(["## Attendance, engagement, and feedback", ""])
    lines.append(
        "| Event | Registered | Attended | Show rate | Engaged | Leads | NPS | Responses |"
    )
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for event in report.events:
        nps = (
            "n/a" if event.survey is None or event.survey.nps is None else f"{event.survey.nps:.2f}"
        )
        responses = "n/a" if event.survey is None else str(event.survey.responses)
        lines.append(
            f"| {event.name} | {event.registered} | {event.attendees} | {_pct(event.show_rate)} | "
            f"{event.engaged} | {event.leads} | {nps} | {responses} |"
        )
    lines.append("")
    for event in report.events:
        if event.survey is None:
            continue
        lines.append(f"**{event.name}.** {_survey_line(event.survey)}")
        lines.append("")
        if event.demographics:
            coded = ", ".join(f"{item['segment']} {item['count']}" for item in event.demographics)
            lines.append(f"Demographics: {coded}.")
            lines.append("")
    lines.extend(["## Lead and acquisition funnel", ""])
    lines.append("Organic stages are estimates and are not a subset of the lead count.")
    lines.append("")
    if report.events:
        lines.append("| Stage | " + " | ".join(event.name for event in report.events) + " |")
        lines.append("| --- | " + " | ".join("---:" for _ in report.events) + " |")
        stage_names = [stage.name for stage in report.events[0].funnel]
        for name in stage_names:
            cells = []
            for event in report.events:
                stage = next(item for item in event.funnel if item.name == name)
                cells.append(_count(stage.count))
            lines.append(f"| {name.replace('_', ' ')} | " + " | ".join(cells) + " |")
        lines.append("")
    lines.extend(
        [
            "## Marketing and media",
            "",
            "Advertising value is impressions times a CPM benchmark. It is not cash.",
            "",
            "| Event | Mentions | Impressions | Estimated advertising value |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for event in report.events:
        lines.append(
            f"| {event.name} | {event.media_mentions} | {event.media_impressions:,} | "
            f"{_money(event.advertising_value_usd)} |"
        )
    lines.extend(["", "## Budget versus actual", ""])
    cap = "none" if series.budget_cap_usd is None else _money(series.budget_cap_usd)
    lines.append(f"Per-event cap: {cap}.")
    lines.append("")
    lines.append("| Event | Planned | Actual | Variance | Cap | First-order |")
    lines.append("| --- | ---: | ---: | ---: | --- | --- |")
    for event in report.events:
        lines.append(
            f"| {event.name} | {_money(event.budget.planned_usd)} | {_money(event.budget.actual_usd)} | "
            f"{_money(event.budget.variance_usd)} | "
            f"{'over' if event.budget.over_cap else 'within'} | "
            f"{event.budget.first_order_position.replace('_', ' ')} |"
        )
    lines.extend(["", "## Logistics and exhibitors", ""])
    for event in report.events:
        if event.logistics is None and event.exhibitor is None:
            continue
        lines.append(f"### {event.name}")
        lines.append("")
        if event.logistics is not None:
            issues = event.logistics["issues"]
            issue_text = ", ".join(issues) if isinstance(issues, list) and issues else "none logged"
            lines.append(
                f"Venue fit: {event.logistics['venue_fit']}. Issues: {issue_text}. "
                f"{event.logistics['notes']}"
            )
            lines.append("")
        if event.exhibitor is not None:
            lines.append(
                "Exhibitor read: "
                f"foot traffic {event.exhibitor['foot_traffic']}, "
                f"lead quality {event.exhibitor['lead_quality']}, "
                f"setup {event.exhibitor['setup'].replace('_', ' ')}. "
                f"{event.exhibitor['notes']}"
            )
            lines.append("")
    lines.extend(["## What worked and what did not", ""])
    for event in report.events:
        lines.append(f"### {event.name}")
        lines.append("")
        lines.append(f"Verdict: **{event.verdict}** (score {event.verdict_score:.2f}).")
        lines.append("")
        if event.what_worked:
            lines.append("Worked:")
            lines.append("")
            lines.extend(f"- {item}" for item in event.what_worked)
            lines.append("")
        if event.what_did_not:
            lines.append("Did not:")
            lines.append("")
            lines.extend(f"- {item}" for item in event.what_did_not)
            lines.append("")
    lines.extend(["## Recommendations", ""])
    if not report.recommendations:
        lines.append("None.")
    else:
        for item in report.recommendations:
            where = "Series" if item.event_id is None else item.event_id
            lines.append(f"- **{where}.** {item.action} {item.because}")
    lines.extend(["", "## How the verdict is calculated", ""])
    lines.extend(f"- {note}" for note in report.rule_notes)
    lines.extend(["", "## Sources", ""])
    for source in report.sources:
        lines.append(
            f'- {source["author"]}, "{source["title"]}." {source["publisher"]}, '
            f"{source['date']}. {source['url']} Used for: {source['used_for']}"
        )
    lines.append("")
    return "\n".join(lines)


def render_post_event_html(report: PostEventReport) -> str:
    """A single self-contained HTML file. No external assets."""
    body = render_post_event_markdown(report)
    paragraphs = []
    for block in body.split("\n\n"):
        if block.startswith("# "):
            paragraphs.append(f"<h1>{escape(block[2:])}</h1>")
        elif block.startswith("## "):
            paragraphs.append(f"<h2>{escape(block[3:])}</h2>")
        elif block.startswith("### "):
            paragraphs.append(f"<h3>{escape(block[4:])}</h3>")
        elif block.startswith("|"):
            paragraphs.append(_html_table(block))
        elif block.startswith("- "):
            items = "".join(f"<li>{escape(line[2:])}</li>" for line in block.splitlines())
            paragraphs.append(f"<ul>{items}</ul>")
        else:
            paragraphs.append(f"<p>{escape(block)}</p>")
    content = "\n".join(paragraphs)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Post-event report</title>
<style>
body {{ font-family: Georgia, "Iowan Old Style", serif; max-width: 880px; margin: 2rem auto; padding: 0 1rem; color: #1c1917; line-height: 1.45; }}
h1, h2, h3 {{ font-family: "Avenir Next", "Segoe UI", sans-serif; line-height: 1.2; }}
table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; font-size: 0.95rem; }}
th, td {{ border-bottom: 1px solid #d6d3d1; text-align: left; padding: 0.35rem 0.5rem; vertical-align: top; }}
th {{ font-family: "Avenir Next", "Segoe UI", sans-serif; font-size: 0.8rem; letter-spacing: 0.02em; }}
</style>
</head>
<body>
{content}
</body>
</html>
"""


def _html_table(block: str) -> str:
    rows = [line for line in block.splitlines() if line.startswith("|")]
    if len(rows) < 2:
        return f"<p>{escape(block)}</p>"
    header = _cells(rows[0])
    body_rows = [row for row in rows[2:] if not set(row.replace("|", "").strip()) <= {"-", ":"}]
    head = "".join(f"<th>{escape(cell)}</th>" for cell in header)
    body = []
    for row in body_rows:
        body.append("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in _cells(row)) + "</tr>")
    return "<table><thead><tr>" + head + "</tr></thead><tbody>" + "".join(body) + "</tbody></table>"


def _cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def _roi_table(rows: list[tuple[str, RoiView]]) -> str:
    lines = [
        "| View | Revenue | ROAS | ROI | Payback |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for name, view in rows:
        payback = "n/a"
        if view.pays_back_within_horizon is True and view.payback_days is not None:
            payback = f"{view.payback_days:.2f} days"
        elif view.pays_back_within_horizon is False:
            payback = "does not pay back"
        lines.append(
            f"| {name} | {_money(view.revenue_usd)} | {_plain(view.roas)} | "
            f"{_plain(view.roi)} | {payback} |"
        )
    return "\n".join(lines)


def _survey_line(survey) -> str:
    if survey is None or survey.nps is None:
        return "No post-event survey was recorded."
    rate = "n/a" if survey.response_rate is None else f"{survey.response_rate:.0%}"
    return (
        f"Pooled NPS {survey.nps:.2f} from {survey.responses} responses "
        f"({rate} of {survey.invitations} invitations)."
    )


def _synthetic(report: PostEventReport) -> str:
    if report.synthetic:
        return "This dataset is synthetic. The events, outlets, and figures are fictional."
    return report.dataset_label


def _money(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"${value:,.2f}"


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.0%}"


def _count(value: float | None) -> str:
    if value is None:
        return "n/a"
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    return f"{value:,.2f}"


def _plain(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value}"

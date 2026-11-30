import json
from pathlib import Path

from field_marketing.cli import main
from field_marketing.ingest import load_bundle
from field_marketing.numbers import rate
from field_marketing.post_event import run_post_event_report
from field_marketing.post_event_render import (
    render_post_event_html,
    render_post_event_json,
    render_post_event_markdown,
)
from field_marketing.schemas import ChannelBundle

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample_series"


def test_sample_post_event_headlines():
    report = run_post_event_report(load_bundle(SAMPLE))
    series = report.series
    assert series.verdict == "repeat"
    assert series.total_cost_usd == 3355
    assert series.planned_cost_usd == 3250
    assert series.show_rate == rate(150 / 174)
    assert series.attrition_rate == rate(1 - 150 / 174)
    assert series.walk_up_attendees == 172
    assert series.survey is not None
    assert series.survey.responses == 68
    assert series.survey.nps == 25
    assert series.objectives_met == 10
    assert series.objectives_scored == 14
    assert series.events_over_cap == 0
    assert series.first_order_position == "in_the_red"
    assert series.budget_cap_usd == 1000
    assert all(event.budget.actual_usd < 1000 for event in report.events)
    assert all(event.budget.over_cap is False for event in report.events)

    by_id = {event.event_id: event for event in report.events}
    redcedar = by_id["evt_redcedar_campus"]
    assert redcedar.show_rate == rate(40 / 50)
    assert redcedar.attrition_rate == rate(1 - 40 / 50)
    assert redcedar.survey is not None
    assert redcedar.survey.nps == rate((10 - 3) / 18 * 100)
    assert redcedar.objectives_met == 2
    assert any(goal.status == "missed" and goal.metric == "leads" for goal in redcedar.objectives)

    milltown = by_id["evt_milltown_festival"]
    assert milltown.verdict == "adjust"
    assert milltown.survey is not None
    assert milltown.survey.nps == -40
    assert any(item.code == "nps_negative" for item in milltown.insights)
    assert any(item.code == "verdict_adjust" for item in milltown.recommendations)

    lake = by_id["evt_lakeshore_ambassadors"]
    assert lake.show_rate == rate(24 / 12)
    assert lake.attrition_rate == 0
    assert any(item.code == "walk_ups_exceeded_registration" for item in lake.insights)

    street = by_id["evt_harborlight_street"]
    assert street.show_rate is None
    assert any(item.code == "over_plan" for item in street.insights)
    assert street.budget.variance_usd == 70

    assert report.insights == run_post_event_report(load_bundle(SAMPLE)).insights
    assert "Cvent" in json.dumps(report.sources)
    assert any("attrition" in note.lower() for note in report.rule_notes)


def test_post_event_can_focus_on_one_event():
    report = run_post_event_report(load_bundle(SAMPLE), event_id="evt_milltown_festival")
    assert report.focused_event_id == "evt_milltown_festival"
    assert [event.event_id for event in report.events] == ["evt_milltown_festival"]
    assert report.series.event_count == 6
    assert all(item.event_id in {None, "evt_milltown_festival"} for item in report.recommendations)


def test_survey_buckets_must_sum_to_responses():
    bundle = load_bundle(SAMPLE)
    payload = bundle.model_dump(mode="json")
    payload["surveys"][0]["responses"] = 99
    try:
        ChannelBundle.model_validate(payload)
    except Exception as exc:
        assert "responses" in str(exc)
    else:
        raise AssertionError("expected a validation error")


def test_checked_in_post_event_report_matches(tmp_path):
    report = run_post_event_report(load_bundle(SAMPLE))
    assert (SAMPLE / "post_event.json").read_text(encoding="utf-8") == render_post_event_json(
        report
    )
    assert (SAMPLE / "post_event.md").read_text(encoding="utf-8") == render_post_event_markdown(
        report
    )


def test_html_export_is_a_document():
    html = render_post_event_html(run_post_event_report(load_bundle(SAMPLE)))
    assert html.startswith("<!DOCTYPE html>")
    assert "Milltown community festival sponsorship" in html
    assert "NPS" in html
    assert "synthetic" in html.lower()


def test_cli_post_event_writes_all_formats(tmp_path, capsys):
    destination = tmp_path / "out"
    assert (
        main(
            [
                "post-event",
                "--input",
                str(SAMPLE),
                "--format",
                "all",
                "--out",
                str(destination),
                "--event-id",
                "evt_redcedar_campus",
            ]
        )
        == 0
    )
    payload = json.loads((destination / "post_event.json").read_text(encoding="utf-8"))
    assert payload["events"][0]["event_id"] == "evt_redcedar_campus"
    assert "Post-event report" in (destination / "post_event.md").read_text(encoding="utf-8")
    assert (
        (destination / "post_event.html").read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    )
    assert "post_event.html" in capsys.readouterr().out

import json
from pathlib import Path

from field_marketing.ingest import load_bundle
from field_marketing.numbers import money, rate
from field_marketing.pipeline import fingerprint, run_pipeline
from field_marketing.render import render_json, render_markdown

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample_series"


def test_sample_headlines_match_the_documented_arithmetic():
    report = run_pipeline(load_bundle(SAMPLE))
    summary = report.inputs_summary
    assert summary.events == 6
    assert summary.total_cost_usd == 45900
    assert summary.tracked_installs == 1125
    assert summary.tracked_first_purchases == 201
    assert summary.tracked_first_purchase_revenue_usd == 11295
    assert summary.attendees == 11510
    assert summary.engaged == 2480
    assert summary.cost_per_attendee_usd == 3.99
    assert summary.cost_per_engaged_usd == 18.51

    installs = report.organic_split.installs
    purchases = report.organic_split.first_purchases
    assert installs.organic is not None and installs.organic.point == 665
    assert purchases.organic is not None and purchases.organic.point == 130
    assert installs.method == "mixed"
    assert purchases.method == "mixed"
    assert installs.tracked_subtracted == 1125
    assert installs.tracked_not_in_baseline == 0

    by_event = {
        (row.event_id, row.metric): row.organic.point
        for row in report.organic_split.by_event
        if row.organic is not None
    }
    assert by_event[("evt_redcedar_campus", "installs")] == 65
    assert by_event[("evt_harborlight_meetup", "installs")] == 30
    assert by_event[("evt_harborlight_street", "installs")] == 70
    assert by_event[("evt_northline_booth", "installs")] == 250
    assert by_event[("evt_lakeshore_ambassadors", "installs")] == 20
    assert by_event[("evt_milltown_festival", "installs")] == 230
    assert by_event[("evt_milltown_festival", "first_purchases")] == 31
    milltown = next(
        row
        for row in report.organic_split.by_event
        if row.event_id == "evt_milltown_festival" and row.metric == "installs"
    )
    assert milltown.method == "pre_post"
    northline = next(
        row
        for row in report.organic_split.by_event
        if row.event_id == "evt_northline_booth" and row.metric == "installs"
    )
    assert northline.method == "event_vs_control"

    assert report.cpi.inorganic.unit_cost_usd == 40.8
    assert report.cpi.organic.unit_cost_usd == 69.02
    assert report.cpi.blended.unit_cost_usd == 25.64
    assert report.cpftp.inorganic.unit_cost_usd == 228.36
    assert report.cpftp.organic.unit_cost_usd == 353.08
    assert report.cpftp.blended.unit_cost_usd == 138.67
    assert "not additive" in report.cpi.reading

    d1, d7, d30 = report.retention.horizons
    assert (d1.field_rate, d1.baseline_rate, d1.difference_vs_baseline) == (0.5, 0.4, 0.1)
    assert (d7.field_rate, d7.baseline_rate, d7.difference_vs_baseline) == (0.4, 0.25, 0.15)
    assert (d30.field_rate, d30.baseline_rate, d30.difference_vs_baseline) == (0.2, 0.12, 0.08)
    assert report.retention.incremental_ltv_per_user_usd == 4.26
    assert report.retention.modeled_incremental_ltv_total_usd == 7625.4
    assert report.retention.observed_ltv_per_user_field_usd == 45
    assert report.retention.observed_ltv_difference_per_user_usd == 15
    assert report.retention.other_channel_label == "paid_social"

    assert report.advertising_value.total_value_usd == 31905
    assert report.advertising_value.total_impressions == 1_800_000
    assert report.advertising_value.included_in_roi is False
    earned = next(
        line for line in report.advertising_value.lines if line.mention_id == "med_milltown_earned"
    )
    assert earned.impressions_are_estimated is True
    assert earned.impressions == 80000
    assert earned.value_usd == 1200

    raw_aov = 11295 / 201
    raw_blended = 11295 + 130 * raw_aov
    assert report.roi.aov_usd == 56.194
    assert report.roi.blended.revenue_usd == money(raw_blended)
    assert report.roi.paid_only.roas == rate(11295 / 45900)
    assert report.roi.blended.roas == rate(raw_blended / 45900)
    assert report.roi.organic_inclusive.revenue_usd == 80550
    assert report.roi.organic_inclusive.roas == rate(80550 / 45900)
    assert report.roi.organic_inclusive.payback_days == 13.22
    assert report.roi.paid_only.pays_back_within_horizon is False
    assert report.roi.organic_inclusive.pays_back_within_horizon is True
    assert report.roi.ltv_source == "observed_field_cohort_gross_ltv"
    assert report.roi.advertising_value_included is False

    assert report.assumptions.currency == "USD"
    assert report.assumptions.synthetic is True
    assert report.assumptions.halo_multiplier == 1.0
    assert "halo" in report.assumptions.organic_methodology.lower()
    assert any("synthetic" in item.lower() for item in report.assumptions.limitations)
    assert [warning.code for warning in report.warnings] == [
        "impressions_estimated",
        "shared_region_variance_assumed_independent",
    ]
    assert report.events[0].event_id == "evt_redcedar_campus"
    assert report.events[0].blended_cpi_usd == 23.13
    assert "USD" in report.narrative[0]
    assert "estimate" in " ".join(report.narrative).lower()


def test_report_is_deterministic_and_order_independent():
    bundle = load_bundle(SAMPLE)
    first = run_pipeline(bundle)
    second = run_pipeline(bundle)
    assert first.model_dump() == second.model_dump()
    shuffled = bundle.model_copy(
        update={
            "events": list(reversed(bundle.events)),
            "tracked": list(reversed(bundle.tracked)),
            "baselines": list(reversed(bundle.baselines)),
        }
    )
    assert fingerprint(shuffled) == fingerprint(bundle)
    assert run_pipeline(shuffled).model_dump() == first.model_dump()


def test_json_bundle_round_trip_matches_the_directory():
    bundle = load_bundle(SAMPLE)
    again = type(bundle).model_validate(json.loads(bundle.model_dump_json()))
    assert run_pipeline(again).model_dump() == run_pipeline(bundle).model_dump()


def test_checked_in_example_report_matches_the_pipeline():
    report = run_pipeline(load_bundle(SAMPLE))
    assert (SAMPLE / "report.json").read_text(encoding="utf-8") == render_json(report)
    assert (SAMPLE / "report.md").read_text(encoding="utf-8") == render_markdown(report)


def test_readme_quotes_the_sample_headlines():
    readme = (SAMPLE.parents[1] / "README.md").read_text(encoding="utf-8")
    report = run_pipeline(load_bundle(SAMPLE))
    assert f"${report.cpi.blended.unit_cost_usd:,.2f}" in readme
    assert f"${report.advertising_value.total_value_usd:,.2f}" in readme
    assert str(report.roi.organic_inclusive.roas) in readme
    assert "MCP" in readme
    assert "synthetic" in readme.lower()

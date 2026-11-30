import pytest
from pydantic import ValidationError

from field_marketing.pipeline import run_pipeline
from field_marketing.schemas import ChannelBundle, Event
from tests.support import bundle_for


def test_flat_event_costs_are_summed():
    row = Event.model_validate(
        {
            "event_id": "evt_one",
            "name": "Flat",
            "event_type": "irl_event",
            "region": "alpha",
            "start_date": "2026-04-01",
            "end_date": "2026-04-02",
            "staffing_usd": 10,
            "swag_usd": 2.5,
        }
    )
    assert row.costs.total_usd == 12.5
    assert row.event_type == "irl_event"


def test_rejects_impossible_rows():
    with pytest.raises(ValidationError, match="first_purchases cannot exceed installs"):
        bundle_for(tracked_installs=5, tracked_ftp=9)
    with pytest.raises(ValidationError, match="USD"):
        bundle_for(config={"currency": "EUR"})
    with pytest.raises(ValidationError, match="exceeds cohort_size"):
        bundle_for(
            retention=[
                {
                    "cohort_id": "field",
                    "source": "field",
                    "cohort_size": 10,
                    "retained_d1": 11,
                    "retained_d7": 1,
                    "retained_d30": 1,
                }
            ]
        )


def test_rejects_dangling_and_duplicate_ids():
    bundle = bundle_for()
    payload = bundle.model_dump(mode="json")
    payload["events"].append(payload["events"][0])
    with pytest.raises(ValidationError, match="duplicate event_id"):
        ChannelBundle.model_validate(payload)

    payload = bundle.model_dump(mode="json")
    payload["attendance"].append({**payload["attendance"][0], "event_id": "evt_missing"})
    with pytest.raises(ValidationError, match="unknown events"):
        ChannelBundle.model_validate(payload)

    payload = bundle.model_dump(mode="json")
    payload["baselines"][1]["exposure_unit"] = "people"
    with pytest.raises(ValidationError, match="exposure_unit mismatch"):
        ChannelBundle.model_validate(payload)

    payload = bundle.model_dump(mode="json")
    del payload["attendance"][0]
    with pytest.raises(ValidationError, match="missing attendance"):
        ChannelBundle.model_validate(payload)


def test_negative_cost_is_rejected():
    with pytest.raises(ValidationError):
        Event.model_validate(
            {
                "event_id": "evt_one",
                "name": "Bad",
                "event_type": "booth",
                "region": "alpha",
                "start_date": "2026-04-02",
                "end_date": "2026-04-01",
                "costs": {"staffing_usd": -1},
            }
        )


def test_default_budget_cap_flags_events_over_1000_usd():
    report = run_pipeline(bundle_for())
    assert report.assumptions.event_budget_cap_usd == 1000
    assert report.events[0].cost_usd == 10000
    assert report.events[0].over_budget is True
    assert any(
        warning.code == "event_over_budget" and warning.event_id == "evt_one"
        for warning in report.warnings
    )


def test_budget_cap_can_be_removed():
    report = run_pipeline(bundle_for(config={"event_budget_cap_usd": None}))
    assert report.assumptions.event_budget_cap_usd is None
    assert report.events[0].over_budget is False
    assert all(warning.code != "event_over_budget" for warning in report.warnings)


def test_event_under_the_cap_is_not_flagged():
    report = run_pipeline(bundle_for(cost=640))
    assert report.events[0].cost_usd == 640
    assert report.events[0].over_budget is False
    assert all(warning.code != "event_over_budget" for warning in report.warnings)


def test_zero_organic_cpi_is_null_and_warned():
    report = run_pipeline(
        bundle_for(
            installs_event=300,
            installs_control=100,
            tracked_installs=200,
            ftp_event=40,
            ftp_control=0,
            tracked_ftp=40,
        )
    )
    # Install incremental is 200, tracked installs are 200, organic installs are 0.
    assert report.cpi.organic.unit_cost_usd is None
    assert report.cpi.inorganic.unit_cost_usd == 50
    assert report.cpi.blended.unit_cost_usd == 50
    assert any(warning.code == "zero_organic_outcomes" for warning in report.warnings)

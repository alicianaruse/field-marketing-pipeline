import math

from field_marketing.numbers import classify_interval, rate, round_to
from field_marketing.organic import estimate_organic_lift
from tests.support import event, observation, pair, tracked


def test_equal_exposure_organic_is_event_minus_control_minus_tracked():
    events = [event()]
    baselines = pair("evt_one", "installs", 800, 300) + pair("evt_one", "first_purchases", 100, 40)
    rows = [tracked()]
    split, warnings = estimate_organic_lift(
        events,
        baselines,
        rows,
        halo_multiplier=1,
        confidence_z=1.96,
        method="auto",
    )
    assert split.installs.organic is not None
    assert split.installs.organic.point == 300
    assert split.installs.incremental is not None
    assert split.installs.incremental.point == 500
    assert split.first_purchases.organic is not None
    assert split.first_purchases.organic.point == 20
    assert split.installs.method == "event_vs_control"
    assert warnings == []

    standard_error = 10 * math.sqrt(800 / 100 + 300 / 100)
    low = 500 - 1.96 * standard_error
    assert split.installs.incremental.standard_error == round_to(standard_error, 4)
    assert split.installs.organic.low == round_to(low - 200, 4)
    assert split.installs.organic.confidence == "high"
    assert split.installs.organic.direction == "positive"


def test_halo_scales_gross_incremental_before_tracked_subtraction():
    split, _warnings = estimate_organic_lift(
        [event()],
        pair("evt_one", "installs", 800, 300) + pair("evt_one", "first_purchases", 100, 40),
        [tracked()],
        halo_multiplier=1.1,
        confidence_z=1.96,
        method="auto",
    )
    assert split.installs.incremental is not None
    assert split.installs.incremental.point == 550
    assert split.installs.organic is not None
    assert split.installs.organic.point == 350


def test_tracked_above_incremental_floors_organic_and_warns():
    split, warnings = estimate_organic_lift(
        [event()],
        pair("evt_one", "installs", 800, 300) + pair("evt_one", "first_purchases", 100, 40),
        [tracked(installs=600, first_purchases=40, revenue=2000)],
        halo_multiplier=1,
        confidence_z=1.96,
        method="auto",
    )
    assert split.installs.organic is not None
    assert split.installs.organic.point == 0
    assert split.installs.organic.unfloored == -100
    assert split.installs.organic.low < 0
    codes = {warning.code for warning in warnings}
    assert "tracked_exceeds_incremental" in codes


def test_auto_prefers_control_and_pre_post_can_be_forced():
    baselines = pair("evt_one", "installs", 800, 300) + pair("evt_one", "first_purchases", 100, 40)
    baselines.append(observation("pre_i", "installs", "pre", "alpha", "evt_one", 100))
    baselines.append(observation("pre_f", "first_purchases", "pre", "alpha", "evt_one", 10))
    auto, _warnings = estimate_organic_lift(
        [event()],
        baselines,
        [tracked()],
        halo_multiplier=1,
        confidence_z=1.96,
        method="auto",
    )
    forced, _warnings = estimate_organic_lift(
        [event()],
        baselines,
        [tracked()],
        halo_multiplier=1,
        confidence_z=1.96,
        method="pre_post",
    )
    assert auto.installs.method == "event_vs_control"
    assert auto.installs.organic is not None and auto.installs.organic.point == 300
    assert forced.installs.method == "pre_post"
    # (800 - 100) - 200 tracked = 500 organic installs
    assert forced.installs.organic is not None
    assert forced.installs.organic.point == 500


def test_missing_baseline_is_unknown_not_zero():
    split, warnings = estimate_organic_lift(
        [event()],
        [],
        [tracked()],
        halo_multiplier=1,
        confidence_z=1.96,
        method="auto",
    )
    assert split.installs.organic is None
    assert split.installs.tracked_total == 200
    assert split.installs.tracked_not_in_baseline == 200
    assert any(warning.code == "organic_unknown" for warning in warnings)


def test_negative_events_do_not_inflate_the_channel_total():
    first = event(event_id="evt_up", region="alpha")
    second = event(event_id="evt_down", region="gamma")
    baselines = (
        pair("evt_up", "installs", 800, 300)
        + pair("evt_up", "first_purchases", 100, 40)
        + pair("evt_down", "installs", 100, 400, control_region="delta")
        + pair("evt_down", "first_purchases", 10, 40, control_region="delta")
    )
    # Rewrite the down event rows onto evt_down. pair() always uses event region alpha
    # and event_id from the argument, so the event-role region must match the event.
    fixed = []
    for row in baselines:
        if row.event_id == "evt_down" and row.role in {"event", "pre"}:
            fixed.append(row.model_copy(update={"region": "gamma"}))
        else:
            fixed.append(row)
    rows = [
        tracked(event_id="evt_up", code="UP"),
        tracked(event_id="evt_down", installs=50, first_purchases=5, revenue=100, code="DOWN"),
    ]
    split, warnings = estimate_organic_lift(
        [first, second],
        fixed,
        rows,
        halo_multiplier=1,
        confidence_z=1.96,
        method="auto",
    )
    # Up organic installs 300. Down unfloored = (100 - 400) - 50 = -350.
    # Channel organic floors the sum: max(0, 300 - 350) = 0, which is not 300.
    assert split.installs.organic is not None
    assert split.installs.organic.unfloored == -50
    assert split.installs.organic.point == 0
    assert any(warning.code == "negative_incremental" for warning in warnings)


def test_interval_labels():
    assert classify_interval(10, 12, 11) == ("high", "positive")
    assert classify_interval(1, 20, 10) == ("medium", "positive")
    assert classify_interval(-2, 4, 1) == ("low", "indeterminate")
    assert classify_interval(-8, -2, -5) == ("medium", "negative")
    assert classify_interval(0, 0, 0) == ("high", "flat")


def test_rate_rounding_is_half_up():
    assert rate(0.7554477124183007) == 0.755448
    assert round_to(1.005, 2) == 1.01
    assert round_to(-0.5947668, 6) == -0.594767

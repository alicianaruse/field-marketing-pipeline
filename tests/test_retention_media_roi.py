import math

from field_marketing.advertising import advertising_value
from field_marketing.numbers import money, rate
from field_marketing.retention import retention_effect
from field_marketing.roi import channel_roi
from field_marketing.schemas import (
    AdvertisingRequest,
    ChannelRoiRequest,
    MediaMention,
    RetentionCohort,
    RetentionRequest,
)


def _cohort(cohort_id, source, size, d1, d7, d30, revenue=None, label=""):
    payload = {
        "cohort_id": cohort_id,
        "source": source,
        "channel_label": label,
        "cohort_size": size,
        "retained_d1": d1,
        "retained_d7": d7,
        "retained_d30": d30,
    }
    if revenue is not None:
        payload["cumulative_revenue_usd"] = revenue
    return RetentionCohort.model_validate(payload)


def test_retention_rates_and_modeled_ltv():
    result, warnings = retention_effect(
        [
            _cohort("field", "field", 1000, 500, 400, 200),
            _cohort("base", "baseline", 2000, 800, 500, 240),
            _cohort("other", "other_channel", 1000, 450, 300, 150, label="paid_social"),
        ],
        horizons=[1, 7, 30],
        arpu_per_active_day_usd=1.5,
        confidence_z=1.96,
    )
    assert warnings == []
    d1 = result.horizons[0]
    assert d1.field_rate == 0.5
    assert d1.baseline_rate == 0.4
    assert d1.other_channel_rate == 0.45
    assert d1.difference_vs_baseline == 0.1
    standard_error = math.sqrt(0.5 * 0.5 / 1000 + 0.4 * 0.6 / 2000)
    assert d1.standard_error == rate(standard_error)
    # 1*0.5 + 6*0.4 + 23*0.2 = 7.5; baseline 1*0.4 + 6*0.25 + 23*0.12 = 4.66
    assert result.expected_active_days_field == 7.5
    assert result.expected_active_days_baseline == 4.66
    assert result.incremental_ltv_per_user_usd == 4.26
    assert result.incremental_ltv_basis == "modeled_from_retention_rate_difference"
    assert result.observed_ltv_per_user_field_usd is None


def test_observed_revenue_is_reported_beside_the_retention_ltv():
    result, _warnings = retention_effect(
        [
            _cohort("field", "field", 100, 50, 40, 20, revenue=4500),
            _cohort("base", "baseline", 100, 40, 25, 12, revenue=3000),
        ],
        horizons=[1, 7, 30],
        arpu_per_active_day_usd=1.5,
        confidence_z=1.96,
    )
    assert result.observed_ltv_per_user_field_usd == 45
    assert result.observed_ltv_per_user_baseline_usd == 30
    assert result.observed_ltv_difference_per_user_usd == 15
    assert result.incremental_ltv_basis == "modeled_from_retention_rate_difference"
    assert result.incremental_ltv_per_user_usd == 4.26


def test_advertising_value_uses_cpm_and_flags_fallback_impressions():
    result, warnings = advertising_value(
        [
            MediaMention.model_validate(
                {
                    "mention_id": "med_press",
                    "source_type": "press",
                    "impressions": 20000,
                    "mention_count": 1,
                    "outlet": "Sample Gazette",
                }
            ),
            MediaMention.model_validate(
                {
                    "mention_id": "med_social",
                    "source_type": "social",
                    "impressions": None,
                    "mention_count": 2,
                    "outlet": "Sample Feed",
                }
            ),
        ],
        cpm_benchmarks_usd={"press": 25, "social": 8, "earned_media": 15, "influencer": 12},
        impressions_per_mention={"press": 1, "social": 1000, "earned_media": 1, "influencer": 1},
        include_in_roi=False,
    )
    assert result.total_value_usd == 516
    by_id = {line.mention_id: line for line in result.lines}
    assert by_id["med_press"].value_usd == 500
    assert by_id["med_press"].impressions_are_estimated is False
    assert by_id["med_social"].impressions == 2000
    assert by_id["med_social"].value_usd == 16
    assert by_id["med_social"].impressions_are_estimated is True
    assert warnings[0].code == "impressions_estimated"
    assert "estimate" in result.estimate_note.lower()


def test_roi_views_payback_and_ave_exclusion():
    request = ChannelRoiRequest(
        cost_usd=10000,
        tracked_first_purchase_revenue_usd=2000,
        tracked_first_purchases=40,
        tracked_installs=200,
        organic_installs=300,
        organic_installs_low=200,
        organic_installs_high=400,
        organic_first_purchases=20,
        organic_first_purchases_low=10,
        organic_first_purchases_high=30,
        field_ltv_per_user_usd=40,
        advertising_value_usd=1300,
        include_ave_in_roi=False,
        ltv_horizon_days=30,
    )
    result, warnings = channel_roi(request)
    assert warnings == []
    assert result.aov_usd == 50
    assert result.aov_source == "tracked_first_purchases"
    assert result.paid_only.revenue_usd == 2000
    assert result.paid_only.roas == rate(2000 / 10000)
    assert result.paid_only.pays_back_within_horizon is False
    assert result.blended.revenue_usd == 3000
    assert result.blended.roas == rate(3000 / 10000)
    assert result.organic_inclusive.revenue_usd == 20000
    assert result.organic_inclusive.roas == rate(2)
    assert result.organic_inclusive.pays_back_within_horizon is True
    # day0 blended is 3000, total LTV value is 20000, cost 10000
    expected_days = 30 * (10000 - 3000) / (20000 - 3000)
    assert result.organic_inclusive.payback_days == money(expected_days)
    assert result.organic_inclusive.roas_at_organic_low == rate((200 + 200) * 40 / 10000)
    assert result.organic_inclusive.roas_at_organic_high == rate((200 + 400) * 40 / 10000)
    assert result.advertising_value_included is False

    with_ave, ave_warnings = channel_roi(request.model_copy(update={"include_ave_in_roi": True}))
    assert any(warning.code == "ave_included_in_roi" for warning in ave_warnings)
    assert with_ave.organic_inclusive.revenue_usd == 21300
    assert with_ave.organic_inclusive.payback_days == result.organic_inclusive.payback_days


def test_payback_is_immediate_or_never_on_first_purchase_views():
    immediate, _warnings = channel_roi(
        ChannelRoiRequest(
            cost_usd=100,
            tracked_first_purchase_revenue_usd=150,
            tracked_first_purchases=3,
            tracked_installs=3,
            organic_known=True,
            organic_installs=0,
            organic_installs_low=0,
            organic_installs_high=0,
            organic_first_purchases=0,
            organic_first_purchases_low=0,
            organic_first_purchases_high=0,
        )
    )
    assert immediate.paid_only.payback_days == 0
    assert immediate.paid_only.pays_back_within_horizon is True

    never, _warnings = channel_roi(
        ChannelRoiRequest(
            cost_usd=500,
            tracked_first_purchase_revenue_usd=40,
            tracked_first_purchases=1,
            tracked_installs=4,
            organic_known=False,
        )
    )
    assert never.paid_only.pays_back_within_horizon is False
    assert never.blended.roas is None
    assert never.organic_inclusive.revenue_usd is None


def test_partial_cpm_map_inherits_defaults():
    request = AdvertisingRequest.model_validate(
        {
            "media": [
                {
                    "mention_id": "med_one",
                    "source_type": "social",
                    "impressions": 1000,
                    "outlet": "Feed",
                }
            ],
            "cpm_benchmarks_usd": {"social": 10},
        }
    )
    assert request.cpm_benchmarks_usd["social"] == 10
    assert request.cpm_benchmarks_usd["press"] == 22


def test_retention_request_accepts_flat_day_columns():
    request = RetentionRequest.model_validate(
        {
            "retention": [
                {
                    "cohort_id": "field",
                    "source": "field",
                    "cohort_size": 10,
                    "retained_d1": 6,
                    "retained_d7": 4,
                    "retained_d30": 2,
                }
            ]
        }
    )
    assert request.retention[0].retained == {"1": 6, "7": 4, "30": 2}

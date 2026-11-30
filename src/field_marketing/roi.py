"""Paid-only, blended, and organic-inclusive return on the channel's own cost."""

from field_marketing.methodology import PAYBACK_NOTE, ROI_SCENARIO_NOTE
from field_marketing.numbers import days as round_days
from field_marketing.numbers import money, money4, rate, safe_div
from field_marketing.results import RoiResult, RoiView, WarningItem
from field_marketing.schemas import ChannelRoiRequest


def channel_roi(request: ChannelRoiRequest) -> tuple[RoiResult, list[WarningItem]]:
    warnings: list[WarningItem] = []
    if request.cost_usd == 0:
        warnings.append(
            WarningItem(
                code="zero_cost",
                message="Channel cost is 0, so ROAS and ROI are undefined. Payback is 0 days.",
            )
        )
    if request.include_ave_in_roi:
        warnings.append(
            WarningItem(
                code="ave_included_in_roi",
                message=(
                    "include_ave_in_roi is true, so the advertising-value estimate is added "
                    "to ROI revenue. It is still not cash."
                ),
            )
        )
    if request.tracked_first_purchases > 0:
        raw_aov = request.tracked_first_purchase_revenue_usd / request.tracked_first_purchases
        aov_source = "tracked_first_purchases"
    else:
        raw_aov = request.default_aov_usd
        aov_source = "config.default_aov_usd"

    clamped = (
        request.organic_installs_low < 0
        or request.organic_first_purchases_low < 0
        or request.organic_installs_high < 0
        or request.organic_first_purchases_high < 0
    )
    if request.field_ltv_per_user_usd is not None:
        ltv_source = "observed_field_cohort_gross_ltv"
    elif request.modeled_incremental_ltv_per_user_usd is not None:
        ltv_source = "first_order_plus_modeled_retention_premium"
    else:
        ltv_source = "first_order_only"
        if request.organic_known:
            warnings.append(
                WarningItem(
                    code="organic_inclusive_without_ltv",
                    message=(
                        "No observed field LTV and no modeled retention premium were provided. "
                        "The organic-inclusive view equals the blended first-purchase view."
                    ),
                )
            )

    point = _scenario(
        request,
        request.organic_installs,
        request.organic_first_purchases,
        raw_aov,
    )
    low = _scenario(
        request,
        max(0.0, request.organic_installs_low),
        max(0.0, request.organic_first_purchases_low),
        raw_aov,
    )
    high = _scenario(
        request,
        max(0.0, request.organic_installs_high),
        max(0.0, request.organic_first_purchases_high),
        raw_aov,
    )

    paid = _view(
        name="paid_only",
        request=request,
        point_revenue=point.paid_revenue,
        low_revenue=point.paid_revenue,
        high_revenue=point.paid_revenue,
        point_day0=point.paid_revenue,
        low_day0=point.paid_revenue,
        high_day0=point.paid_revenue,
        formula=(
            "tracked first-purchase revenue / cost. Organic lift and later LTV are excluded. "
            "Use this when comparing with a channel that only counts tracked conversions."
        ),
    )
    if request.organic_known:
        blended = _view(
            name="blended",
            request=request,
            point_revenue=point.blended_revenue,
            low_revenue=low.blended_revenue,
            high_revenue=high.blended_revenue,
            point_day0=point.blended_revenue,
            low_day0=low.blended_revenue,
            high_day0=high.blended_revenue,
            formula=(
                "(tracked first-purchase revenue + organic first purchases x observed AOV) / cost. "
                "Bands move the organic first-purchase count across its interval."
            ),
        )
        inclusive = _view(
            name="organic_inclusive",
            request=request,
            point_revenue=point.inclusive_revenue,
            low_revenue=low.inclusive_revenue,
            high_revenue=high.inclusive_revenue,
            point_day0=point.blended_revenue,
            low_day0=low.blended_revenue,
            high_day0=high.blended_revenue,
            formula=_inclusive_formula(ltv_source),
        )
    else:
        unavailable = (
            "Unavailable because organic lift could not be estimated. "
            "Use the paid-only view. Unknown organic is not treated as zero."
        )
        blended = _unavailable("blended", request, unavailable)
        inclusive = _unavailable("organic_inclusive", request, unavailable)

    result = RoiResult(
        contribution_margin=request.contribution_margin,
        aov_usd=money4(raw_aov) or 0.0,
        aov_source=aov_source,
        ltv_per_acquired_user_usd=money(request.field_ltv_per_user_usd),
        ltv_source=ltv_source,
        day0_first_purchase_revenue_usd=money(
            point.blended_revenue if request.organic_known else point.paid_revenue
        ),
        advertising_value_usd=money(request.advertising_value_usd) or 0.0,
        advertising_value_included=request.include_ave_in_roi,
        organic_interval_clamped_at_zero=clamped,
        ltv_horizon_days=request.ltv_horizon_days,
        scenario_note=ROI_SCENARIO_NOTE,
        payback_note=PAYBACK_NOTE,
        paid_only=paid,
        blended=blended,
        organic_inclusive=inclusive,
    )
    return result, warnings


class _Scenario:
    def __init__(
        self, paid_revenue: float, blended_revenue: float, inclusive_revenue: float
    ) -> None:
        self.paid_revenue = paid_revenue
        self.blended_revenue = blended_revenue
        self.inclusive_revenue = inclusive_revenue


def _scenario(
    request: ChannelRoiRequest,
    organic_installs: float,
    organic_ftp: float,
    aov: float,
) -> _Scenario:
    paid = request.tracked_first_purchase_revenue_usd
    blended = paid + organic_ftp * aov
    if request.field_ltv_per_user_usd is not None:
        inclusive = (request.tracked_installs + organic_installs) * request.field_ltv_per_user_usd
    elif request.modeled_incremental_ltv_per_user_usd is not None:
        premium = request.modeled_incremental_ltv_per_user_usd * (
            request.tracked_installs + organic_installs
        )
        inclusive = blended + premium
    else:
        inclusive = blended
    return _Scenario(paid, blended, inclusive)


def _view(
    *,
    name: str,
    request: ChannelRoiRequest,
    point_revenue: float,
    low_revenue: float,
    high_revenue: float,
    point_day0: float,
    low_day0: float,
    high_day0: float,
    formula: str,
) -> RoiView:
    def economics(
        revenue: float, day0: float
    ) -> tuple[float, float, float, float | None, bool | None]:
        ave = request.advertising_value_usd if request.include_ave_in_roi else 0.0
        # Payback recovers cost from customer contribution only. Advertising value
        # can be added to ROAS when requested, and it is still not treated as cash
        # that arrives on a schedule.
        customer = revenue * request.contribution_margin
        gross = revenue + ave
        contribution = customer + ave
        day0_contribution = day0 * request.contribution_margin
        payback, pays = _payback(
            day0_contribution,
            customer,
            request.cost_usd,
            request.ltv_horizon_days,
        )
        return gross, contribution, day0_contribution, payback, pays

    gross, contribution, _day0, payback, pays = economics(point_revenue, point_day0)
    low_gross, low_contribution, _low_day0, low_payback, low_pays = economics(low_revenue, low_day0)
    high_gross, high_contribution, _high_day0, high_payback, high_pays = economics(
        high_revenue, high_day0
    )
    return RoiView(
        name=name,
        revenue_usd=money(gross),
        contribution_usd=money(contribution),
        cost_usd=money(request.cost_usd) or 0.0,
        roas=rate(safe_div(gross, request.cost_usd)),
        roi=rate(safe_div(contribution - request.cost_usd, request.cost_usd)),
        roas_at_organic_low=rate(safe_div(low_gross, request.cost_usd)),
        roas_at_organic_high=rate(safe_div(high_gross, request.cost_usd)),
        roi_at_organic_low=rate(safe_div(low_contribution - request.cost_usd, request.cost_usd)),
        roi_at_organic_high=rate(safe_div(high_contribution - request.cost_usd, request.cost_usd)),
        payback_days=round_days(payback),
        pays_back_within_horizon=pays,
        payback_days_at_organic_low=round_days(low_payback),
        payback_days_at_organic_high=round_days(high_payback),
        pays_back_at_organic_low=low_pays,
        pays_back_at_organic_high=high_pays,
        formula=formula,
    )


def _unavailable(name: str, request: ChannelRoiRequest, formula: str) -> RoiView:
    return RoiView(
        name=name,
        revenue_usd=None,
        contribution_usd=None,
        cost_usd=money(request.cost_usd) or 0.0,
        roas=None,
        roi=None,
        roas_at_organic_low=None,
        roas_at_organic_high=None,
        roi_at_organic_low=None,
        roi_at_organic_high=None,
        payback_days=None,
        pays_back_within_horizon=None,
        payback_days_at_organic_low=None,
        payback_days_at_organic_high=None,
        pays_back_at_organic_low=None,
        pays_back_at_organic_high=None,
        formula=formula,
    )


def _payback(
    day0: float,
    total: float,
    cost: float,
    horizon: int,
) -> tuple[float | None, bool | None]:
    if cost <= 0:
        return 0.0, True
    if day0 >= cost:
        return 0.0, True
    if total < cost:
        return None, False
    remaining = total - day0
    if remaining <= 0:
        return None, False
    span = horizon * (cost - day0) / remaining
    if span > horizon:
        return None, False
    return span, True


def _inclusive_formula(ltv_source: str) -> str:
    if ltv_source == "observed_field_cohort_gross_ltv":
        return (
            "(tracked installs + organic installs) x observed field LTV per user / cost. "
            "Day-0 payback cash is still first-purchase revenue. "
            "Bands move organic installs and organic first purchases across their intervals. "
            "This gross LTV is the figure to compare with another channel that claims the "
            "full value of the users it acquired."
        )
    if ltv_source == "first_order_plus_modeled_retention_premium":
        return (
            "blended first-purchase revenue plus modeled retention-premium LTV "
            "times blended acquisitions, divided by cost. "
            "Use this when cohort revenue was not observed."
        )
    return "Same as blended first-purchase revenue because no LTV input was available."

"""Small validated rows for unit tests. Not the sample series."""

from field_marketing.schemas import (
    BaselineObservation,
    ChannelBundle,
    Event,
    TrackedConversion,
)

DAY = "2026-03-01"


def event(
    event_id: str = "evt_one",
    region: str = "alpha",
    cost: float = 10000,
    event_type: str = "meetup",
) -> Event:
    return Event.model_validate(
        {
            "event_id": event_id,
            "name": event_id,
            "event_type": event_type,
            "region": region,
            "start_date": DAY,
            "end_date": DAY,
            "costs": {"staffing_usd": cost},
        }
    )


def observation(
    observation_id: str,
    metric: str,
    role: str,
    region: str,
    event_id: str,
    count: int,
    exposure: float = 10,
) -> BaselineObservation:
    return BaselineObservation.model_validate(
        {
            "observation_id": observation_id,
            "metric": metric,
            "role": role,
            "region": region,
            "event_id": event_id,
            "count": count,
            "exposure": exposure,
            "exposure_unit": "thousand_person_days",
            "window_start": DAY,
            "window_end": DAY,
        }
    )


def tracked(
    event_id: str = "evt_one",
    installs: int = 200,
    first_purchases: int = 40,
    revenue: float = 2000,
    code: str = "CODE1",
) -> TrackedConversion:
    return TrackedConversion.model_validate(
        {
            "event_id": event_id,
            "source": "qr",
            "code": code,
            "scans_or_clicks": installs,
            "installs": installs,
            "first_purchases": first_purchases,
            "first_purchase_revenue_usd": revenue,
        }
    )


def pair(
    event_id: str, metric: str, event_count: int, control_count: int, control_region: str = "beta"
):
    region = "alpha"
    return [
        observation(f"{event_id}_{metric}_event", metric, "event", region, event_id, event_count),
        observation(
            f"{event_id}_{metric}_control",
            metric,
            "control",
            control_region,
            event_id,
            control_count,
        ),
    ]


def bundle_for(
    *,
    cost: float = 10000,
    installs_event: int = 800,
    installs_control: int = 300,
    ftp_event: int = 100,
    ftp_control: int = 40,
    tracked_installs: int = 200,
    tracked_ftp: int = 40,
    revenue: float = 2000,
    retention: list | None = None,
    media: list | None = None,
    config: dict | None = None,
) -> ChannelBundle:
    payload = {
        "events": [event(cost=cost).model_dump(mode="json")],
        "attendance": [{"event_id": "evt_one", "attendees": 100, "engaged": 40, "leads": 10}],
        "tracked": [
            tracked(
                installs=tracked_installs, first_purchases=tracked_ftp, revenue=revenue
            ).model_dump()
        ],
        "baselines": [
            row.model_dump(mode="json")
            for row in (
                pair("evt_one", "installs", installs_event, installs_control)
                + pair("evt_one", "first_purchases", ftp_event, ftp_control)
            )
        ],
        "retention": retention or [],
        "media": media or [],
        "config": config or {},
    }
    return ChannelBundle.model_validate(payload)

"""Earned-media advertising value equivalency. This is an estimate, not cash."""

from field_marketing.methodology import AVE_NOTE
from field_marketing.numbers import money
from field_marketing.results import AdvertisingLine, AdvertisingResult, WarningItem
from field_marketing.schemas import MediaMention


def advertising_value(
    mentions: list[MediaMention],
    *,
    cpm_benchmarks_usd: dict[str, float],
    impressions_per_mention: dict[str, int],
    include_in_roi: bool,
) -> tuple[AdvertisingResult, list[WarningItem]]:
    warnings: list[WarningItem] = []
    lines: list[AdvertisingLine] = []
    estimated_ids: list[str] = []
    for mention in sorted(mentions, key=lambda row: row.mention_id):
        cpm = cpm_benchmarks_usd.get(mention.source_type)
        if cpm is None:
            raise ValueError(f"no CPM benchmark for source_type {mention.source_type}")
        estimated = mention.impressions is None
        if estimated:
            per_mention = impressions_per_mention.get(mention.source_type)
            if per_mention is None:
                raise ValueError(
                    f"no impressions_per_mention fallback for source_type {mention.source_type}"
                )
            impressions = per_mention * mention.mention_count
            estimated_ids.append(mention.mention_id)
        else:
            impressions = mention.impressions or 0
        value = impressions / 1000 * cpm
        lines.append(
            AdvertisingLine(
                mention_id=mention.mention_id,
                event_id=mention.event_id,
                source_type=mention.source_type,
                outlet=mention.outlet,
                mention_count=mention.mention_count,
                impressions=impressions,
                impressions_are_estimated=estimated,
                cpm_usd=cpm,
                value_usd=money(value) or 0.0,
            )
        )
    if estimated_ids:
        warnings.append(
            WarningItem(
                code="impressions_estimated",
                message=(
                    "Impressions were missing and filled from impressions_per_mention for "
                    + ", ".join(estimated_ids)
                    + "."
                ),
            )
        )
    if include_in_roi:
        warnings.append(
            WarningItem(
                code="ave_included_in_roi",
                message=(
                    "include_ave_in_roi is true, so the advertising-value estimate is added "
                    "to ROI revenue. It is still not cash."
                ),
            )
        )
    by_type: dict[str, float] = {}
    for line in lines:
        by_type[line.source_type] = money(by_type.get(line.source_type, 0) + line.value_usd) or 0.0
    by_type = {key: by_type[key] for key in sorted(by_type)}
    total = money(sum(line.value_usd for line in lines)) or 0.0
    result = AdvertisingResult(
        total_value_usd=total,
        total_impressions=sum(line.impressions for line in lines),
        mention_count=sum(line.mention_count for line in lines),
        by_source_type_usd=by_type,
        lines=lines,
        included_in_roi=include_in_roi,
        cpm_benchmarks_usd={key: cpm_benchmarks_usd[key] for key in sorted(cpm_benchmarks_usd)},
        estimate_note=AVE_NOTE,
    )
    return result, warnings

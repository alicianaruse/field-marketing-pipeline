"""Load a channel bundle from a JSON document or a directory of CSV and JSON files."""

import csv
import json
from pathlib import Path

from field_marketing.schemas import ChannelBundle

_OPTIONAL_FILES = {
    "objectives": ("objectives.json", "objectives.csv"),
    "surveys": ("surveys.json", "surveys.csv"),
    "survey_themes": ("survey_themes.json", "survey_themes.csv"),
    "logistics": ("logistics.json", "logistics.csv"),
    "demographics": ("demographics.json", "demographics.csv"),
    "exhibitors": ("exhibitors.json", "exhibitors.csv"),
    "plans": ("plans.json", "plans.csv"),
}

_FILES = {
    "events": ("events.json", "events.csv"),
    "attendance": ("attendance.json", "attendance.csv"),
    "tracked": (
        "tracked.json",
        "tracked.csv",
        "tracked_conversions.json",
        "tracked_conversions.csv",
    ),
    "baselines": ("baselines.json", "baselines.csv"),
    "retention": ("retention.json", "retention.csv"),
    "media": ("media.json", "media.csv", "media_mentions.json", "media_mentions.csv"),
}


class IngestError(ValueError):
    """The files could not be read as a channel bundle."""


def load_bundle(path: str | Path) -> ChannelBundle:
    """Load events, outcomes, baselines, retention, media, and config.

    A JSON file must be one object with those keys. A directory must contain one
    file per entity. Config is optional in a directory and defaults when omitted.
    """
    source = Path(path)
    if source.is_dir():
        return _load_directory(source)
    if source.is_file() and source.suffix == ".json":
        return _load_json_bundle(source)
    raise IngestError(f"{source} is not a JSON bundle or a data directory")


def _load_json_bundle(path: Path) -> ChannelBundle:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise IngestError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise IngestError(f"{path} must contain a JSON object")
    return ChannelBundle.model_validate(payload)


def _load_directory(directory: Path) -> ChannelBundle:
    payload: dict[str, object] = {}
    for key, names in _FILES.items():
        found = [directory / name for name in names if (directory / name).is_file()]
        if len(found) > 1:
            joined = ", ".join(path.name for path in found)
            raise IngestError(f"multiple files supplied for {key}: {joined}")
        if not found:
            expected = " or ".join(names)
            raise IngestError(f"missing {expected} in {directory}")
        payload[key] = _read_table(found[0])
    for key, names in _OPTIONAL_FILES.items():
        found = [directory / name for name in names if (directory / name).is_file()]
        if len(found) > 1:
            joined = ", ".join(path.name for path in found)
            raise IngestError(f"multiple files supplied for {key}: {joined}")
        if found:
            payload[key] = _read_table(found[0])
    config_path = directory / "config.json"
    if config_path.is_file():
        try:
            payload["config"] = json.loads(config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise IngestError(f"{config_path} is not valid JSON: {exc}") from exc
    return ChannelBundle.model_validate(payload)


def _read_table(path: Path) -> list[object]:
    if path.suffix == ".json":
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise IngestError(f"{path} is not valid JSON: {exc}") from exc
        if not isinstance(payload, list):
            raise IngestError(f"{path} must contain a JSON list")
        return payload
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise IngestError(f"{path} has no header row")
        rows: list[object] = []
        for raw in reader:
            if raw is None:
                continue
            row: dict[str, str] = {}
            for key, value in raw.items():
                if key is None:
                    raise IngestError(f"{path} has a row with more columns than the header")
                row[key.strip()] = "" if value is None else value.strip()
            if all(value == "" for value in row.values()):
                continue
            rows.append(row)
        return rows

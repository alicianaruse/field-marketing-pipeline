import json
import subprocess
import sys
from pathlib import Path

import pytest

from field_marketing.cli import main
from field_marketing.ingest import load_bundle
from field_marketing.mcp_server import build_server, openai_tool_specs
from field_marketing.pipeline import run_pipeline

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample_series"
ROOT = Path(__file__).resolve().parents[1]


def test_cli_json_matches_the_library(capsys):
    assert main(["run", "--input", str(SAMPLE), "--format", "json"]) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    report = run_pipeline(load_bundle(SAMPLE))
    assert payload == report.model_dump(mode="json")
    assert payload["currency"] == "USD"
    assert payload["assumptions"]["halo_multiplier"] == 1.0


def test_cli_halo_override_and_markdown(capsys, tmp_path):
    assert main(["run", "--input", str(SAMPLE), "--format", "json", "--halo", "1.1"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["organic_split"]["installs"]["organic"]["point"] == 72
    assert payload["assumptions"]["halo_multiplier"] == 1.1

    destination = tmp_path / "report.md"
    assert (
        main(["run", "--input", str(SAMPLE), "--format", "markdown", "--out", str(destination)])
        == 0
    )
    text = destination.read_text(encoding="utf-8")
    assert "Advertising value" in text
    assert "estimate" in text.lower()
    assert "$3,355.00" in text
    assert "within cap" in text
    assert "does not pay back" in text


def test_cli_validation_error_is_json_on_stderr(tmp_path, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["run", "--input", str(empty)]) == 2
    captured = capsys.readouterr()
    payload = json.loads(captured.err)
    assert payload["error"] == "invalid_input"
    assert captured.out == ""


def test_module_entrypoint_runs_the_sample():
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "field_marketing",
            "run",
            "--input",
            str(SAMPLE),
            "--format",
            "json",
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["inputs_summary"]["total_cost_usd"] == 3355


def test_openai_tool_specs_name_the_tools():
    specs = openai_tool_specs()
    names = [item["function"]["name"] for item in specs]
    assert names == [
        "compute_channel_metrics",
        "estimate_organic_lift",
        "retention_effect",
        "advertising_value",
        "channel_roi",
        "post_event_report",
    ]
    compute = specs[0]["function"]
    assert "USD" in compute["description"] or "usd" in compute["description"].lower()
    assert "bundle" in json.dumps(compute["parameters"])


def test_mcp_compute_matches_the_library():
    import asyncio

    server = build_server()
    tools = asyncio.run(server.list_tools())
    assert {tool.name for tool in tools} == {
        "compute_channel_metrics",
        "estimate_organic_lift",
        "retention_effect",
        "advertising_value",
        "channel_roi",
        "post_event_report",
    }
    bundle = load_bundle(SAMPLE)
    result = asyncio.run(
        server.call_tool(
            "compute_channel_metrics",
            {"bundle": bundle.model_dump(mode="json")},
        )
    )
    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["cpi"]["blended"]["unit_cost_usd"] == 22.37
    assert result.structured_content["assumptions"]["event_budget_cap_usd"] == 1000
    assert result.structured_content["events"][0]["over_budget"] is False
    assert result.structured_content["advertising_value"]["included_in_roi"] is False


def test_mcp_rejects_a_call_with_no_inputs():
    import asyncio

    server = build_server()
    with pytest.raises(Exception, match="Provide bundle or input_path"):
        asyncio.run(server.call_tool("compute_channel_metrics", {}))

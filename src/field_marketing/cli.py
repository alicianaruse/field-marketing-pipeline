"""Command line interface. JSON goes to stdout. Errors go to stderr as JSON."""

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from field_marketing.ingest import IngestError, load_bundle
from field_marketing.mcp_server import openai_tool_specs, serve
from field_marketing.pipeline import run_pipeline
from field_marketing.post_event import run_post_event_report
from field_marketing.post_event_render import (
    render_post_event_html,
    render_post_event_json,
    render_post_event_markdown,
)
from field_marketing.render import render_json, render_markdown
from field_marketing.schemas import ChannelBundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="field-marketing",
        description="Measure field marketing as a channel. Money is USD.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser(
        "run", help="Compute a channel report from a bundle directory or JSON file."
    )
    run.add_argument(
        "--input", required=True, help="Directory of CSV/JSON files, or a JSON bundle."
    )
    run.add_argument("--format", choices=("json", "markdown", "both"), default="json")
    run.add_argument("--out", help="File for json or markdown. Directory when format is both.")
    run.add_argument("--halo", type=float, help="Override config.halo_multiplier.")
    run.add_argument("--margin", type=float, help="Override config.contribution_margin.")
    run.add_argument("--z", type=float, help="Override config.confidence_z.")
    run.add_argument(
        "--include-ave",
        action="store_true",
        help="Add the advertising-value estimate to ROI revenue. Payback still ignores it.",
    )

    post = sub.add_parser(
        "post-event",
        help="Write a post-event report for the series or one event.",
    )
    post.add_argument(
        "--input", required=True, help="Directory of CSV/JSON files, or a JSON bundle."
    )
    post.add_argument(
        "--format",
        choices=("json", "markdown", "html", "all"),
        default="markdown",
    )
    post.add_argument(
        "--event-id", help="Limit the event sections to one event. The series summary stays."
    )
    post.add_argument("--out", help="File for one format. Directory when format is all.")
    post.add_argument("--halo", type=float, help="Override config.halo_multiplier.")
    post.add_argument("--margin", type=float, help="Override config.contribution_margin.")
    post.add_argument("--z", type=float, help="Override config.confidence_z.")
    post.add_argument(
        "--include-ave",
        action="store_true",
        help="Add the advertising-value estimate to ROI revenue. Payback still ignores it.",
    )

    tools = sub.add_parser("tools", help="Print OpenAI-style function specs.")
    tools.add_argument("--out", help="Write the spec JSON to this file instead of stdout.")

    sub.add_parser("mcp", help="Serve the tools over MCP stdio.")

    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            return _run(args)
        if args.command == "post-event":
            return _post_event(args)
        if args.command == "tools":
            return _tools(args)
        serve()
        return 0
    except ValidationError as exc:
        _fail("validation_error", _validation_details(exc))
        return 2
    except (IngestError, ValueError) as exc:
        _fail("invalid_input", [{"message": str(exc)}])
        return 2


def _run(args: argparse.Namespace) -> int:
    bundle = load_bundle(args.input)
    bundle = _apply_overrides(bundle, args)
    report = run_pipeline(bundle)
    json_text = render_json(report)
    markdown_text = render_markdown(report)
    if args.format == "both":
        if not args.out:
            raise ValueError("--out directory is required when --format both")
        destination = Path(args.out)
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "report.json").write_text(json_text, encoding="utf-8")
        (destination / "report.md").write_text(markdown_text, encoding="utf-8")
        sys.stdout.write(f"wrote {destination / 'report.json'} and {destination / 'report.md'}\n")
        return 0
    text = json_text if args.format == "json" else markdown_text
    if args.out:
        destination = Path(args.out)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
        return 0
    sys.stdout.write(text)
    return 0


def _post_event(args: argparse.Namespace) -> int:
    bundle = _apply_overrides(load_bundle(args.input), args)
    report = run_post_event_report(bundle, event_id=args.event_id)
    rendered = {
        "json": render_post_event_json(report),
        "markdown": render_post_event_markdown(report),
        "html": render_post_event_html(report),
    }
    if args.format == "all":
        if not args.out:
            raise ValueError("--out directory is required when --format all")
        destination = Path(args.out)
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "post_event.json").write_text(rendered["json"], encoding="utf-8")
        (destination / "post_event.md").write_text(rendered["markdown"], encoding="utf-8")
        (destination / "post_event.html").write_text(rendered["html"], encoding="utf-8")
        sys.stdout.write(
            f"wrote {destination / 'post_event.json'}, {destination / 'post_event.md'}, "
            f"and {destination / 'post_event.html'}\n"
        )
        return 0
    text = rendered[args.format]
    if args.out:
        destination = Path(args.out)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
        return 0
    sys.stdout.write(text)
    return 0


def _apply_overrides(bundle: ChannelBundle, args: argparse.Namespace) -> ChannelBundle:
    raw = bundle.model_dump()
    config = raw["config"]
    if args.halo is not None:
        config["halo_multiplier"] = args.halo
    if args.margin is not None:
        config["contribution_margin"] = args.margin
    if args.z is not None:
        config["confidence_z"] = args.z
    if args.include_ave:
        config["include_ave_in_roi"] = True
    if config == bundle.model_dump()["config"]:
        return bundle
    raw["config"] = config
    return ChannelBundle.model_validate(raw)


def _tools(args: argparse.Namespace) -> int:
    text = json.dumps(openai_tool_specs(), indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        return 0
    sys.stdout.write(text)
    return 0


def _validation_details(exc: ValidationError) -> list[dict[str, str]]:
    details = []
    for error in exc.errors():
        details.append(
            {
                "loc": ".".join(str(item) for item in error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            }
        )
    return details


def _fail(code: str, details: list[dict[str, str]]) -> None:
    payload = {"error": code, "details": details}
    sys.stderr.write(json.dumps(payload, indent=2) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())

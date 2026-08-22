from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

from . import SOFTWARE_VERSION
from .comparison import (
    load_raw_artifact,
    snapshot_directories,
    update_history_index,
    write_repository_comparison,
    write_snapshot_diff,
)
from .events import attach_external_event_evidence
from .github import APIError, RateLimitError, collect_raw, parse_repository, plan_collection
from .operations import verify_manifest
from .report import write_artifacts
from .utils import read_json


def _default_output(repository: str) -> Path:
    owner, repo = parse_repository(repository)
    return Path("audit-output") / f"{owner}-{repo}"


def _add_collection_arguments(
    command: argparse.ArgumentParser, *, include_restart: bool = True
) -> None:
    command.add_argument(
        "--depth",
        choices=("triage", "standard"),
        default="standard",
        help="triage skips account sampling; standard adds profiles and network cohorts",
    )
    command.add_argument(
        "--profile-sample",
        type=int,
        help="Requested public profile sample size (standard default: 60)",
    )
    command.add_argument(
        "--network-sample",
        type=int,
        help="Requested accounts per network cohort (standard default: 60)",
    )
    command.add_argument(
        "--seed", type=int, help="Sampling seed (stable repository seed by default)"
    )
    command.add_argument(
        "--max-star-pages",
        type=int,
        help="Maximum evenly spaced stargazer pages (triage: 10; standard: 100)",
    )
    command.add_argument(
        "--max-community-pages",
        type=int,
        help="Maximum evenly spaced Issue and Fork pages (triage: 10; standard: 100)",
    )
    if include_restart:
        command.add_argument(
            "--restart",
            action="store_true",
            help="Discard a partial checkpoint or overwrite completed artifacts",
        )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ghma",
        description=(
            "Collect and analyze reproducible evidence about anomalous GitHub star activity."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {SOFTWARE_VERSION}")
    commands = parser.add_subparsers(dest="command", required=True)

    audit = commands.add_parser("audit", help="Collect public GitHub data and create a report")
    audit.add_argument("repository", help="Repository as owner/name or an HTTPS github.com URL")
    audit.add_argument("--output-dir", type=Path, help="Artifact directory")
    _add_collection_arguments(audit)

    analyze = commands.add_parser(
        "analyze", help="Re-analyze a previously collected raw JSON artifact"
    )
    analyze.add_argument("raw_json", type=Path, help="Path to raw.json or raw.partial.json")
    analyze.add_argument("--output-dir", type=Path, help="Artifact directory")
    analyze.add_argument(
        "--restart",
        action="store_true",
        help="Allow overwriting completed artifacts in the output directory",
    )

    compare = commands.add_parser(
        "compare", help="Create a matched, aggregate comparison from audit artifacts"
    )
    compare.add_argument(
        "analyses",
        nargs="+",
        type=Path,
        help="Two or more audit directories or analysis.json files",
    )
    compare.add_argument(
        "--output-dir", type=Path, default=Path("comparison-output"), help="Artifact directory"
    )
    compare.add_argument(
        "--restart", action="store_true", help="Allow overwriting completed comparison artifacts"
    )

    diff = commands.add_parser(
        "diff", help="Compare observed Star state in two snapshots of one repository"
    )
    diff.add_argument("earlier", type=Path, help="Earlier audit directory or raw.json")
    diff.add_argument("later", type=Path, help="Later audit directory or raw.json")
    diff.add_argument(
        "--output-dir", type=Path, default=Path("snapshot-diff-output"), help="Artifact directory"
    )
    diff.add_argument(
        "--restart", action="store_true", help="Allow overwriting completed diff artifacts"
    )

    monitor = commands.add_parser(
        "monitor", help="Append one read-only audit snapshot to local history"
    )
    monitor.add_argument("repository", help="Repository as owner/name or an HTTPS github.com URL")
    monitor.add_argument(
        "--history-dir",
        type=Path,
        help="History root (default: audit-history/owner-repo)",
    )
    _add_collection_arguments(monitor)

    plan = commands.add_parser(
        "plan", help="Preview collection access, page budgets, and request ceilings"
    )
    plan.add_argument("repository", help="Repository as owner/name or an HTTPS github.com URL")
    _add_collection_arguments(plan, include_restart=False)

    events = commands.add_parser(
        "events", help="Attach validated, structured external-event evidence to an audit"
    )
    events.add_argument("audit", type=Path, help="Audit directory or raw.json")
    events.add_argument("events_json", type=Path, help="Structured external-event JSON")
    events.add_argument("--output-dir", type=Path, required=True, help="New artifact directory")
    events.add_argument(
        "--restart", action="store_true", help="Allow overwriting completed output artifacts"
    )

    verify = commands.add_parser("verify", help="Verify files against an artifact manifest")
    verify.add_argument("artifact", type=Path, help="Artifact directory or manifest.json")
    return parser


def _validate_non_negative(name: str, value: int) -> None:
    if value < 0:
        raise ValueError(f"{name} must be zero or greater")


def _refuse_completed_output(
    output_dir: Path,
    restart: bool,
    ignored: set[Path] | None = None,
    names: tuple[str, ...] = ("raw.json", "analysis.json", "report.md", "manifest.json"),
) -> None:
    ignored = {path.resolve() for path in (ignored or set())}
    completed = [output_dir / name for name in names]
    existing = [path for path in completed if path.exists() and path.resolve() not in ignored]
    if not restart and existing:
        raise ValueError(
            f"Completed artifacts already exist in {output_dir}; use --restart to overwrite"
        )


def _print_artifacts(paths: dict[str, Path], heading: str = "Artifacts written") -> None:
    print(f"{heading}:")
    for name, path in paths.items():
        print(f"  {name}: {path.resolve()}")


def _collection_options(args: argparse.Namespace) -> dict[str, int | None]:
    profile_sample = args.profile_sample
    if profile_sample is None:
        profile_sample = 0 if args.depth == "triage" else 60
    network_sample = args.network_sample
    if network_sample is None:
        network_sample = 0 if args.depth == "triage" else 60
    max_star_pages = args.max_star_pages
    if max_star_pages is None:
        max_star_pages = 10 if args.depth == "triage" else 100
    max_community_pages = args.max_community_pages
    if max_community_pages is None:
        max_community_pages = 10 if args.depth == "triage" else 100
    _validate_non_negative("--profile-sample", profile_sample)
    _validate_non_negative("--network-sample", network_sample)
    _validate_non_negative("--max-star-pages", max_star_pages)
    _validate_non_negative("--max-community-pages", max_community_pages)
    return {
        "profile_sample_size": profile_sample,
        "network_sample_size": network_sample,
        "seed": args.seed,
        "max_star_pages": max_star_pages,
        "max_community_pages": max_community_pages,
    }


def _run_audit(args: argparse.Namespace) -> int:
    output_dir = args.output_dir or _default_output(args.repository)
    _refuse_completed_output(output_dir, args.restart)
    options = _collection_options(args)
    raw, partial_path = collect_raw(
        args.repository,
        output_dir,
        depth=args.depth,
        restart=args.restart,
        **options,
    )
    paths = write_artifacts(raw, output_dir, partial_path)
    _print_artifacts(paths, "Audit artifacts written")
    return 0


def _run_analyze(args: argparse.Namespace) -> int:
    source = args.raw_json.resolve()
    if not source.is_file():
        raise ValueError(f"Raw artifact does not exist: {source}")
    raw = read_json(source)
    repository = raw.get("repository", {}).get("full_name") or raw.get("repository_input")
    if not repository:
        raise ValueError("Raw artifact does not identify a repository")

    output_dir = args.output_dir or source.parent
    _refuse_completed_output(output_dir, args.restart, ignored={source})
    paths = write_artifacts(raw, output_dir)
    _print_artifacts(paths, "Audit artifacts written")
    return 0


def _run_compare(args: argparse.Namespace) -> int:
    if len(args.analyses) < 2:
        raise ValueError("compare requires at least two analysis artifacts")
    _refuse_completed_output(
        args.output_dir,
        args.restart,
        names=("comparison.json", "report.md", "manifest.json"),
    )
    paths = write_repository_comparison(args.analyses, args.output_dir)
    _print_artifacts(paths, "Comparison artifacts written")
    return 0


def _run_diff(args: argparse.Namespace) -> int:
    _refuse_completed_output(
        args.output_dir,
        args.restart,
        names=("diff.json", "changes.local.json", "report.md", "manifest.json"),
    )
    paths = write_snapshot_diff(args.earlier, args.later, args.output_dir)
    _print_artifacts(paths, "Snapshot-diff artifacts written")
    return 0


def _run_plan(args: argparse.Namespace) -> int:
    options = _collection_options(args)
    plan = plan_collection(args.repository, depth=args.depth, **options)
    print(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def _run_events(args: argparse.Namespace) -> int:
    raw, _ = load_raw_artifact(args.audit)
    if not args.events_json.is_file():
        raise ValueError(f"External-event evidence does not exist: {args.events_json}")
    evidence = read_json(args.events_json)
    enriched = attach_external_event_evidence(raw, evidence)
    _refuse_completed_output(args.output_dir, args.restart)
    paths = write_artifacts(enriched, args.output_dir)
    _print_artifacts(paths, "Event-enriched audit artifacts written")
    return 0


def _run_verify(args: argparse.Namespace) -> int:
    result = verify_manifest(args.artifact)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["valid"] else 1


def _snapshot_name(raw: dict) -> str:
    value = raw.get("collection", {}).get("completed_at")
    if not value:
        raise ValueError("Completed snapshot has no collection timestamp")
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def _run_monitor(args: argparse.Namespace) -> int:
    owner, repo = parse_repository(args.repository)
    full_name = f"{owner}/{repo}"
    history_dir = args.history_dir or Path("audit-history") / f"{owner}-{repo}"
    history_dir.mkdir(parents=True, exist_ok=True)
    previous = snapshot_directories(history_dir)
    pending = history_dir / ".pending"
    completed_raw = pending / "raw.json"

    if completed_raw.is_file():
        raw = read_json(completed_raw)
        snapshot_repo = raw.get("repository", {}).get("full_name") or raw.get("repository_input")
        if str(snapshot_repo).casefold() != full_name.casefold():
            raise ValueError("Pending completed snapshot belongs to a different repository")
        if not all(
            (pending / name).is_file() for name in ("analysis.json", "report.md", "manifest.json")
        ):
            write_artifacts(raw, pending)
    else:
        options = _collection_options(args)
        raw, partial_path = collect_raw(
            full_name,
            pending,
            depth=args.depth,
            restart=args.restart,
            **options,
        )
        write_artifacts(raw, pending, partial_path)

    snapshot_dir = history_dir / _snapshot_name(raw)
    if snapshot_dir.exists():
        raise ValueError(f"Snapshot directory already exists: {snapshot_dir}")
    pending.rename(snapshot_dir)

    outputs = {
        "snapshot": snapshot_dir,
        "history": update_history_index(history_dir),
    }
    if previous:
        diff_dir = snapshot_dir / "diff-from-previous"
        diff_paths = write_snapshot_diff(previous[-1], snapshot_dir, diff_dir)
        outputs["diff_report"] = diff_paths["report"]
        outputs["diff"] = diff_paths["diff"]
    _print_artifacts(outputs, "Monitoring snapshot written")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            return _run_audit(args)
        if args.command == "analyze":
            return _run_analyze(args)
        if args.command == "compare":
            return _run_compare(args)
        if args.command == "diff":
            return _run_diff(args)
        if args.command == "monitor":
            return _run_monitor(args)
        if args.command == "plan":
            return _run_plan(args)
        if args.command == "events":
            return _run_events(args)
        if args.command == "verify":
            return _run_verify(args)
        parser.error("a command is required")
    except RateLimitError as error:
        reset = f" Reset: {error.reset_at}." if error.reset_at else ""
        print(
            "GitHub API rate limit reached; progress remains in raw.partial.json."
            f"{reset} Re-run the same command to resume.",
            file=sys.stderr,
        )
        return 2
    except (APIError, OSError, TypeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

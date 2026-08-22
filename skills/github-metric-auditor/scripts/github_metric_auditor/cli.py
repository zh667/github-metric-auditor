from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import SOFTWARE_VERSION
from .github import APIError, RateLimitError, collect_raw, parse_repository
from .report import write_artifacts
from .utils import read_json


def _default_output(repository: str) -> Path:
    owner, repo = parse_repository(repository)
    return Path("audit-output") / f"{owner}-{repo}"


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
    audit.add_argument(
        "--depth",
        choices=("triage", "standard"),
        default="standard",
        help="triage skips account sampling; standard adds profiles and network cohorts",
    )
    audit.add_argument("--output-dir", type=Path, help="Artifact directory")
    audit.add_argument(
        "--profile-sample",
        type=int,
        help="Requested public profile sample size (standard default: 60)",
    )
    audit.add_argument(
        "--network-sample",
        type=int,
        help="Requested accounts per network cohort (standard default: 60)",
    )
    audit.add_argument("--seed", type=int, help="Sampling seed (stable repository seed by default)")
    audit.add_argument(
        "--max-star-pages",
        type=int,
        help="Maximum evenly spaced stargazer pages (triage: 10; standard: 100)",
    )
    audit.add_argument(
        "--max-community-pages",
        type=int,
        help="Maximum evenly spaced Issue and Fork pages (triage: 10; standard: 100)",
    )
    audit.add_argument(
        "--restart",
        action="store_true",
        help="Discard a partial checkpoint or overwrite completed artifacts",
    )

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
    return parser


def _validate_non_negative(name: str, value: int) -> None:
    if value < 0:
        raise ValueError(f"{name} must be zero or greater")


def _refuse_completed_output(
    output_dir: Path, restart: bool, ignored: set[Path] | None = None
) -> None:
    ignored = {path.resolve() for path in (ignored or set())}
    completed = [
        output_dir / name for name in ("raw.json", "analysis.json", "report.md", "manifest.json")
    ]
    existing = [path for path in completed if path.exists() and path.resolve() not in ignored]
    if not restart and existing:
        raise ValueError(
            f"Completed artifacts already exist in {output_dir}; use --restart to overwrite"
        )


def _print_artifacts(paths: dict[str, Path]) -> None:
    print("Audit artifacts written:")
    for name in ("report", "analysis", "raw", "manifest"):
        print(f"  {name}: {paths[name].resolve()}")


def _run_audit(args: argparse.Namespace) -> int:
    output_dir = args.output_dir or _default_output(args.repository)
    _refuse_completed_output(output_dir, args.restart)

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

    raw, partial_path = collect_raw(
        args.repository,
        output_dir,
        depth=args.depth,
        profile_sample_size=profile_sample,
        network_sample_size=network_sample,
        seed=args.seed,
        max_star_pages=max_star_pages,
        max_community_pages=max_community_pages,
        restart=args.restart,
    )
    paths = write_artifacts(raw, output_dir, partial_path)
    _print_artifacts(paths)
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
    _print_artifacts(paths)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            return _run_audit(args)
        if args.command == "analyze":
            return _run_analyze(args)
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

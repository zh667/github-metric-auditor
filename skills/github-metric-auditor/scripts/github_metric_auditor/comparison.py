from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from . import METHODOLOGY_VERSION, SOFTWARE_VERSION
from .analysis import flatten_stargazers, parse_timestamp
from .utils import read_json, sha256_file, utc_now, write_json_atomic, write_text_atomic

COMPARISON_SCHEMA_VERSION = "1.1"
SNAPSHOT_DIFF_SCHEMA_VERSION = "1.0"
HISTORY_SCHEMA_VERSION = "1.0"


def _artifact_path(path: Path, filename: str) -> Path:
    candidate = path / filename if path.is_dir() else path
    if not candidate.is_file():
        raise ValueError(f"Artifact does not exist: {candidate}")
    return candidate.resolve()


def load_analysis_artifact(path: Path) -> tuple[dict[str, Any], Path]:
    artifact = _artifact_path(path, "analysis.json")
    value = read_json(artifact)
    if not value.get("repository", {}).get("full_name"):
        raise ValueError(f"Analysis artifact does not identify a repository: {artifact}")
    return value, artifact


def load_raw_artifact(path: Path) -> tuple[dict[str, Any], Path]:
    artifact = _artifact_path(path, "raw.json")
    value = read_json(artifact)
    repository = value.get("repository", {}).get("full_name") or value.get("repository_input")
    if not repository:
        raise ValueError(f"Raw artifact does not identify a repository: {artifact}")
    return value, artifact


def _spread(values: Iterable[float | None]) -> float:
    known = [float(value) for value in values if value is not None]
    return max(known) - min(known) if len(known) >= 2 else 0.0


def _phase_state(analysis: dict[str, Any], phase: str) -> str:
    if phase == "profiles":
        return "run" if int(analysis.get("profiles", {}).get("requested") or 0) else "not_run"
    strength = analysis.get(phase, {}).get("strength")
    return "not_run" if strength == "not_run" else "run"


def comparison_compatibility(analyses: list[dict[str, Any]]) -> dict[str, Any]:
    if len(analyses) < 2:
        raise ValueError("At least two analysis artifacts are required")

    reasons: list[str] = []
    schemas = {str(item.get("schema_version") or "unknown") for item in analyses}
    if len(schemas) != 1:
        reasons.append("analysis schema versions differ")

    methodologies = {str(item.get("methodology_version") or "unknown") for item in analyses}
    if len(methodologies) != 1:
        reasons.append("methodology versions differ")

    depths = {str(item.get("depth") or "unknown") for item in analyses}
    if len(depths) != 1:
        reasons.append("analysis depths differ")

    completeness = {
        str(item.get("coverage", {}).get("data_completeness") or "unknown") for item in analyses
    }
    if len(completeness) != 1:
        reasons.append("data-completeness classes differ")

    timeline_spread = _spread(
        item.get("coverage", {}).get("timeline_coverage") for item in analyses
    )
    if timeline_spread > 0.05:
        reasons.append("Star timeline coverage differs by more than 5 percentage points")

    for phase in ("profiles", "network", "community_consistency"):
        states = {_phase_state(item, phase) for item in analyses}
        if len(states) != 1:
            label = "Issue/Fork" if phase == "community_consistency" else phase
            reasons.append(f"{label} phase availability differs")

    if {_phase_state(item, "profiles") for item in analyses} == {"run"} and _spread(
        item.get("profiles", {}).get("completion_rate") for item in analyses
    ) > 0.1:
        reasons.append("profile completion differs by more than 10 percentage points")

    if {_phase_state(item, "network") for item in analyses} == {"run"}:
        for cohort in ("microburst", "baseline"):
            spread = _spread(
                item.get("network", {}).get("completion_rate", {}).get(cohort) for item in analyses
            )
            if spread > 0.1:
                reasons.append(
                    f"network {cohort} completion differs by more than 10 percentage points"
                )

    if {_phase_state(item, "community_consistency") for item in analyses} == {"run"}:
        for stream in ("issues", "forks"):
            spread = _spread(
                item.get("community_consistency", {})
                .get("coverage", {})
                .get(stream, {})
                .get("rate")
                for item in analyses
            )
            if spread > 0.1:
                reasons.append(f"{stream} coverage differs by more than 10 percentage points")

    return {
        "comparable": not reasons,
        "collection_compatible": not reasons,
        "reasons": reasons,
        "timeline_coverage_spread": round(timeline_spread, 4),
        "required": (
            "Matching schema, methodology, depth, completeness class, phase availability, and "
            "bounded coverage differences."
        ),
    }


def _repository_age_days(analysis: dict[str, Any]) -> int | None:
    created = parse_timestamp(analysis.get("repository", {}).get("created_at"))
    analyzed = parse_timestamp(analysis.get("analyzed_at"))
    if created is None or analyzed is None:
        return None
    return max(0, (analyzed - created).days)


def _observation_span_days(analysis: dict[str, Any]) -> int:
    daily = analysis.get("timing", {}).get("daily_counts", [])
    dates = sorted(
        parsed.date()
        for row in daily
        if (parsed := parse_timestamp(str(row.get("date") or ""))) is not None
    )
    return (dates[-1] - dates[0]).days + 1 if dates else 0


def analytical_comparability(analyses: list[dict[str, Any]]) -> dict[str, Any]:
    if len(analyses) < 2:
        raise ValueError("At least two analysis artifacts are required")

    reasons: list[str] = []
    stars = [int(item.get("engagement", {}).get("stars") or 0) for item in analyses]
    positive_stars = [value for value in stars if value > 0]
    star_ratio = (
        max(positive_stars) / min(positive_stars) if len(positive_stars) == len(stars) else None
    )
    if min(stars) < 10:
        reasons.append("at least one repository has fewer than 10 Stars")
    elif star_ratio is not None and star_ratio > 10:
        reasons.append("declared Star counts differ by more than 10x")

    ages = [_repository_age_days(item) for item in analyses]
    known_ages = [value for value in ages if value is not None]
    age_ratio = None
    if len(known_ages) == len(ages) and min(known_ages) > 0:
        age_ratio = max(known_ages) / min(known_ages)
        if age_ratio > 4 and max(known_ages) - min(known_ages) > 365:
            reasons.append("repository ages differ by more than 4x and one year")

    spans = [_observation_span_days(item) for item in analyses]
    if min(spans) < 14 and max(spans) >= 90:
        reasons.append("observed Star-history spans are too different for a useful baseline")

    profile_states = {_phase_state(item, "profiles") for item in analyses}
    profile_completed = [int(item.get("profiles", {}).get("completed") or 0) for item in analyses]
    if profile_states == {"run"} and min(profile_completed) < 20:
        reasons.append("at least one profile sample has fewer than 20 completed accounts")

    return {
        "comparable": not reasons,
        "reasons": reasons,
        "diagnostics": {
            "declared_stars": stars,
            "star_scale_ratio": round(star_ratio, 2) if star_ratio is not None else None,
            "repository_age_days": ages,
            "repository_age_ratio": round(age_ratio, 2) if age_ratio is not None else None,
            "observed_timeline_span_days": spans,
            "completed_profile_samples": profile_completed,
        },
        "required": (
            "At least 10 Stars per repository, no more than 10x Star-scale difference, broadly "
            "similar repository age and observed-history span, and at least 20 completed profiles "
            "when profile analysis ran."
        ),
    }


def _maximum_microburst(analysis: dict[str, Any]) -> dict[str, Any]:
    candidates = analysis.get("timing", {}).get("microbursts", {}).get("candidate_days", [])
    if not candidates:
        return {"count_30m": 0, "share_of_day": 0.0}
    strongest = max(
        candidates,
        key=lambda item: item.get("windows", {}).get("30", {}).get("count", 0),
    )
    return {
        "count_30m": int(strongest.get("windows", {}).get("30", {}).get("count") or 0),
        "share_of_day": float(strongest.get("primary_share_of_day") or 0.0),
    }


def build_repository_comparison(analyses: list[dict[str, Any]]) -> dict[str, Any]:
    compatibility = comparison_compatibility(analyses)
    if not compatibility["comparable"]:
        raise ValueError("Artifacts are not comparable: " + "; ".join(compatibility["reasons"]))

    analytical = analytical_comparability(analyses)
    repositories = []
    seen: set[str] = set()
    for analysis in analyses:
        full_name = str(analysis["repository"]["full_name"])
        key = full_name.casefold()
        if key in seen:
            raise ValueError(f"Repository appears more than once: {full_name}")
        seen.add(key)
        engagement = analysis.get("engagement", {})
        profiles = analysis.get("profiles", {})
        repositories.append(
            {
                "full_name": full_name,
                "analyzed_at": analysis.get("analyzed_at"),
                "depth": analysis.get("depth"),
                "evidence_level": analysis.get("evidence", {}).get("level"),
                "coverage": analysis.get("coverage", {}),
                "engagement": engagement,
                "timing": {
                    "burst_share": analysis.get("timing", {}).get("burst_share"),
                    "burst_days": len(analysis.get("timing", {}).get("bursts", [])),
                    "maximum_microburst": _maximum_microburst(analysis),
                },
                "profile_observations": {
                    "sample_size": profiles.get("overall", {}).get("sample_size"),
                    "low_activity_rate": profiles.get("overall", {})
                    .get("low_activity_accounts", {})
                    .get("rate"),
                    "ghost_rate": profiles.get("overall", {}).get("ghost_accounts", {}).get("rate"),
                },
                "network_strength": analysis.get("network", {}).get("strength"),
                "community_strength": analysis.get("community_consistency", {}).get("strength"),
            }
        )
    repositories.sort(key=lambda item: item["full_name"].casefold())
    return {
        "schema_version": COMPARISON_SCHEMA_VERSION,
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "generated_at": utc_now(),
        "kind": "repository_comparison",
        "compatibility": compatibility,
        "analytical_comparability": analytical,
        "repositories": repositories,
        "interpretation": (
            "A matched descriptive comparison; it is not a popularity ranking or attribution."
            if analytical["comparable"]
            else (
                "Collection is matched, but these repositories are not a meaningful analytical "
                "baseline."
            )
        ),
    }


def _percent(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.1%}"


def render_repository_comparison(comparison: dict[str, Any]) -> str:
    analytical = comparison["analytical_comparability"]
    lines = [
        "# GitHub Metric Audit — Matched Repository Comparison",
        "",
        f"> Generated {comparison['generated_at']} by GitHub Metric Auditor "
        f"{comparison['software_version']} (methodology {comparison['methodology_version']}).",
        "",
        "## Compatibility",
        "",
        "**Collection-compatible: yes.** Inputs use matched methodology, depth, phase "
        "availability, and bounded coverage differences.",
        "",
        f"**Analytically comparable: {'yes' if analytical['comparable'] else 'no'}.**",
        "",
    ]
    if analytical["reasons"]:
        lines.extend(f"- {reason}" for reason in analytical["reasons"])
        lines.extend(
            [
                "",
                "The table below is retained for transparent aggregate inspection, but it must "
                "not be presented as a valid repository baseline.",
                "",
            ]
        )
    lines.extend(
        [
            "## Observations",
            "",
            "| Repository | Stars | Coverage | Evidence | Burst share | Max 30m | Issues/star | "
            "Forks/star | Network | Issue/Fork |",
            "|---|---:|---:|---|---:|---:|---:|---:|---|---|",
        ]
    )
    for row in comparison["repositories"]:
        engagement = row["engagement"]
        timing = row["timing"]
        issues_per_star = engagement.get("issues_per_star")
        forks_per_star = engagement.get("forks_per_star")
        lines.append(
            f"| {row['full_name']} | {engagement.get('stars', 0):,} | "
            f"{_percent(row['coverage'].get('timeline_coverage'))} | "
            f"{row['evidence_level']} | {_percent(timing.get('burst_share'))} | "
            f"{timing['maximum_microburst']['count_30m']} | "
            f"{issues_per_star if issues_per_star is not None else 'N/A'} | "
            f"{forks_per_star if forks_per_star is not None else 'N/A'} | "
            f"{row['network_strength']} | {row['community_strength']} |"
        )
    lines.extend(
        [
            "",
            "Ratios and evidence levels are descriptive. Repository type, age, audience, and "
            "external exposure can differ even when collection coverage is matched.",
            "",
            "## Attribution boundary",
            "",
            "This comparison identifies differences in public interaction patterns. It does not "
            "rank repository quality or prove who caused any anomalous activity.",
            "",
        ]
    )
    return "\n".join(lines)


def write_repository_comparison(analysis_paths: list[Path], output_dir: Path) -> dict[str, Path]:
    loaded = [load_analysis_artifact(path) for path in analysis_paths]
    comparison = build_repository_comparison([item[0] for item in loaded])
    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_path = output_dir / "comparison.json"
    report_path = output_dir / "report.md"
    manifest_path = output_dir / "manifest.json"
    write_json_atomic(comparison_path, comparison)
    write_text_atomic(report_path, render_repository_comparison(comparison))
    manifest = {
        "schema_version": "1.0",
        "generated_at": utc_now(),
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "kind": "repository_comparison",
        "repositories": [item["full_name"] for item in comparison["repositories"]],
        "inputs": [
            {
                "repository": analysis["repository"]["full_name"],
                "analysis_sha256": sha256_file(path),
            }
            for analysis, path in loaded
        ],
        "files": {
            "comparison.json": {"sha256": sha256_file(comparison_path)},
            "report.md": {"sha256": sha256_file(report_path)},
        },
    }
    write_json_atomic(manifest_path, manifest)
    return {"comparison": comparison_path, "report": report_path, "manifest": manifest_path}


def _snapshot_time(raw: dict[str, Any]) -> str:
    collection = raw.get("collection", {})
    value = collection.get("completed_at") or collection.get("started_at")
    if parse_timestamp(value) is None:
        raise ValueError("Raw artifact does not contain a valid collection timestamp")
    return str(value)


def _star_map(raw: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in flatten_stargazers(raw):
        result[item["login"]] = item["starred_at"]
    return result


def build_snapshot_diff(
    earlier: dict[str, Any], later: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    earlier_repo = str(
        earlier.get("repository", {}).get("full_name") or earlier.get("repository_input") or ""
    )
    later_repo = str(
        later.get("repository", {}).get("full_name") or later.get("repository_input") or ""
    )
    if not earlier_repo or earlier_repo.casefold() != later_repo.casefold():
        raise ValueError("Snapshot diff requires two artifacts from the same repository")

    earlier_time = _snapshot_time(earlier)
    later_time = _snapshot_time(later)
    if parse_timestamp(later_time) < parse_timestamp(earlier_time):
        raise ValueError("Later snapshot predates the earlier snapshot")

    earlier_stars = _star_map(earlier)
    later_stars = _star_map(later)
    added_logins = sorted(set(later_stars) - set(earlier_stars), key=str.casefold)
    removed_logins = sorted(set(earlier_stars) - set(later_stars), key=str.casefold)
    retained_logins = set(earlier_stars) & set(later_stars)
    retimed_logins = sorted(
        (login for login in retained_logins if earlier_stars[login] != later_stars[login]),
        key=str.casefold,
    )

    earlier_declared = int(earlier.get("repository", {}).get("stargazers_count") or 0)
    later_declared = int(later.get("repository", {}).get("stargazers_count") or 0)
    earlier_coverage = min(1.0, len(earlier_stars) / earlier_declared) if earlier_declared else 1.0
    later_coverage = min(1.0, len(later_stars) / later_declared) if later_declared else 1.0
    exact = earlier_coverage == 1.0 and later_coverage == 1.0
    limitations = []
    if not exact:
        limitations.append(
            "At least one Star timeline is incomplete; additions and removals describe only "
            "identifiers observed in the collected pages."
        )
    limitations.append(
        "A disappeared Star is a public state transition, not evidence of manipulation or "
        "owner intent."
    )

    diff = {
        "schema_version": SNAPSHOT_DIFF_SCHEMA_VERSION,
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "generated_at": utc_now(),
        "kind": "snapshot_diff",
        "repository": earlier_repo,
        "earlier": {
            "collected_at": earlier_time,
            "declared_stars": earlier_declared,
            "observed_timestamped_stars": len(earlier_stars),
            "timeline_coverage": round(earlier_coverage, 4),
            "software_version": earlier.get("software_version"),
            "methodology_version": earlier.get("methodology_version"),
        },
        "later": {
            "collected_at": later_time,
            "declared_stars": later_declared,
            "observed_timestamped_stars": len(later_stars),
            "timeline_coverage": round(later_coverage, 4),
            "software_version": later.get("software_version"),
            "methodology_version": later.get("methodology_version"),
        },
        "changes": {
            "declared_star_delta": later_declared - earlier_declared,
            "observed_added": len(added_logins),
            "observed_removed": len(removed_logins),
            "observed_timestamp_changed": len(retimed_logins),
            "observed_retained": len(retained_logins),
        },
        "exact_current_state_comparison": exact,
        "limitations": limitations,
        "attribution_boundary": (
            "Observed changes do not establish whether activity was organic, coordinated, "
            "purchased, unwanted, or caused by the repository owner."
        ),
    }
    local_details = {
        "schema_version": "1.0",
        "repository": earlier_repo,
        "privacy": "Local account-level evidence; do not publish by default.",
        "added": [{"login": login, "starred_at": later_stars[login]} for login in added_logins],
        "removed": [
            {"login": login, "starred_at": earlier_stars[login]} for login in removed_logins
        ],
        "timestamp_changed": [
            {
                "login": login,
                "earlier_starred_at": earlier_stars[login],
                "later_starred_at": later_stars[login],
            }
            for login in retimed_logins
        ],
    }
    return diff, local_details


def render_snapshot_diff(diff: dict[str, Any]) -> str:
    changes = diff["changes"]
    lines = [
        f"# GitHub Metric Audit — Snapshot Diff: {diff['repository']}",
        "",
        f"> Generated {diff['generated_at']} by GitHub Metric Auditor "
        f"{diff['software_version']} (methodology {diff['methodology_version']}).",
        "",
        "## Coverage",
        "",
        "| Snapshot | Collected | Declared Stars | Observed timestamped Stars | Coverage |",
        "|---|---|---:|---:|---:|",
        f"| Earlier | {diff['earlier']['collected_at']} | {diff['earlier']['declared_stars']} | "
        f"{diff['earlier']['observed_timestamped_stars']} | "
        f"{_percent(diff['earlier']['timeline_coverage'])} |",
        f"| Later | {diff['later']['collected_at']} | {diff['later']['declared_stars']} | "
        f"{diff['later']['observed_timestamped_stars']} | "
        f"{_percent(diff['later']['timeline_coverage'])} |",
        "",
        "## Observed changes",
        "",
        "| Change | Count |",
        "|---|---:|",
        f"| Declared Star delta | {changes['declared_star_delta']:+d} |",
        f"| Added identifiers | {changes['observed_added']} |",
        f"| Removed identifiers | {changes['observed_removed']} |",
        f"| Retained identifiers with a changed timestamp | "
        f"{changes['observed_timestamp_changed']} |",
        f"| Retained identifiers | {changes['observed_retained']} |",
        "",
        "Account identifiers are retained only in `changes.local.json`; this report is aggregate.",
        "",
        "## Limitations",
        "",
    ]
    lines.extend(f"- {item}" for item in diff["limitations"])
    lines.extend(
        [
            "",
            "## Attribution boundary",
            "",
            diff["attribution_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def write_snapshot_diff(earlier_path: Path, later_path: Path, output_dir: Path) -> dict[str, Path]:
    earlier, earlier_artifact = load_raw_artifact(earlier_path)
    later, later_artifact = load_raw_artifact(later_path)
    diff, local_details = build_snapshot_diff(earlier, later)
    output_dir.mkdir(parents=True, exist_ok=True)
    diff_path = output_dir / "diff.json"
    local_path = output_dir / "changes.local.json"
    report_path = output_dir / "report.md"
    manifest_path = output_dir / "manifest.json"
    write_json_atomic(diff_path, diff)
    write_json_atomic(local_path, local_details)
    write_text_atomic(report_path, render_snapshot_diff(diff))
    manifest = {
        "schema_version": "1.0",
        "generated_at": utc_now(),
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "kind": "snapshot_diff",
        "repository": diff["repository"],
        "inputs": {
            "earlier_raw_sha256": sha256_file(earlier_artifact),
            "later_raw_sha256": sha256_file(later_artifact),
        },
        "files": {
            "diff.json": {"sha256": sha256_file(diff_path)},
            "changes.local.json": {"sha256": sha256_file(local_path)},
            "report.md": {"sha256": sha256_file(report_path)},
        },
    }
    write_json_atomic(manifest_path, manifest)
    return {
        "diff": diff_path,
        "changes_local": local_path,
        "report": report_path,
        "manifest": manifest_path,
    }


def snapshot_directories(history_dir: Path) -> list[Path]:
    snapshots = []
    if not history_dir.is_dir():
        return snapshots
    for child in history_dir.iterdir():
        if child.is_dir() and not child.name.startswith(".") and (child / "raw.json").is_file():
            snapshots.append(child)
    return sorted(snapshots, key=lambda path: path.name)


def update_history_index(history_dir: Path) -> Path:
    entries = []
    repository: str | None = None
    for snapshot in snapshot_directories(history_dir):
        raw, raw_path = load_raw_artifact(snapshot)
        full_name = str(
            raw.get("repository", {}).get("full_name") or raw.get("repository_input") or ""
        )
        if repository is None:
            repository = full_name
        elif repository.casefold() != full_name.casefold():
            raise ValueError("History directory contains snapshots from different repositories")
        declared = int(raw.get("repository", {}).get("stargazers_count") or 0)
        collected = len(_star_map(raw))
        entries.append(
            {
                "snapshot": snapshot.name,
                "collected_at": _snapshot_time(raw),
                "software_version": raw.get("software_version"),
                "methodology_version": raw.get("methodology_version"),
                "depth": raw.get("collection", {}).get("depth"),
                "declared_stars": declared,
                "observed_timestamped_stars": collected,
                "timeline_coverage": round(min(1.0, collected / declared) if declared else 1.0, 4),
                "raw_sha256": sha256_file(raw_path),
            }
        )
    entries.sort(key=lambda item: (item["collected_at"], item["snapshot"]))
    index = {
        "schema_version": HISTORY_SCHEMA_VERSION,
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "updated_at": utc_now(),
        "repository": repository,
        "snapshots": entries,
    }
    path = history_dir / "history.json"
    write_json_atomic(path, index)
    return path

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
from github_metric_auditor.analysis import analyze_raw
from github_metric_auditor.cli import main
from github_metric_auditor.comparison import (
    build_repository_comparison,
    build_snapshot_diff,
    render_repository_comparison,
    update_history_index,
    write_snapshot_diff,
)
from github_metric_auditor.report import write_artifacts


def _later_snapshot(synthetic_raw: dict) -> dict:
    later = copy.deepcopy(synthetic_raw)
    later["collection"]["completed_at"] = "2026-02-02T00:01:00Z"
    removed = later["star_pages"]["1"].pop(0)
    later["star_pages"]["1"].append(
        {
            "login": "later-added-account",
            "type": "User",
            "starred_at": "2026-02-02T00:00:00Z",
        }
    )
    assert removed["login"] == "baseline-00"
    return later


def test_matched_repository_comparison_is_aggregate(synthetic_raw: dict) -> None:
    first = analyze_raw(synthetic_raw)
    second_raw = copy.deepcopy(synthetic_raw)
    second_raw["repository"]["full_name"] = "fixture/second-repository"
    second_raw["repository"]["html_url"] = "https://github.com/fixture/second-repository"
    second = analyze_raw(second_raw)

    comparison = build_repository_comparison([second, first])

    assert comparison["compatibility"]["comparable"] is True
    assert comparison["compatibility"]["collection_compatible"] is True
    assert comparison["analytical_comparability"]["comparable"] is True
    assert [row["full_name"] for row in comparison["repositories"]] == [
        "fixture/burst-repository",
        "fixture/second-repository",
    ]
    serialized = json.dumps(comparison)
    assert "burst-00" not in serialized
    assert "baseline-00" not in serialized


def test_repository_comparison_labels_zero_star_baseline_invalid(synthetic_raw: dict) -> None:
    first = analyze_raw(synthetic_raw)
    second = copy.deepcopy(first)
    second["repository"]["full_name"] = "fixture/zero-star-repository"
    second["engagement"]["stars"] = 0

    comparison = build_repository_comparison([first, second])

    assert comparison["compatibility"]["collection_compatible"] is True
    assert comparison["analytical_comparability"]["comparable"] is False
    assert "fewer than 10 Stars" in comparison["analytical_comparability"]["reasons"][0]
    report = render_repository_comparison(comparison)
    assert "Analytically comparable: no" in report
    assert "must not be presented as a valid repository baseline" in report


def test_repository_comparison_rejects_severe_star_scale_as_baseline(
    synthetic_raw: dict,
) -> None:
    first = analyze_raw(synthetic_raw)
    second = copy.deepcopy(first)
    second["repository"]["full_name"] = "fixture/large-repository"
    second["engagement"]["stars"] = 600

    comparison = build_repository_comparison([first, second])

    assert comparison["analytical_comparability"]["comparable"] is False
    assert (
        "declared Star counts differ by more than 10x"
        in comparison["analytical_comparability"]["reasons"]
    )


def test_repository_comparison_rejects_mismatched_depth(synthetic_raw: dict) -> None:
    first = analyze_raw(synthetic_raw)
    second = copy.deepcopy(first)
    second["repository"]["full_name"] = "fixture/second-repository"
    second["depth"] = "triage"

    with pytest.raises(ValueError, match="analysis depths differ"):
        build_repository_comparison([first, second])


def test_snapshot_diff_keeps_identifiers_local(synthetic_raw: dict) -> None:
    later = _later_snapshot(synthetic_raw)

    diff, local = build_snapshot_diff(synthetic_raw, later)

    assert diff["changes"]["observed_added"] == 1
    assert diff["changes"]["observed_removed"] == 1
    assert diff["exact_current_state_comparison"] is True
    assert "later-added-account" not in json.dumps(diff)
    assert local["added"][0]["login"] == "later-added-account"
    assert local["removed"][0]["login"] == "baseline-00"


def test_snapshot_diff_artifacts_are_hashed_and_report_is_redacted(
    tmp_path: Path, synthetic_raw: dict
) -> None:
    earlier_dir = tmp_path / "earlier"
    later_dir = tmp_path / "later"
    output_dir = tmp_path / "diff"
    write_artifacts(synthetic_raw, earlier_dir)
    write_artifacts(_later_snapshot(synthetic_raw), later_dir)

    paths = write_snapshot_diff(earlier_dir, later_dir, output_dir)
    report = paths["report"].read_text(encoding="utf-8")
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))

    assert "later-added-account" not in report
    assert "baseline-00" not in report
    assert "state transition" in report
    for name in ("diff.json", "changes.local.json", "report.md"):
        digest = hashlib.sha256((output_dir / name).read_bytes()).hexdigest()
        assert manifest["files"][name]["sha256"] == digest


def test_cli_compare_and_diff(tmp_path: Path, synthetic_raw: dict) -> None:
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    write_artifacts(synthetic_raw, first_dir)
    second_raw = _later_snapshot(synthetic_raw)
    second_raw["repository"]["full_name"] = "fixture/second-repository"
    second_raw["repository"]["html_url"] = "https://github.com/fixture/second-repository"
    write_artifacts(second_raw, second_dir)

    comparison_dir = tmp_path / "comparison"
    assert (
        main(
            [
                "compare",
                str(first_dir),
                str(second_dir),
                "--output-dir",
                str(comparison_dir),
            ]
        )
        == 0
    )
    assert (comparison_dir / "comparison.json").is_file()

    same_repo_later = tmp_path / "same-repo-later"
    write_artifacts(_later_snapshot(synthetic_raw), same_repo_later)
    diff_dir = tmp_path / "cli-diff"
    assert (
        main(
            [
                "diff",
                str(first_dir),
                str(same_repo_later),
                "--output-dir",
                str(diff_dir),
            ]
        )
        == 0
    )
    assert (diff_dir / "changes.local.json").is_file()


def test_history_index_records_versions_and_coverage(tmp_path: Path, synthetic_raw: dict) -> None:
    history = tmp_path / "history"
    write_artifacts(synthetic_raw, history / "20260201T000100000000Z")
    write_artifacts(_later_snapshot(synthetic_raw), history / "20260202T000100000000Z")

    path = update_history_index(history)
    index = json.loads(path.read_text(encoding="utf-8"))

    assert index["repository"] == "fixture/burst-repository"
    assert len(index["snapshots"]) == 2
    assert index["snapshots"][0]["methodology_version"]
    assert index["snapshots"][0]["timeline_coverage"] == 1.0


def test_monitor_appends_snapshots_and_creates_diff(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, synthetic_raw: dict
) -> None:
    calls = 0

    def fake_collect(repository: str, output_dir: Path, **_: object):
        nonlocal calls
        raw = copy.deepcopy(synthetic_raw if calls == 0 else _later_snapshot(synthetic_raw))
        raw["repository"]["full_name"] = repository
        raw["repository_input"] = repository
        calls += 1
        return raw, output_dir / "raw.partial.json"

    monkeypatch.setattr("github_metric_auditor.cli.collect_raw", fake_collect)
    history = tmp_path / "history"
    command = [
        "monitor",
        "fixture/burst-repository",
        "--depth",
        "triage",
        "--history-dir",
        str(history),
    ]

    assert main(command) == 0
    assert main(command) == 0
    snapshots = sorted(path for path in history.iterdir() if path.is_dir())
    assert len(snapshots) == 2
    assert (snapshots[-1] / "diff-from-previous" / "diff.json").is_file()
    assert len(json.loads((history / "history.json").read_text(encoding="utf-8"))["snapshots"]) == 2

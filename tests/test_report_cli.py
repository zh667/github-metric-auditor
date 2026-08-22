from __future__ import annotations

import hashlib
import json
from pathlib import Path

from github_metric_auditor.cli import main
from github_metric_auditor.report import write_artifacts
from github_metric_auditor.utils import write_json_atomic


def test_report_is_aggregate_and_manifest_hashes_match(tmp_path: Path, synthetic_raw: dict) -> None:
    paths = write_artifacts(synthetic_raw, tmp_path)
    report = paths["report"].read_text(encoding="utf-8")
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))

    assert "burst-00" not in report
    assert "baseline-00" not in report
    assert "does not prove" in report
    for name in ("raw.json", "analysis.json", "report.md"):
        digest = hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
        assert manifest["files"][name]["sha256"] == digest


def test_report_redacts_network_account_and_repository_identities(
    tmp_path: Path, synthetic_raw: dict
) -> None:
    selection = [
        {
            "login": "sensitive-account",
            "starred_at": "2026-01-16T00:00:00Z",
            "cohort": "microburst",
        }
    ]
    synthetic_raw["network_sample"] = {
        "selection": selection,
        "results": {
            "sensitive-account": {
                **selection[0],
                "status": "ok",
                "events": [
                    {
                        "repository": "sensitive/other-repository",
                        "starred_at": "2026-01-01T00:00:00Z",
                        "stargazers_count": 123,
                    }
                ],
                "truncated": False,
            }
        },
    }
    synthetic_raw["issue_pages"] = {
        "1": [
            {
                "id": 1,
                "number": 1,
                "created_at": "2026-01-16T00:01:00Z",
                "state": "open",
                "comments": 0,
                "author": {"login": "issue-account-identity", "type": "User"},
                "title_fingerprint": "private-fingerprint-value",
            }
        ]
    }
    synthetic_raw["fork_pages"] = {
        "1": [
            {
                "id": 2,
                "created_at": "2026-01-16T00:02:00Z",
                "pushed_at": "2026-01-15T00:00:00Z",
                "owner": {"login": "fork-account-identity", "type": "User"},
            }
        ]
    }
    synthetic_raw["pull_pages"] = {
        "1": [
            {
                "id": 3,
                "number": 3,
                "created_at": "2026-01-16T00:03:00Z",
                "merged_at": "2026-01-17T00:00:00Z",
                "author": {"login": "pull-account-identity", "type": "User"},
                "author_association": "NONE",
            }
        ]
    }
    synthetic_raw["contributor_pages"] = {
        "1": [
            {
                "login": "contributor-account-identity",
                "type": "User",
                "contributions": 3,
                "anonymous": False,
            }
        ]
    }
    synthetic_raw["repository"]["owner"] = {"login": "fixture", "type": "User"}
    synthetic_raw["community"]["pulls_total"] = 1
    synthetic_raw["community"]["contributors_total"] = 1
    synthetic_raw["collection"]["total_pull_pages"] = 1
    synthetic_raw["collection"]["max_community_pages"] = 100

    paths = write_artifacts(synthetic_raw, tmp_path)
    report = paths["report"].read_text(encoding="utf-8")
    analysis = paths["analysis"].read_text(encoding="utf-8")

    assert "sensitive-account" not in report
    assert "sensitive/other-repository" not in report
    assert "issue-account-identity" not in report
    assert "fork-account-identity" not in report
    assert "pull-account-identity" not in report
    assert "contributor-account-identity" not in report
    assert "private-fingerprint-value" not in report
    assert "sensitive/other-repository" in analysis
    assert "issue-account-identity" not in analysis
    assert "fork-account-identity" not in analysis
    assert "pull-account-identity" not in analysis
    assert "contributor-account-identity" not in analysis


def test_cli_analyzes_saved_fixture(tmp_path: Path, synthetic_raw: dict) -> None:
    source = tmp_path / "fixture.json"
    output = tmp_path / "output"
    write_json_atomic(source, synthetic_raw)

    result = main(["analyze", str(source), "--output-dir", str(output)])

    assert result == 0
    assert (output / "report.md").is_file()
    assert (output / "analysis.json").is_file()
    assert (output / "manifest.json").is_file()


def test_cli_refuses_accidental_overwrite(tmp_path: Path, synthetic_raw: dict) -> None:
    source = tmp_path / "fixture.json"
    output = tmp_path / "output"
    write_json_atomic(source, synthetic_raw)
    assert main(["analyze", str(source), "--output-dir", str(output)]) == 0

    result = main(["analyze", str(source), "--output-dir", str(output)])

    assert result == 1


def test_cli_refuses_in_place_reanalysis_without_restart(
    tmp_path: Path, synthetic_raw: dict
) -> None:
    write_artifacts(synthetic_raw, tmp_path)

    result = main(["analyze", str(tmp_path / "raw.json")])

    assert result == 1

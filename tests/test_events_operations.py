from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from github_metric_auditor.analysis import analyze_raw
from github_metric_auditor.cli import main
from github_metric_auditor.comparison import write_repository_comparison, write_snapshot_diff
from github_metric_auditor.events import attach_external_event_evidence
from github_metric_auditor.github import plan_collection
from github_metric_auditor.operations import verify_manifest
from github_metric_auditor.report import render_markdown, write_artifacts


def _events(repository: str = "fixture/burst-repository") -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "repository": repository,
        "status": "checked",
        "checked_at": "2026-02-01T12:00:00Z",
        "events": [
            {
                "source_type": "launch",
                "published_at": "2026-01-16T00:05:00Z",
                "url": "https://example.test/launch",
                "title": "must not be retained",
                "body": "must not be retained",
            }
        ],
    }


def test_external_events_are_sanitized_and_aligned(synthetic_raw: dict) -> None:
    enriched = attach_external_event_evidence(synthetic_raw, _events())
    analysis = analyze_raw(enriched)
    report = render_markdown(analysis)

    assert enriched["external_event_evidence"]["events"] == [
        {
            "source_type": "launch",
            "published_at": "2026-01-16T00:05:00Z",
            "url": "https://example.test/launch",
        }
    ]
    assert analysis["external_events"]["status"] == "checked_with_events"
    assert analysis["external_events"]["nearby_events"] == 1
    assert analysis["external_events"]["correlations"][0]["relation"] == ("inside_30m_star_window")
    assert "[source](https://example.test/launch)" in report
    assert "must not be retained" not in json.dumps(enriched)
    assert "automatic exoneration" in report


def test_external_event_validation_rejects_wrong_repo_and_insecure_url(
    synthetic_raw: dict,
) -> None:
    with pytest.raises(ValueError, match="different repository"):
        attach_external_event_evidence(synthetic_raw, _events("fixture/other"))

    evidence = _events()
    evidence["events"][0]["url"] = "http://example.test/launch"
    with pytest.raises(ValueError, match="HTTPS"):
        attach_external_event_evidence(synthetic_raw, evidence)


def test_checked_empty_event_set_remains_scoped(synthetic_raw: dict) -> None:
    evidence = _events()
    evidence["events"] = []

    analysis = analyze_raw(attach_external_event_evidence(synthetic_raw, evidence))

    assert analysis["external_events"]["status"] == "checked_no_events"
    assert any("may not be exhaustive" in item for item in analysis["limitations"])


class PlanClient:
    authenticated = True

    def __init__(self, collaborator: bool) -> None:
        self.collaborator = collaborator

    def get_json(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        accept: str = "application/vnd.github+json",
    ) -> tuple[Any, dict[str, str]]:
        del params, accept
        assert endpoint == "/repos/owner/repo"
        return {
            "full_name": "owner/repo",
            "stargazers_count": 131,
            "forks_count": 4,
            "open_issues_count": 9,
            "permissions": {
                "admin": self.collaborator,
                "push": self.collaborator,
                "pull": True,
            },
        }, {}


def test_collection_plan_is_identity_free_and_permission_aware() -> None:
    available = plan_collection(
        "owner/repo",
        depth="standard",
        profile_sample_size=60,
        network_sample_size=40,
        seed=7,
        max_star_pages=10,
        max_community_pages=5,
        client=PlanClient(True),
    )
    restricted = plan_collection(
        "owner/repo",
        depth="standard",
        profile_sample_size=60,
        network_sample_size=40,
        seed=7,
        max_star_pages=10,
        max_community_pages=5,
        client=PlanClient(False),
    )

    assert available["star_timeline_access"] == "likely_available"
    assert available["page_plan"]["stars"] == {"total": 2, "planned": [1, 2]}
    assert available["account_request_ceiling"] == {
        "profiles": 60,
        "network_histories": 80,
        "network_is_conditional_on_a_qualifying_microburst": True,
    }
    assert restricted["star_timeline_access"] == "likely_restricted"
    assert restricted["account_request_ceiling"]["profiles"] == 0
    assert "login" not in json.dumps(available).casefold()


def test_manifest_verification_detects_tampering(tmp_path: Path, synthetic_raw: dict) -> None:
    output = tmp_path / "audit"
    paths = write_artifacts(synthetic_raw, output)

    valid = verify_manifest(output)
    assert valid["valid"] is True
    assert valid["verified_files"] == 3

    paths["report"].write_text("tampered\n", encoding="utf-8")
    invalid = verify_manifest(paths["manifest"])
    assert invalid["valid"] is False
    assert next(item for item in invalid["checks"] if item["file"] == "report.md")["valid"] is False


def test_manifest_verification_supports_comparison_and_diff(
    tmp_path: Path, synthetic_raw: dict
) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    write_artifacts(synthetic_raw, first)
    second_raw = copy.deepcopy(synthetic_raw)
    second_raw["repository"]["full_name"] = "fixture/second-repository"
    write_artifacts(second_raw, second)

    comparison = write_repository_comparison([first, second], tmp_path / "comparison")
    assert verify_manifest(comparison["manifest"])["valid"] is True

    later_raw = copy.deepcopy(synthetic_raw)
    later_raw["collection"]["completed_at"] = "2026-02-02T00:01:00Z"
    later = tmp_path / "later"
    write_artifacts(later_raw, later)
    diff = write_snapshot_diff(first, later, tmp_path / "diff")
    assert verify_manifest(diff["manifest"])["valid"] is True


def test_events_and_verify_cli(tmp_path: Path, synthetic_raw: dict) -> None:
    original = tmp_path / "original"
    write_artifacts(synthetic_raw, original)
    evidence_path = tmp_path / "events.json"
    evidence_path.write_text(json.dumps(_events()), encoding="utf-8")
    enriched = tmp_path / "enriched"

    assert (
        main(
            [
                "events",
                str(original),
                str(evidence_path),
                "--output-dir",
                str(enriched),
            ]
        )
        == 0
    )
    assert main(["verify", str(enriched)]) == 0
    analysis = json.loads((enriched / "analysis.json").read_text(encoding="utf-8"))
    assert analysis["external_events"]["nearby_events"] == 1


def test_plan_cli_prints_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    expected = {"kind": "collection_plan", "repository": "owner/repo"}
    monkeypatch.setattr(
        "github_metric_auditor.cli.plan_collection", lambda *args, **kwargs: expected
    )

    assert main(["plan", "owner/repo", "--depth", "triage"]) == 0
    assert json.loads(capsys.readouterr().out) == expected

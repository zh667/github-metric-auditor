from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from github_metric_auditor.community import analyze_community

FIXTURES = Path(__file__).parent / "fixtures" / "community_cases.json"


def _timestamp(pattern: str, index: int) -> str:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    delta = timedelta(minutes=index * 5) if pattern == "clustered" else timedelta(days=index * 2)
    return (start + delta).isoformat().replace("+00:00", "Z")


def _raw(case: dict) -> dict:
    star_accounts = [f"star-{index:02d}" for index in range(30)]
    issues = []
    for index in range(case.get("collected_issues", 0)):
        overlap = index < case.get("issue_star_overlap", 0)
        issues.append(
            {
                "id": index + 1,
                "number": index + 1,
                "created_at": _timestamp(case.get("issue_timing", "spread"), index),
                "state": "open",
                "comments": 0,
                "author": {
                    "login": star_accounts[index] if overlap else f"issue-{index:02d}",
                    "type": "User",
                },
                "title_fingerprint": (
                    "same-fingerprint"
                    if index < case.get("duplicate_issues", 0)
                    else f"unique-{index}"
                ),
            }
        )

    forks = []
    passive_forks = case.get("passive_forks", 0)
    for index in range(case.get("collected_forks", 0)):
        created = _timestamp(case.get("fork_timing", "spread"), index)
        created_value = datetime.fromisoformat(created.replace("Z", "+00:00"))
        pushed_value = (
            created_value - timedelta(days=1)
            if index < passive_forks
            else created_value + timedelta(days=1)
        )
        overlap = index < case.get("fork_star_overlap", 0)
        forks.append(
            {
                "id": index + 100,
                "created_at": created,
                "pushed_at": pushed_value.isoformat().replace("+00:00", "Z"),
                "owner": {
                    "login": star_accounts[index] if overlap else f"fork-{index:02d}",
                    "type": "User",
                },
            }
        )

    return {
        "repository": {"forks_count": case.get("declared_forks", 0)},
        "community": {"issues_total": case.get("declared_issues", 0)},
        "issue_pages": {"1": issues},
        "fork_pages": {"1": forks},
        "network_sample": {
            "selection": [
                {
                    "login": login,
                    "starred_at": "2026-01-01T00:00:00Z",
                    "cohort": "microburst",
                }
                for login in star_accounts
            ],
            "results": {},
        },
        "collection": {
            "max_community_pages": 100,
            "completed_at": "2026-03-01T00:00:00Z",
        },
    }


@pytest.mark.parametrize(
    "case_name",
    [
        "coordinated_issues",
        "organic_issues",
        "passive_forks_no_overlap",
        "coordinated_forks",
        "low_participation",
        "missing_coverage",
        "holdout",
    ],
)
def test_calibrated_community_cases(case_name: str) -> None:
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    case = cases[case_name]

    result = analyze_community(_raw(case))

    assert result["strength"] == case["expected_strength"]
    assert "star-00" not in json.dumps(result)


def test_old_evidence_without_community_pages_is_not_run() -> None:
    result = analyze_community({"repository": {}, "community": {}, "collection": {}})

    assert result["strength"] == "not_run"
    assert result["coverage"]["issues"]["rate"] is None


def test_cross_cohort_uses_full_detected_microburst_not_network_sample() -> None:
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    raw = _raw(cases["coordinated_issues"])
    raw["network_sample"]["selection"] = raw["network_sample"]["selection"][:1]
    raw["star_pages"] = {
        "1": [
            {
                "login": f"star-{index:02d}",
                "starred_at": f"2026-01-01T00:{index:02d}:00Z",
            }
            for index in range(10)
        ]
    }
    timing = {
        "microbursts": {
            "candidate_days": [
                {
                    "date": "2026-01-01",
                    "primary_count": 10,
                    "primary_share_of_day": 1.0,
                    "qualifies_for_network_sample": True,
                    "windows": {
                        "30": {
                            "start": "2026-01-01T00:00:00Z",
                            "end": "2026-01-01T00:09:00Z",
                        }
                    },
                }
            ]
        }
    }

    result = analyze_community(raw, timing)

    assert result["cross_cohort"]["star_microburst_accounts"] == 10
    assert result["cross_cohort"]["issue_author_overlap"]["count"] == 8

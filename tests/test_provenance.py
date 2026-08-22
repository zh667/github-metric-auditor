from __future__ import annotations

import json

from github_metric_auditor.provenance import analyze_participation_provenance


def _author(login: str, association: str, account_type: str = "User") -> dict:
    return {
        "author": {"login": login, "type": account_type},
        "author_association": association,
    }


def test_participation_provenance_is_aggregate_and_descriptive() -> None:
    raw = {
        "repository": {
            "full_name": "owner/repo",
            "owner": {"login": "repo-maintainer-user", "type": "User"},
        },
        "community": {"issues_total": 7, "pulls_total": 4, "contributors_total": 4},
        "issue_pages": {
            "1": [
                {"number": 1, **_author("repo-maintainer-user", "OWNER")},
                {"number": 2, **_author("member-account", "MEMBER")},
                {"number": 3, **_author("collaborator-account", "COLLABORATOR")},
                {"number": 4, **_author("contributor-account", "CONTRIBUTOR")},
                {"number": 5, **_author("first-time-account", "FIRST_TIME_CONTRIBUTOR")},
                {"number": 6, **_author("external-account", "NONE")},
                {"number": 7, **_author("automation-bot", "NONE", "Bot")},
            ]
        },
        "pull_pages": {
            "1": [
                {
                    "number": 10,
                    "merged_at": "2026-01-02T00:00:00Z",
                    **_author("repo-maintainer-user", "OWNER"),
                },
                {"number": 11, "merged_at": None, **_author("external-account", "NONE")},
                {
                    "number": 12,
                    "merged_at": "2026-01-02T00:00:00Z",
                    **_author("first-time-account", "FIRST_TIMER"),
                },
                {"number": 13, "merged_at": None, **_author("automation-bot", "NONE", "Bot")},
            ]
        },
        "contributor_pages": {
            "1": [
                {
                    "login": "repo-maintainer-user",
                    "type": "User",
                    "contributions": 70,
                    "anonymous": False,
                },
                {
                    "login": "external-account",
                    "type": "User",
                    "contributions": 20,
                    "anonymous": False,
                },
                {
                    "login": "first-time-account",
                    "type": "User",
                    "contributions": 9,
                    "anonymous": False,
                },
                {"login": None, "type": "Anonymous", "contributions": 1, "anonymous": True},
            ]
        },
        "network_sample": {
            "selection": [
                {"login": "external-account", "cohort": "microburst"},
                {"login": "unrelated", "cohort": "microburst"},
            ]
        },
        "collection": {"max_community_pages": 100, "total_pull_pages": 1},
    }

    result = analyze_participation_provenance(raw)

    assert result["strength"] == "descriptive"
    assert result["issues"]["categories"]["owner"]["count"] == 1
    assert result["issues"]["categories"]["member_or_collaborator"]["count"] == 2
    assert result["issues"]["external_community"]["count"] == 3
    assert result["pull_requests"]["merged"]["count"] == 2
    assert result["pull_requests"]["star_microburst_overlap"]["external_authors"] == 1
    assert result["contributors"]["owner_contributions"]["rate"] == 0.7
    assert result["contributors"]["top_three_share"] == 0.99
    serialized = json.dumps(result)
    for login in (
        "repo-maintainer-user",
        "member-account",
        "collaborator-account",
        "external-account",
        "first-time-account",
        "automation-bot",
    ):
        assert login not in serialized


def test_old_evidence_marks_provenance_not_run() -> None:
    result = analyze_participation_provenance({"repository": {}, "community": {}, "collection": {}})

    assert result["strength"] == "not_run"
    assert result["pull_requests"]["coverage"]["rate"] is None

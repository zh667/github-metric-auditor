from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest


def _timestamp(day: int, minute: int = 0) -> str:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return (start + timedelta(days=day, minutes=minute)).isoformat().replace("+00:00", "Z")


@pytest.fixture
def synthetic_raw() -> dict:
    stargazers = []
    for day in range(30):
        stargazers.append(
            {
                "login": f"baseline-{day:02d}",
                "type": "User",
                "starred_at": _timestamp(day, 30),
            }
        )
    for index in range(19):
        stargazers.append(
            {
                "login": f"burst-{index:02d}",
                "type": "User",
                "starred_at": _timestamp(15, index * 5),
            }
        )

    selection = []
    results = {}
    for index in range(15):
        starred_at = _timestamp(15, index * 5)
        selected = {
            "login": f"burst-{index:02d}",
            "starred_at": starred_at,
            "stratum": "burst",
        }
        selection.append(selected)
        results[selected["login"]] = {
            **selected,
            "status": "ok",
            "http_status": 200,
            "profile": {
                "login": selected["login"],
                "type": "User",
                "created_at": _timestamp(14, index),
                "updated_at": _timestamp(15),
                "public_repos": 0,
                "public_gists": 0,
                "followers": 0,
                "following": 0,
                "bio": None,
                "name": None,
                "blog": "",
                "location": None,
            },
        }

    for index in range(15):
        starred_at = _timestamp(index * 2, 30)
        selected = {
            "login": f"baseline-{index * 2:02d}",
            "starred_at": starred_at,
            "stratum": "baseline",
        }
        selection.append(selected)
        results[selected["login"]] = {
            **selected,
            "status": "ok",
            "http_status": 200,
            "profile": {
                "login": selected["login"],
                "type": "User",
                "created_at": "2018-01-01T00:00:00Z",
                "updated_at": "2025-12-01T00:00:00Z",
                "public_repos": 12,
                "public_gists": 2,
                "followers": 8,
                "following": 5,
                "bio": "Synthetic active profile",
                "name": "Fixture",
                "blog": "https://example.invalid",
                "location": "Test data",
            },
        }

    return {
        "schema_version": "1.0",
        "software_version": "0.1.0",
        "methodology_version": "0.1",
        "repository_input": "fixture/burst-repository",
        "repository": {
            "id": 1,
            "full_name": "fixture/burst-repository",
            "html_url": "https://github.com/fixture/burst-repository",
            "description": "Synthetic test fixture",
            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2026-02-01T00:00:00Z",
            "pushed_at": "2026-01-30T00:00:00Z",
            "language": "Python",
            "archived": False,
            "fork": False,
            "stargazers_count": len(stargazers),
            "forks_count": 2,
            "subscribers_count": 1,
            "default_branch": "main",
        },
        "community": {
            "issues_total": 2,
            "pulls_total": 1,
            "contributors_total": 2,
            "issue_endpoint_includes_pull_requests": True,
        },
        "releases": [
            {
                "tag_name": "v0.1.0",
                "name": "Synthetic launch",
                "published_at": _timestamp(14),
                "html_url": "https://example.invalid/release",
                "draft": False,
                "prerelease": False,
            }
        ],
        "star_pages": {"1": stargazers},
        "profile_sample": {"selection": selection, "results": results},
        "collection": {
            "started_at": "2026-02-01T00:00:00Z",
            "completed_at": "2026-02-01T00:01:00Z",
            "checkpointed_at": "2026-02-01T00:01:00Z",
            "depth": "standard",
            "authenticated": True,
            "profile_sample_target": 30,
            "sample_seed": 12345,
            "max_star_pages": 100,
            "star_page_size": 100,
            "total_star_pages": 1,
            "planned_star_pages": [1],
            "completed_star_pages": [1],
            "external_event_attribution": "not_checked",
        },
        "errors": [],
    }

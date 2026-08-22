from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from github_metric_auditor.github import (
    _minimal_profile,
    _planned_pages,
    collect_raw,
    parse_repository,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo", ("owner", "repo")),
        ("https://www.github.com/owner/repo.git", ("owner", "repo")),
    ],
)
def test_parse_repository_accepts_canonical_inputs(value: str, expected: tuple[str, str]) -> None:
    assert parse_repository(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://github.com/owner/repo",
        "https://example.com/owner/repo",
        "https://user:password@github.com/owner/repo",
        "https://github.com:443/owner/repo",
        "https://github.com/owner/repo?token=secret",
        "owner/repo/extra",
        "owner;echo/repo",
    ],
)
def test_parse_repository_rejects_unsafe_inputs(value: str) -> None:
    with pytest.raises(ValueError):
        parse_repository(value)


def test_planned_pages_are_bounded_and_span_the_timeline() -> None:
    pages = _planned_pages(101, 10)

    assert pages[0] == 1
    assert pages[-1] == 101
    assert len(pages) == 10
    assert pages == sorted(set(pages))


def test_minimal_profile_discards_unneeded_text() -> None:
    profile = _minimal_profile(
        {
            "login": "person",
            "name": "Personal name",
            "bio": "Personal biography",
            "location": "Personal location",
            "blog": "https://example.test",
            "created_at": "2020-01-01T00:00:00Z",
            "public_repos": 1,
            "public_gists": 2,
            "followers": 3,
            "following": 4,
        }
    )

    assert profile == {
        "created_at": "2020-01-01T00:00:00Z",
        "public_repos": 1,
        "public_gists": 2,
        "followers": 3,
        "following": 4,
        "has_bio": True,
    }


class FakeClient:
    authenticated = True

    def get_json(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        accept: str = "application/vnd.github+json",
    ) -> tuple[Any, dict[str, str]]:
        if endpoint == "/repos/owner/repo":
            return {
                "id": 99,
                "full_name": "owner/repo",
                "html_url": "https://github.com/owner/repo",
                "created_at": "2020-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "pushed_at": "2026-01-01T00:00:00Z",
                "stargazers_count": 3,
                "forks_count": 1,
                "subscribers_count": 1,
            }, {}
        if endpoint.endswith("/issues"):
            return [], {
                "Link": '<https://api.github.com/repositories/99/issues?page=3>; rel="last"'
            }
        if endpoint.endswith("/pulls"):
            return [], {"Link": '<https://api.github.com/repositories/99/pulls?page=1>; rel="last"'}
        if endpoint.endswith("/contributors"):
            return [{"login": "contributor"}], {}
        if endpoint.endswith("/releases"):
            return [], {}
        if endpoint.endswith("/stargazers"):
            assert accept == "application/vnd.github.star+json"
            return [
                {
                    "starred_at": f"2026-01-0{index + 1}T00:00:00Z",
                    "user": {"login": f"user-{index}", "type": "User"},
                }
                for index in range(3)
            ], {}
        raise AssertionError(f"Unexpected endpoint: {endpoint}")


def test_collection_writes_resumable_sanitized_checkpoint(tmp_path: Path) -> None:
    raw, partial = collect_raw(
        "owner/repo",
        tmp_path,
        depth="triage",
        profile_sample_size=0,
        seed=7,
        max_star_pages=10,
        client=FakeClient(),
    )

    assert partial.is_file()
    assert raw["community"] == {
        "issues_total": 2,
        "pulls_total": 1,
        "contributors_total": 1,
        "issue_endpoint_includes_pull_requests": True,
    }
    serialized = json.dumps(raw).lower()
    assert "authorization" not in serialized
    assert "token" not in serialized


def test_resume_rejects_changed_collection_options(tmp_path: Path) -> None:
    collect_raw(
        "owner/repo",
        tmp_path,
        depth="triage",
        profile_sample_size=0,
        seed=7,
        max_star_pages=10,
        client=FakeClient(),
    )

    with pytest.raises(ValueError, match="different max_star_pages"):
        collect_raw(
            "owner/repo",
            tmp_path,
            depth="triage",
            profile_sample_size=0,
            seed=7,
            max_star_pages=20,
            client=FakeClient(),
        )

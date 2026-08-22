from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from github_metric_auditor.github import (
    APIError,
    RateLimitError,
    _endpoint_count,
    _minimal_contributor,
    _minimal_fork,
    _minimal_issue,
    _minimal_profile,
    _minimal_pull,
    _minimal_star_event,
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
            "type": "User",
            "created_at": "2020-01-01T00:00:00Z",
            "public_repos": 1,
            "public_gists": 2,
            "followers": 3,
            "following": 4,
        }
    )

    assert profile == {
        "type": "User",
        "created_at": "2020-01-01T00:00:00Z",
        "public_repos": 1,
        "public_gists": 2,
        "followers": 3,
        "following": 4,
        "has_bio": True,
    }


def test_minimal_star_event_discards_repository_metadata() -> None:
    event = _minimal_star_event(
        {
            "starred_at": "2026-01-01T00:00:00Z",
            "repo": {
                "full_name": "example/repository",
                "stargazers_count": 42,
                "description": "discarded",
                "owner": {"login": "discarded-owner"},
            },
        }
    )

    assert event == {
        "repository": "example/repository",
        "starred_at": "2026-01-01T00:00:00Z",
        "stargazers_count": 42,
    }


def test_minimal_issue_discards_title_body_and_profile_text() -> None:
    issue = _minimal_issue(
        {
            "id": 1,
            "number": 2,
            "title": "Private-looking reproduction details",
            "body": "Do not retain this body",
            "created_at": "2026-01-01T00:00:00Z",
            "state": "open",
            "comments": 0,
            "user": {"login": "reporter", "type": "User", "bio": "discarded"},
        }
    )

    serialized = json.dumps(issue)
    assert "Private-looking" not in serialized
    assert "Do not retain" not in serialized
    assert "discarded" not in serialized
    assert issue["author"] == {"login": "reporter", "type": "User"}
    assert len(issue["title_fingerprint"]) == 64
    assert issue["body_characters"] == 23


def test_minimal_fork_discards_urls_and_owner_profile_fields() -> None:
    fork = _minimal_fork(
        {
            "id": 1,
            "html_url": "https://example.invalid/discarded",
            "created_at": "2026-01-01T00:00:00Z",
            "pushed_at": "2026-01-02T00:00:00Z",
            "owner": {"login": "forker", "type": "User", "email": "discarded@example.test"},
            "size": 10,
        }
    )

    serialized = json.dumps(fork)
    assert "example.invalid" not in serialized
    assert "discarded@example.test" not in serialized
    assert fork["owner"] == {"login": "forker", "type": "User"}


def test_minimal_pull_discards_title_body_and_repository_refs() -> None:
    pull = _minimal_pull(
        {
            "id": 1,
            "number": 2,
            "title": "Discarded title",
            "body": "Discarded body",
            "created_at": "2026-01-01T00:00:00Z",
            "merged_at": "2026-01-02T00:00:00Z",
            "user": {"login": "author", "type": "User", "email": "discarded@example.test"},
            "author_association": "NONE",
            "head": {"repo": {"full_name": "discarded/private-looking"}},
        }
    )

    serialized = json.dumps(pull)
    assert pull["author"] == {"login": "author", "type": "User"}
    assert pull["merged_at"] == "2026-01-02T00:00:00Z"
    assert "Discarded" not in serialized
    assert "example.test" not in serialized
    assert "private-looking" not in serialized


def test_minimal_contributor_discards_anonymous_identity_fields() -> None:
    contributor = _minimal_contributor(
        {
            "name": "Discarded name",
            "email": "discarded@example.test",
            "contributions": 4,
        }
    )

    assert contributor == {
        "login": None,
        "type": "Anonymous",
        "contributions": 4,
        "anonymous": True,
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
            if "sort" not in (params or {}):
                return [{"id": index} for index in range(3)], {}
            assert (params or {}).get("state") == "all"
            assert (params or {}).get("sort") == "created"
            assert (params or {}).get("direction") == "asc"
            assert (params or {}).get("per_page") == 100
            if (params or {}).get("page") != 1:
                return [], {}
            return [
                {
                    "id": 1,
                    "number": 1,
                    "title": "Sanitized issue",
                    "body": "Sanitized body",
                    "created_at": "2026-01-01T00:00:00Z",
                    "state": "open",
                    "comments": 0,
                    "user": {"login": "reporter", "type": "User"},
                },
                {
                    "id": 2,
                    "number": 2,
                    "title": "Pull request excluded",
                    "pull_request": {"url": "https://api.github.com/pulls/2"},
                },
            ], {}
        if endpoint.endswith("/pulls"):
            if "sort" not in (params or {}):
                return [{"id": 1}], {}
            return [
                {
                    "id": 2,
                    "number": 2,
                    "title": "Discarded pull title",
                    "body": "Discarded pull body",
                    "created_at": "2026-01-02T00:00:00Z",
                    "merged_at": "2026-01-03T00:00:00Z",
                    "user": {"login": "pull-author", "type": "User"},
                    "author_association": "NONE",
                }
            ], {}
        if endpoint.endswith("/contributors"):
            return [
                {
                    "login": "contributor",
                    "type": "User",
                    "contributions": 3,
                    "email": "discarded@example.test",
                }
            ], {}
        if endpoint.endswith("/forks"):
            assert (params or {}).get("sort") == "oldest"
            return [
                {
                    "id": 3,
                    "created_at": "2026-01-01T00:00:00Z",
                    "pushed_at": "2026-01-01T00:00:00Z",
                    "owner": {"login": "forker", "type": "User"},
                }
            ], {}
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


class CursorCountClient:
    authenticated = True

    def get_json(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        accept: str = "application/vnd.github+json",
    ) -> tuple[Any, dict[str, str]]:
        del accept
        if (params or {}).get("after") == "cursor-1":
            return [{"id": index} for index in range(50)], {}
        return [{"id": index} for index in range(100)], {
            "Link": (
                "<https://api.github.com/repositories/99/issues?state=all&per_page=100"
                '&after=cursor-1>; rel="next"'
            )
        }


def test_endpoint_count_follows_cursor_pagination() -> None:
    assert _endpoint_count(CursorCountClient(), "/repositories/99/issues") == 150


def test_endpoint_count_refuses_cursor_pagination_beyond_budget() -> None:
    with pytest.raises(ValueError, match="increase the community-page budget"):
        _endpoint_count(CursorCountClient(), "/repositories/99/issues", maximum_pages=1)


class RestrictedStargazerClient(FakeClient):
    def get_json(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        accept: str = "application/vnd.github+json",
    ) -> tuple[Any, dict[str, str]]:
        if endpoint.endswith("/stargazers"):
            raise APIError(404, endpoint, "Not Found")
        return super().get_json(endpoint, params, accept)


def test_restricted_stargazer_list_keeps_metadata_audit_available(tmp_path: Path) -> None:
    raw, partial = collect_raw(
        "owner/repo",
        tmp_path,
        depth="standard",
        profile_sample_size=60,
        network_sample_size=20,
        seed=7,
        max_star_pages=10,
        client=RestrictedStargazerClient(),
    )

    assert partial.is_file()
    assert raw["collection"]["star_timeline_availability"] == "restricted"
    assert raw["star_pages"] == {}
    assert raw["profile_sample"]["selection"] == []
    assert raw["network_sample"]["selection"] == []
    assert raw["errors"] == [
        {
            "phase": "stargazers",
            "status": 404,
            "meaning": (
                "GitHub restricts Stargazer-list access to repository admins and collaborators; "
                "metadata-only analysis remains available."
            ),
        }
    ]


class FakeNetworkClient:
    authenticated = True

    def __init__(self, fail_after_network: int | None = None) -> None:
        self.fail_after_network = fail_after_network
        self.network_calls: list[str] = []

    def get_json(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        accept: str = "application/vnd.github+json",
    ) -> tuple[Any, dict[str, str]]:
        if endpoint == "/repos/owner/network-repo":
            return {
                "id": 100,
                "full_name": "owner/network-repo",
                "html_url": "https://github.com/owner/network-repo",
                "created_at": "2020-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "pushed_at": "2026-01-01T00:00:00Z",
                "stargazers_count": 50,
                "forks_count": 1,
                "subscribers_count": 1,
            }, {}
        if endpoint.endswith(("/issues", "/pulls", "/contributors", "/releases")):
            return [], {}
        if endpoint.endswith("/forks"):
            return [], {}
        if endpoint.endswith("/stargazers"):
            assert accept == "application/vnd.github.star+json"
            baseline = [
                {
                    "starred_at": f"2026-01-{day + 1:02d}T12:00:00Z",
                    "user": {"login": f"baseline-{day:02d}", "type": "User"},
                }
                for day in range(30)
            ]
            burst = [
                {
                    "starred_at": f"2026-01-16T00:{index:02d}:00Z",
                    "user": {"login": f"burst-{index:02d}", "type": "User"},
                }
                for index in range(20)
            ]
            return baseline + burst, {}
        if endpoint.startswith("/users/") and endpoint.endswith("/starred"):
            self.network_calls.append(endpoint)
            if self.fail_after_network == len(self.network_calls):
                raise RateLimitError(endpoint, "2026-01-02T00:00:00Z", "synthetic limit")
            login = endpoint.split("/")[2]
            return [
                {
                    "starred_at": "2026-01-01T00:00:00Z",
                    "repo": {
                        "full_name": f"fixture/shared-{login}",
                        "stargazers_count": 10,
                    },
                }
            ], {"Link": '<https://api.github.com/user/starred?page=2>; rel="last"'}
        raise AssertionError(f"Unexpected endpoint: {endpoint}")


def test_collection_writes_resumable_sanitized_checkpoint(tmp_path: Path) -> None:
    raw, partial = collect_raw(
        "owner/repo",
        tmp_path,
        depth="triage",
        profile_sample_size=0,
        network_sample_size=0,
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
    assert "bearer " not in serialized
    assert "gho_" not in serialized
    assert "sanitized issue" not in serialized
    assert "sanitized body" not in serialized
    assert len(raw["issue_pages"]["1"]) == 1
    assert len(raw["pull_pages"]["1"]) == 1
    assert len(raw["fork_pages"]["1"]) == 1
    assert len(raw["contributor_pages"]["1"]) == 1
    assert "discarded pull" not in serialized
    assert "discarded@example.test" not in serialized


def test_resume_rejects_changed_collection_options(tmp_path: Path) -> None:
    collect_raw(
        "owner/repo",
        tmp_path,
        depth="triage",
        profile_sample_size=0,
        network_sample_size=0,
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
            network_sample_size=0,
            seed=7,
            max_star_pages=20,
            client=FakeClient(),
        )


def test_network_collection_checkpoints_resumes_and_records_truncation(tmp_path: Path) -> None:
    interrupted = FakeNetworkClient(fail_after_network=5)
    with pytest.raises(RateLimitError):
        collect_raw(
            "owner/network-repo",
            tmp_path,
            depth="standard",
            profile_sample_size=0,
            network_sample_size=20,
            seed=7,
            max_star_pages=10,
            client=interrupted,
        )

    checkpoint = json.loads((tmp_path / "raw.partial.json").read_text(encoding="utf-8"))
    completed_before_resume = set(checkpoint["network_sample"]["results"])
    assert len(completed_before_resume) == 4

    resumed = FakeNetworkClient()
    raw, _ = collect_raw(
        "owner/network-repo",
        tmp_path,
        depth="standard",
        profile_sample_size=0,
        network_sample_size=20,
        seed=7,
        max_star_pages=10,
        client=resumed,
    )

    resumed_logins = {endpoint.split("/")[2] for endpoint in resumed.network_calls}
    assert completed_before_resume.isdisjoint(resumed_logins)
    assert len(raw["network_sample"]["results"]) == 40
    assert all(item["truncated"] for item in raw["network_sample"]["results"].values())

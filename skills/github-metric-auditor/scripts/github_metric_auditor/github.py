from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import time
import unicodedata
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlparse
from urllib.request import Request, urlopen

from . import METHODOLOGY_VERSION, RAW_SCHEMA_VERSION, SOFTWARE_VERSION
from .analysis import detect_bursts, flatten_stargazers, select_profile_sample
from .network import detect_microbursts, select_network_sample
from .utils import read_json, stable_seed, utc_now, write_json_atomic

GITHUB_API = "https://api.github.com"
GITHUB_API_VERSION = "2022-11-28"
REPOSITORY_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")


class APIError(RuntimeError):
    def __init__(self, status: int | None, endpoint: str, message: str) -> None:
        super().__init__(f"GitHub API error for {endpoint}: {message} (status={status})")
        self.status = status
        self.endpoint = endpoint


class RateLimitError(APIError):
    def __init__(self, endpoint: str, reset_at: str | None, message: str) -> None:
        super().__init__(429, endpoint, message)
        self.reset_at = reset_at


def parse_repository(value: str) -> tuple[str, str]:
    candidate = value.strip()
    if candidate.startswith("https://"):
        parsed = urlparse(candidate)
        if parsed.scheme != "https" or parsed.hostname not in {"github.com", "www.github.com"}:
            raise ValueError("Only HTTPS github.com repository URLs are accepted")
        if parsed.query or parsed.fragment or parsed.username or parsed.password or parsed.port:
            raise ValueError(
                "Repository URL must not contain credentials, ports, query, or fragment"
            )
        parts = [part for part in parsed.path.split("/") if part]
    elif "://" not in candidate:
        parts = [part for part in candidate.split("/") if part]
    else:
        raise ValueError("Repository must be owner/repo or an HTTPS github.com URL")

    if len(parts) != 2:
        raise ValueError("Repository must contain exactly owner and repository name")
    owner, repo = parts
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not REPOSITORY_PART.fullmatch(owner) or not REPOSITORY_PART.fullmatch(repo):
        raise ValueError("Repository owner or name contains unsupported characters")
    return owner, repo


def _safe_message(body: bytes, fallback: str) -> str:
    try:
        value = json.loads(body.decode("utf-8", errors="replace"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return fallback
    if isinstance(value, dict) and isinstance(value.get("message"), str):
        return value["message"][:300]
    return fallback


def _reset_at(headers: Any) -> str | None:
    raw = headers.get("X-RateLimit-Reset") if headers else None
    if not raw:
        return None
    try:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(raw)))
    except (TypeError, ValueError, OverflowError):
        return None


def resolve_token() -> str | None:
    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(name, "").strip()
        if value:
            return value

    if not shutil.which("gh"):
        return None
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = subprocess.run(
            ["gh", "auth", "token"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
            shell=False,
            creationflags=creation_flags,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    token = result.stdout.strip()
    return token if result.returncode == 0 and token else None


class GitHubClient:
    def __init__(self, token: str | None = None, timeout: int = 20) -> None:
        self._token = token if token is not None else resolve_token()
        self.timeout = timeout
        self.authenticated = bool(self._token)

    def get_json(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        accept: str = "application/vnd.github+json",
    ) -> tuple[Any, dict[str, str]]:
        if "://" in endpoint or not endpoint.startswith("/"):
            raise ValueError("GitHub API endpoint must be an absolute API path")
        query = urlencode(params or {}, doseq=True)
        url = f"{GITHUB_API}{endpoint}"
        if query:
            url = f"{url}?{query}"

        headers = {
            "Accept": accept,
            "X-GitHub-Api-Version": GITHUB_API_VERSION,
            "User-Agent": f"github-metric-auditor/{SOFTWARE_VERSION}",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        for attempt in range(3):
            request = Request(url, headers=headers, method="GET")
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    body = response.read()
                    response_headers = {key: value for key, value in response.headers.items()}
                    return json.loads(body.decode("utf-8")), response_headers
            except HTTPError as error:
                body = error.read()
                remaining = error.headers.get("X-RateLimit-Remaining")
                if error.code == 429 or (error.code == 403 and remaining == "0"):
                    raise RateLimitError(
                        endpoint,
                        _reset_at(error.headers),
                        _safe_message(body, "rate limit reached"),
                    ) from None
                if error.code >= 500 and attempt < 2:
                    time.sleep(0.5 * (2**attempt))
                    continue
                raise APIError(
                    error.code,
                    endpoint,
                    _safe_message(body, error.reason or "request failed"),
                ) from None
            except URLError as error:
                if attempt < 2:
                    time.sleep(0.5 * (2**attempt))
                    continue
                raise APIError(None, endpoint, f"network request failed: {error.reason}") from None
            except (TimeoutError, json.JSONDecodeError) as error:
                if attempt < 2:
                    time.sleep(0.5 * (2**attempt))
                    continue
                raise APIError(None, endpoint, f"invalid or timed-out response: {error}") from None
        raise APIError(None, endpoint, "request failed after retries")


def _last_page(link_header: str | None) -> int | None:
    if not link_header:
        return None
    for part in link_header.split(","):
        if 'rel="last"' not in part:
            continue
        match = re.search(r"<([^>]+)>", part)
        if not match:
            continue
        values = parse_qs(urlparse(match.group(1)).query).get("page")
        if values:
            try:
                return int(values[0])
            except ValueError:
                return None
    return None


def _related_link(link_header: str | None, relation: str) -> str | None:
    if not link_header:
        return None
    marker = f'rel="{relation}"'
    for part in link_header.split(","):
        if marker not in part:
            continue
        match = re.search(r"<([^>]+)>", part)
        if match:
            return match.group(1)
    return None


def _link_request(url: str) -> tuple[str, dict[str, str]]:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "api.github.com":
        raise ValueError("GitHub pagination link points outside api.github.com")
    params = {key: values[-1] for key, values in parse_qs(parsed.query).items() if values}
    return parsed.path, params


def _endpoint_count(
    client: GitHubClient,
    endpoint: str,
    params: dict[str, Any] | None = None,
    maximum_pages: int = 100,
) -> int:
    request_params = dict(params or {})
    request_params.update({"per_page": 100, "page": 1})
    data, headers = client.get_json(endpoint, request_params)
    if not isinstance(data, list):
        return 0

    last = _last_page(headers.get("Link"))
    if last is not None:
        if last <= 1:
            return len(data)
        last_params = dict(request_params)
        last_params["page"] = last
        last_data, _ = client.get_json(endpoint, last_params)
        if not isinstance(last_data, list):
            raise ValueError(f"Expected a list while counting {endpoint}")
        return (last - 1) * 100 + len(last_data)

    total = len(data)
    next_link = _related_link(headers.get("Link"), "next")
    completed_pages = 1
    seen: set[str] = set()
    while next_link:
        if completed_pages >= maximum_pages:
            raise ValueError(
                f"Could not count {endpoint} within {maximum_pages} cursor pages; increase the "
                "community-page budget"
            )
        if next_link in seen:
            raise ValueError(f"GitHub returned a repeated pagination link for {endpoint}")
        seen.add(next_link)
        next_endpoint, next_params = _link_request(next_link)
        page_data, page_headers = client.get_json(next_endpoint, next_params)
        if not isinstance(page_data, list):
            raise ValueError(f"Expected a list while counting {endpoint}")
        total += len(page_data)
        completed_pages += 1
        next_link = _related_link(page_headers.get("Link"), "next")
    return total


def _planned_pages(total_pages: int, maximum_pages: int) -> list[int]:
    if total_pages <= 0 or maximum_pages <= 0:
        return []
    if total_pages <= maximum_pages:
        return list(range(1, total_pages + 1))
    if maximum_pages == 1:
        return [total_pages]
    pages = {
        round(1 + index * (total_pages - 1) / (maximum_pages - 1)) for index in range(maximum_pages)
    }
    pages.update({1, total_pages})
    return sorted(pages)


def _checkpoint(path: Path, raw: dict[str, Any]) -> None:
    raw["collection"]["checkpointed_at"] = utc_now()
    write_json_atomic(path, raw)


def _initial_raw(
    owner: str,
    repo: str,
    depth: str,
    profile_sample_size: int,
    network_sample_size: int,
    max_community_pages: int,
    seed: int,
    max_star_pages: int,
    authenticated: bool,
) -> dict[str, Any]:
    return {
        "schema_version": RAW_SCHEMA_VERSION,
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "repository_input": f"{owner}/{repo}",
        "repository": {},
        "community": {},
        "releases": [],
        "star_pages": {},
        "issue_pages": {},
        "pull_pages": {},
        "fork_pages": {},
        "contributor_pages": {},
        "profile_sample": {"selection": [], "results": {}},
        "network_sample": {"selection": [], "results": {}},
        "collection": {
            "started_at": utc_now(),
            "completed_at": None,
            "checkpointed_at": None,
            "depth": depth,
            "authenticated": authenticated,
            "profile_sample_target": profile_sample_size,
            "network_sample_target": network_sample_size,
            "network_history_page_size": 100,
            "max_community_pages": max_community_pages,
            "community_page_size": 100,
            "total_issue_pages": None,
            "planned_issue_pages": [],
            "completed_issue_pages": [],
            "total_pull_pages": None,
            "planned_pull_pages": [],
            "completed_pull_pages": [],
            "total_fork_pages": None,
            "planned_fork_pages": [],
            "completed_fork_pages": [],
            "total_contributor_pages": None,
            "planned_contributor_pages": [],
            "completed_contributor_pages": [],
            "sample_seed": seed,
            "max_star_pages": max_star_pages,
            "star_page_size": 100,
            "total_star_pages": None,
            "planned_star_pages": [],
            "completed_star_pages": [],
            "star_timeline_availability": "not_checked",
            "external_event_attribution": "not_checked",
        },
        "errors": [],
    }


def _minimal_repository(value: dict[str, Any]) -> dict[str, Any]:
    fields = (
        "id",
        "full_name",
        "html_url",
        "description",
        "created_at",
        "updated_at",
        "pushed_at",
        "language",
        "archived",
        "fork",
        "stargazers_count",
        "forks_count",
        "subscribers_count",
        "default_branch",
    )
    result = {field: value.get(field) for field in fields}
    owner = value.get("owner") if isinstance(value.get("owner"), dict) else {}
    result["owner"] = {"login": owner.get("login"), "type": owner.get("type")}
    return result


def _minimal_profile(value: dict[str, Any]) -> dict[str, Any]:
    fields = ("type", "created_at", "public_repos", "public_gists", "followers", "following")
    profile = {field: value.get(field) for field in fields}
    profile["has_bio"] = bool(str(value.get("bio") or "").strip())
    return profile


def _minimal_star_event(value: dict[str, Any]) -> dict[str, Any] | None:
    repository = value.get("repo")
    if not isinstance(repository, dict) or not repository.get("full_name"):
        return None
    return {
        "repository": repository.get("full_name"),
        "starred_at": value.get("starred_at"),
        "stargazers_count": repository.get("stargazers_count"),
    }


def _title_descriptor(value: str | None) -> dict[str, Any]:
    title = str(value or "")
    normalized = unicodedata.normalize("NFKC", title).casefold()
    normalized = " ".join(re.sub(r"[^\w]+", " ", normalized).split())
    return {
        "title_fingerprint": hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
        "title_characters": len(title),
        "title_tokens": len(normalized.split()),
    }


def _minimal_issue(value: dict[str, Any]) -> dict[str, Any]:
    user = value.get("user") if isinstance(value.get("user"), dict) else {}
    body = value.get("body")
    return {
        "id": value.get("id"),
        "number": value.get("number"),
        "created_at": value.get("created_at"),
        "updated_at": value.get("updated_at"),
        "closed_at": value.get("closed_at"),
        "state": value.get("state"),
        "comments": value.get("comments"),
        "locked": bool(value.get("locked")),
        "author": {"login": user.get("login"), "type": user.get("type")},
        "author_association": value.get("author_association"),
        "has_body": bool(str(body or "").strip()),
        "body_characters": len(str(body or "")),
        **_title_descriptor(value.get("title")),
    }


def _minimal_pull(value: dict[str, Any]) -> dict[str, Any]:
    user = value.get("user") if isinstance(value.get("user"), dict) else {}
    return {
        "id": value.get("id"),
        "number": value.get("number"),
        "created_at": value.get("created_at"),
        "updated_at": value.get("updated_at"),
        "closed_at": value.get("closed_at"),
        "merged_at": value.get("merged_at"),
        "state": value.get("state"),
        "draft": bool(value.get("draft")),
        "author": {"login": user.get("login"), "type": user.get("type")},
        "author_association": value.get("author_association"),
    }


def _minimal_contributor(value: dict[str, Any]) -> dict[str, Any]:
    login = value.get("login")
    return {
        "login": login,
        "type": value.get("type") if login else "Anonymous",
        "contributions": int(value.get("contributions") or 0),
        "anonymous": not bool(login),
    }


def _minimal_fork(value: dict[str, Any]) -> dict[str, Any]:
    owner = value.get("owner") if isinstance(value.get("owner"), dict) else {}
    return {
        "id": value.get("id"),
        "created_at": value.get("created_at"),
        "updated_at": value.get("updated_at"),
        "pushed_at": value.get("pushed_at"),
        "owner": {"login": owner.get("login"), "type": owner.get("type")},
        "size": value.get("size"),
        "default_branch": value.get("default_branch"),
        "stargazers_count": value.get("stargazers_count"),
        "forks_count": value.get("forks_count"),
        "open_issues_count": value.get("open_issues_count"),
        "archived": bool(value.get("archived")),
        "disabled": bool(value.get("disabled")),
    }


def plan_collection(
    repository: str,
    *,
    depth: str,
    profile_sample_size: int,
    network_sample_size: int,
    seed: int | None,
    max_star_pages: int,
    max_community_pages: int,
    client: GitHubClient | None = None,
) -> dict[str, Any]:
    owner, repo = parse_repository(repository)
    github = client or GitHubClient()
    repository_path = f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}"
    metadata, _ = github.get_json(repository_path)
    if not isinstance(metadata, dict):
        raise ValueError("GitHub repository metadata was not an object")

    declared_stars = int(metadata.get("stargazers_count") or 0)
    forks = int(metadata.get("forks_count") or 0)
    total_star_pages = math.ceil(declared_stars / 100)
    total_fork_pages = math.ceil(forks / 100)
    star_pages = _planned_pages(total_star_pages, max_star_pages)
    fork_pages = _planned_pages(total_fork_pages, max_community_pages)
    permissions = (
        metadata.get("permissions") if isinstance(metadata.get("permissions"), dict) else {}
    )
    collaborator = any(
        bool(permissions.get(name)) for name in ("admin", "maintain", "push", "triage")
    )
    if declared_stars == 0 or collaborator:
        star_access = "likely_available"
    elif permissions:
        star_access = "likely_restricted"
    else:
        star_access = "unknown"

    profiles_max = (
        min(profile_sample_size, declared_stars)
        if depth == "standard" and star_access != "likely_restricted"
        else 0
    )
    network_max = (
        2 * min(network_sample_size, declared_stars)
        if depth == "standard" and star_access != "likely_restricted"
        else 0
    )
    fixed_requests = 1 + 1 + len(star_pages) + len(fork_pages)
    community_count_min = 3
    community_count_max = 3 * max(1, max_community_pages)
    community_collection_max = 3 * max_community_pages
    return {
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "kind": "collection_plan",
        "repository": str(metadata.get("full_name") or f"{owner}/{repo}"),
        "depth": depth,
        "seed": seed if seed is not None else stable_seed(f"{owner}/{repo}".casefold()),
        "public_metrics": {
            "declared_stars": declared_stars,
            "forks": forks,
            "open_issue_like_count": int(metadata.get("open_issues_count") or 0),
        },
        "star_timeline_access": star_access,
        "star_timeline_access_note": (
            "In GitHub's post-July-2026 API, admins/collaborators can list Stargazers. This "
            "preflight infers access from repository permissions and never fetches a Stargazer "
            "identity. The audit records the authoritative result."
        ),
        "page_plan": {
            "stars": {"total": total_star_pages, "planned": star_pages},
            "forks": {"total": total_fork_pages, "planned": fork_pages},
            "issues": {"total": None, "planned_up_to": max_community_pages},
            "pull_requests": {"total": None, "planned_up_to": max_community_pages},
            "contributors": {"total": None, "planned_up_to": max_community_pages},
        },
        "account_request_ceiling": {
            "profiles": profiles_max,
            "network_histories": network_max,
            "network_is_conditional_on_a_qualifying_microburst": True,
        },
        "estimated_audit_request_range": {
            "minimum": fixed_requests + community_count_min + profiles_max,
            "maximum": (
                fixed_requests
                + community_count_max
                + community_collection_max
                + profiles_max
                + network_max
            ),
        },
        "limitations": [
            "Issue, pull-request, and contributor totals require paginated audit requests and are "
            "therefore represented as configured ceilings in this identity-free preflight.",
            "The request maximum assumes every bounded community stream and both conditional "
            "network cohorts are fully requested.",
        ],
    }


def _validate_checkpoint_options(
    raw: dict[str, Any],
    *,
    depth: str,
    profile_sample_size: int,
    network_sample_size: int,
    max_community_pages: int,
    seed: int,
    max_star_pages: int,
) -> None:
    collection = raw.get("collection", {})
    requested = {
        "depth": depth,
        "profile_sample_target": profile_sample_size,
        "network_sample_target": network_sample_size,
        "network_history_page_size": 100,
        "max_community_pages": max_community_pages,
        "community_page_size": 100,
        "sample_seed": seed,
        "max_star_pages": max_star_pages,
    }
    changed = [key for key, value in requested.items() if collection.get(key) != value]
    if changed:
        options = ", ".join(changed)
        raise ValueError(
            f"Existing checkpoint uses different {options}; rerun the original command or use "
            "--restart"
        )


def collect_raw(
    repository_input: str,
    output_dir: Path,
    *,
    depth: str,
    profile_sample_size: int,
    seed: int | None,
    max_star_pages: int,
    network_sample_size: int = 0,
    max_community_pages: int = 100,
    restart: bool = False,
    client: GitHubClient | None = None,
) -> tuple[dict[str, Any], Path]:
    owner, repo = parse_repository(repository_input)
    full_name = f"{owner}/{repo}"
    actual_seed = seed if seed is not None else stable_seed(full_name)
    output_dir.mkdir(parents=True, exist_ok=True)
    partial_path = output_dir / "raw.partial.json"
    if restart and partial_path.exists():
        partial_path.unlink()

    github = client or GitHubClient()
    if partial_path.exists():
        raw = read_json(partial_path)
        if raw.get("repository_input", "").lower() != full_name.lower():
            raise ValueError("Existing checkpoint belongs to a different repository")
        if raw.get("schema_version") != RAW_SCHEMA_VERSION:
            raise ValueError("Existing checkpoint uses an unsupported raw schema version")
        _validate_checkpoint_options(
            raw,
            depth=depth,
            profile_sample_size=profile_sample_size,
            network_sample_size=network_sample_size,
            max_community_pages=max_community_pages,
            seed=actual_seed,
            max_star_pages=max_star_pages,
        )
    else:
        raw = _initial_raw(
            owner,
            repo,
            depth,
            profile_sample_size,
            network_sample_size,
            max_community_pages,
            actual_seed,
            max_star_pages,
            github.authenticated,
        )
        _checkpoint(partial_path, raw)

    owner_path = quote(owner, safe="")
    repo_path = quote(repo, safe="")
    repository_path = f"/repos/{owner_path}/{repo_path}"

    if not raw["repository"]:
        repository_data, _ = github.get_json(repository_path)
        raw["repository"] = _minimal_repository(repository_data)
        declared_stars = int(repository_data.get("stargazers_count") or 0)
        total_pages = math.ceil(declared_stars / 100)
        planned = _planned_pages(total_pages, max_star_pages)
        raw["collection"]["total_star_pages"] = total_pages
        raw["collection"]["planned_star_pages"] = planned
        _checkpoint(partial_path, raw)

    if raw["collection"].get("total_star_pages") == 0:
        raw["collection"]["star_timeline_availability"] = "available"

    if not raw["community"]:
        count_page_budget = max(1, max_community_pages)
        issue_like_total = _endpoint_count(
            github,
            f"{repository_path}/issues",
            {"state": "all"},
            maximum_pages=count_page_budget,
        )
        pulls_total = _endpoint_count(
            github,
            f"{repository_path}/pulls",
            {"state": "all"},
            maximum_pages=count_page_budget,
        )
        contributors_total = _endpoint_count(
            github,
            f"{repository_path}/contributors",
            {"anon": "true"},
            maximum_pages=count_page_budget,
        )
        raw["community"] = {
            "issues_total": max(0, issue_like_total - pulls_total),
            "pulls_total": pulls_total,
            "contributors_total": contributors_total,
            "issue_endpoint_includes_pull_requests": True,
        }
        _checkpoint(partial_path, raw)

    if raw["collection"].get("total_issue_pages") is None:
        issue_like_total = int(raw["community"].get("issues_total") or 0) + int(
            raw["community"].get("pulls_total") or 0
        )
        total_issue_pages = math.ceil(issue_like_total / 100)
        total_pull_pages = math.ceil(int(raw["community"].get("pulls_total") or 0) / 100)
        total_fork_pages = math.ceil(int(raw["repository"].get("forks_count") or 0) / 100)
        total_contributor_pages = math.ceil(
            int(raw["community"].get("contributors_total") or 0) / 100
        )
        raw["collection"]["total_issue_pages"] = total_issue_pages
        raw["collection"]["planned_issue_pages"] = _planned_pages(
            total_issue_pages, max_community_pages
        )
        raw["collection"]["total_pull_pages"] = total_pull_pages
        raw["collection"]["planned_pull_pages"] = _planned_pages(
            total_pull_pages, max_community_pages
        )
        raw["collection"]["total_fork_pages"] = total_fork_pages
        raw["collection"]["planned_fork_pages"] = _planned_pages(
            total_fork_pages, max_community_pages
        )
        raw["collection"]["total_contributor_pages"] = total_contributor_pages
        raw["collection"]["planned_contributor_pages"] = _planned_pages(
            total_contributor_pages, max_community_pages
        )
        _checkpoint(partial_path, raw)

    for page in raw["collection"].get("planned_issue_pages", []):
        page_key = str(page)
        if page_key in raw["issue_pages"]:
            continue
        data, _ = github.get_json(
            f"{repository_path}/issues",
            {"state": "all", "sort": "created", "direction": "asc", "per_page": 100, "page": page},
        )
        raw["issue_pages"][page_key] = [
            _minimal_issue(item)
            for item in data
            if isinstance(item, dict) and "pull_request" not in item
        ]
        raw["collection"]["completed_issue_pages"] = sorted(
            int(value) for value in raw["issue_pages"]
        )
        _checkpoint(partial_path, raw)

    for page in raw["collection"].get("planned_pull_pages", []):
        page_key = str(page)
        if page_key in raw["pull_pages"]:
            continue
        data, _ = github.get_json(
            f"{repository_path}/pulls",
            {"state": "all", "sort": "created", "direction": "asc", "per_page": 100, "page": page},
        )
        raw["pull_pages"][page_key] = [
            _minimal_pull(item) for item in data if isinstance(item, dict)
        ]
        raw["collection"]["completed_pull_pages"] = sorted(
            int(value) for value in raw["pull_pages"]
        )
        _checkpoint(partial_path, raw)

    for page in raw["collection"].get("planned_fork_pages", []):
        page_key = str(page)
        if page_key in raw["fork_pages"]:
            continue
        data, _ = github.get_json(
            f"{repository_path}/forks",
            {"sort": "oldest", "per_page": 100, "page": page},
        )
        raw["fork_pages"][page_key] = [
            _minimal_fork(item) for item in data if isinstance(item, dict)
        ]
        raw["collection"]["completed_fork_pages"] = sorted(
            int(value) for value in raw["fork_pages"]
        )
        _checkpoint(partial_path, raw)

    for page in raw["collection"].get("planned_contributor_pages", []):
        page_key = str(page)
        if page_key in raw["contributor_pages"]:
            continue
        data, _ = github.get_json(
            f"{repository_path}/contributors",
            {"anon": "true", "per_page": 100, "page": page},
        )
        raw["contributor_pages"][page_key] = [
            _minimal_contributor(item) for item in data if isinstance(item, dict)
        ]
        raw["collection"]["completed_contributor_pages"] = sorted(
            int(value) for value in raw["contributor_pages"]
        )
        _checkpoint(partial_path, raw)

    if not raw["releases"]:
        releases, _ = github.get_json(f"{repository_path}/releases", {"per_page": 100, "page": 1})
        raw["releases"] = [
            {
                "tag_name": item.get("tag_name"),
                "name": item.get("name"),
                "published_at": item.get("published_at"),
                "html_url": item.get("html_url"),
                "draft": bool(item.get("draft")),
                "prerelease": bool(item.get("prerelease")),
            }
            for item in releases
            if isinstance(item, dict)
        ]
        _checkpoint(partial_path, raw)

    planned_pages = raw["collection"].get("planned_star_pages", [])
    for page in planned_pages:
        if raw["collection"].get("star_timeline_availability") == "restricted":
            break
        page_key = str(page)
        if page_key in raw["star_pages"]:
            continue
        try:
            data, _ = github.get_json(
                f"{repository_path}/stargazers",
                {"per_page": 100, "page": page},
                accept="application/vnd.github.star+json",
            )
        except APIError as error:
            if error.status != 404:
                raise
            raw["collection"]["star_timeline_availability"] = "restricted"
            raw["errors"].append(
                {
                    "phase": "stargazers",
                    "status": 404,
                    "meaning": (
                        "GitHub restricts Stargazer-list access to repository admins and "
                        "collaborators; metadata-only analysis remains available."
                    ),
                }
            )
            _checkpoint(partial_path, raw)
            break
        raw["collection"]["star_timeline_availability"] = "available"
        raw["star_pages"][page_key] = [
            {
                "login": item.get("user", {}).get("login"),
                "type": item.get("user", {}).get("type"),
                "starred_at": item.get("starred_at"),
            }
            for item in data
            if isinstance(item, dict) and isinstance(item.get("user"), dict)
        ]
        raw["collection"]["completed_star_pages"] = sorted(
            int(value) for value in raw["star_pages"]
        )
        _checkpoint(partial_path, raw)

    if depth == "standard" and profile_sample_size > 0:
        stargazers = flatten_stargazers(raw)
        burst_dates = {item["date"] for item in detect_bursts(stargazers)["bursts"]}
        if not raw["profile_sample"]["selection"]:
            raw["profile_sample"]["selection"] = select_profile_sample(
                stargazers, burst_dates, profile_sample_size, actual_seed
            )
            _checkpoint(partial_path, raw)

        profile_results = raw["profile_sample"]["results"]
        for selection in raw["profile_sample"]["selection"]:
            login = selection["login"]
            if login in profile_results:
                continue
            user_path = quote(login, safe="")
            try:
                profile, _ = github.get_json(f"/users/{user_path}")
            except APIError as error:
                if isinstance(error, RateLimitError):
                    raise
                profile_results[login] = {
                    **selection,
                    "status": "unavailable" if error.status == 404 else "error",
                    "http_status": error.status,
                    "profile": None,
                }
            else:
                profile_results[login] = {
                    **selection,
                    "status": "ok",
                    "http_status": 200,
                    "profile": _minimal_profile(profile),
                }
            _checkpoint(partial_path, raw)

    if depth == "standard" and network_sample_size > 0:
        stargazers = flatten_stargazers(raw)
        burst_dates = {item["date"] for item in detect_bursts(stargazers)["bursts"]}
        microbursts = detect_microbursts(stargazers, burst_dates)
        if not raw["network_sample"]["selection"]:
            raw["network_sample"]["selection"] = select_network_sample(
                stargazers, microbursts, network_sample_size, actual_seed
            )
            _checkpoint(partial_path, raw)

        network_results = raw["network_sample"]["results"]
        for selection in raw["network_sample"]["selection"]:
            login = selection["login"]
            if login in network_results:
                continue
            user_path = quote(login, safe="")
            try:
                events, headers = github.get_json(
                    f"/users/{user_path}/starred",
                    {"per_page": 100, "page": 1},
                    accept="application/vnd.github.star+json",
                )
            except APIError as error:
                if isinstance(error, RateLimitError):
                    raise
                network_results[login] = {
                    **selection,
                    "status": "unavailable" if error.status == 404 else "error",
                    "http_status": error.status,
                    "events": [],
                    "returned_count": 0,
                    "total_pages": None,
                    "truncated": None,
                }
            else:
                total_pages = _last_page(headers.get("Link"))
                if total_pages is None:
                    total_pages = 1 if events else 0
                minimal_events = [
                    minimal
                    for event in events
                    if isinstance(event, dict)
                    and (minimal := _minimal_star_event(event)) is not None
                ]
                network_results[login] = {
                    **selection,
                    "status": "ok",
                    "http_status": 200,
                    "events": minimal_events,
                    "returned_count": len(minimal_events),
                    "total_pages": total_pages,
                    "truncated": total_pages > 1,
                }
            _checkpoint(partial_path, raw)

    raw["collection"]["completed_at"] = utc_now()
    _checkpoint(partial_path, raw)
    return raw, partial_path

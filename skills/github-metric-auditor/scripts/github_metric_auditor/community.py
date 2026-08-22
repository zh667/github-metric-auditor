from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any


def _parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _flatten_pages(raw: dict[str, Any], key: str, identity: str) -> list[dict[str, Any]]:
    seen: set[str] = set()
    rows = []
    for page in sorted(raw.get(key, {}), key=lambda value: int(value)):
        for item in raw[key][page]:
            identifier = str(item.get(identity) or "")
            if not identifier or identifier in seen:
                continue
            seen.add(identifier)
            rows.append(item)
    return rows


def _densest_rows(
    rows: list[dict[str, Any]], timestamp_key: str, width: timedelta
) -> list[dict[str, Any]]:
    timestamped = [
        (timestamp, row)
        for row in rows
        if (timestamp := _parse_timestamp(row.get(timestamp_key))) is not None
    ]
    timestamped.sort(key=lambda item: item[0])
    if not timestamped:
        return []
    left = 0
    best_left = 0
    best_right = 0
    for right, (current, _) in enumerate(timestamped):
        while current - timestamped[left][0] > width:
            left += 1
        if right - left > best_right - best_left:
            best_left, best_right = left, right
    return [row for _, row in timestamped[best_left : best_right + 1]]


def _window_summary(rows: list[dict[str, Any]], timestamp_key: str, hours: int) -> dict[str, Any]:
    selected = _densest_rows(rows, timestamp_key, timedelta(hours=hours))
    timestamps = sorted(
        timestamp
        for row in selected
        if (timestamp := _parse_timestamp(row.get(timestamp_key))) is not None
    )
    return {
        "hours": hours,
        "start": timestamps[0].isoformat().replace("+00:00", "Z") if timestamps else None,
        "end": timestamps[-1].isoformat().replace("+00:00", "Z") if timestamps else None,
        "count": len(selected),
        "share": round(len(selected) / len(rows), 4) if rows else None,
    }


def _rate(count: int, total: int) -> dict[str, Any]:
    return {"count": count, "rate": round(count / total, 4) if total else None}


def _overlap(accounts: set[str], star_accounts: set[str]) -> dict[str, Any]:
    overlap = accounts & star_accounts
    union = accounts | star_accounts
    return {
        "count": len(overlap),
        "community_accounts": len(accounts),
        "star_microburst_accounts": len(star_accounts),
        "share_of_community": round(len(overlap) / len(accounts), 4) if accounts else None,
        "share_of_star_microburst": (
            round(len(overlap) / len(star_accounts), 4) if star_accounts else None
        ),
        "jaccard": round(len(overlap) / len(union), 4) if union else None,
    }


def detected_star_microburst_accounts(
    raw: dict[str, Any], timing: dict[str, Any] | None
) -> set[str]:
    candidates = (timing or {}).get("microbursts", {}).get("candidate_days", [])
    strongest = max(
        (item for item in candidates if item.get("qualifies_for_network_sample")),
        key=lambda item: (
            int(item.get("primary_count") or 0),
            float(item.get("primary_share_of_day") or 0),
            str(item.get("date") or ""),
        ),
        default=None,
    )
    if strongest is not None:
        primary = strongest.get("windows", {}).get("30", {})
        start = _parse_timestamp(primary.get("start"))
        end = _parse_timestamp(primary.get("end"))
        if start is not None and end is not None:
            accounts = set()
            for page in raw.get("star_pages", {}).values():
                for item in page:
                    timestamp = _parse_timestamp(item.get("starred_at"))
                    login = str(item.get("login") or "")
                    if login and timestamp is not None and start <= timestamp <= end:
                        accounts.add(login)
            return accounts
    return {
        str(item.get("login") or "")
        for item in raw.get("network_sample", {}).get("selection", [])
        if item.get("cohort") == "microburst" and item.get("login")
    }


def analyze_community(raw: dict[str, Any], timing: dict[str, Any] | None = None) -> dict[str, Any]:
    collection = raw.get("collection", {})
    requested = "max_community_pages" in collection and collection.get("max_community_pages", 0) > 0
    issues = _flatten_pages(raw, "issue_pages", "number")
    forks = _flatten_pages(raw, "fork_pages", "id")
    declared_issues = int(raw.get("community", {}).get("issues_total") or 0)
    declared_forks = int(raw.get("repository", {}).get("forks_count") or 0)
    issue_coverage = (
        min(1.0, len(issues) / declared_issues) if declared_issues else (1.0 if requested else None)
    )
    fork_coverage = (
        min(1.0, len(forks) / declared_forks) if declared_forks else (1.0 if requested else None)
    )

    issue_authors = {
        str(item.get("author", {}).get("login") or "")
        for item in issues
        if item.get("author", {}).get("login")
    }
    fork_owners = {
        str(item.get("owner", {}).get("login") or "")
        for item in forks
        if item.get("owner", {}).get("login")
    }
    star_accounts = detected_star_microburst_accounts(raw, timing)

    issue_24h_rows = _densest_rows(issues, "created_at", timedelta(hours=24))
    fork_24h_rows = _densest_rows(forks, "created_at", timedelta(hours=24))
    issue_24h_authors = {
        str(item.get("author", {}).get("login") or "")
        for item in issue_24h_rows
        if item.get("author", {}).get("login")
    }
    fork_24h_owners = {
        str(item.get("owner", {}).get("login") or "")
        for item in fork_24h_rows
        if item.get("owner", {}).get("login")
    }

    fingerprint_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for issue in issues:
        fingerprint = str(issue.get("title_fingerprint") or "")
        if fingerprint:
            fingerprint_groups[fingerprint].append(issue)
    duplicate_groups = []
    for group in fingerprint_groups.values():
        if len(group) < 2:
            continue
        authors = {
            str(item.get("author", {}).get("login") or "")
            for item in group
            if item.get("author", {}).get("login")
        }
        duplicate_groups.append({"count": len(group), "unique_authors": len(authors)})
    duplicate_groups.sort(key=lambda item: (-item["count"], -item["unique_authors"]))

    reference = _parse_timestamp(collection.get("completed_at")) or _parse_timestamp(
        collection.get("checkpointed_at")
    )
    zero_response_30d = 0
    if reference is not None:
        for issue in issues:
            created = _parse_timestamp(issue.get("created_at"))
            if (
                created is not None
                and reference - created >= timedelta(days=30)
                and issue.get("state") == "open"
                and int(issue.get("comments") or 0) == 0
            ):
                zero_response_30d += 1

    visible_later_push = 0
    push_timestamp_known = 0
    for fork in forks:
        created = _parse_timestamp(fork.get("created_at"))
        pushed = _parse_timestamp(fork.get("pushed_at"))
        if created is None or pushed is None:
            continue
        push_timestamp_known += 1
        visible_later_push += int(pushed > created + timedelta(minutes=5))

    issue_overlap = _overlap(issue_authors, star_accounts)
    fork_overlap = _overlap(fork_owners, star_accounts)
    issue_24h = _window_summary(issues, "created_at", 24)
    fork_24h = _window_summary(forks, "created_at", 24)
    largest_duplicate = duplicate_groups[0] if duplicate_groups else None
    passive_forks = push_timestamp_known - visible_later_push

    enough_issue_coverage = declared_issues < 8 or (issue_coverage or 0) >= 0.8
    enough_fork_coverage = declared_forks < 8 or (fork_coverage or 0) >= 0.8
    issue_campaign = (
        len(issues) >= 8
        and issue_24h["count"] >= 8
        and (issue_24h["share"] or 0) >= 0.5
        and len(issue_24h_authors) >= 5
        and largest_duplicate is not None
        and largest_duplicate["count"] >= 4
        and largest_duplicate["unique_authors"] >= 3
        and issue_overlap["count"] >= 5
        and (issue_overlap["share_of_community"] or 0) >= 0.25
    )
    fork_campaign = (
        len(forks) >= 8
        and fork_24h["count"] >= 8
        and (fork_24h["share"] or 0) >= 0.5
        and len(fork_24h_owners) >= 8
        and push_timestamp_known >= 8
        and passive_forks / push_timestamp_known >= 0.8
        and fork_overlap["count"] >= 5
        and (fork_overlap["share_of_community"] or 0) >= 0.4
    )

    if not requested:
        strength = "not_run"
        reason = "Issue/Fork page collection was not requested for this evidence artifact."
    elif not enough_issue_coverage or not enough_fork_coverage:
        strength = "insufficient"
        reason = "At least 80% coverage is required for any Issue/Fork stream with 8+ events."
    elif issue_campaign and fork_campaign:
        strength = "strong"
        reason = (
            "Both privacy-safe Issue and Fork campaigns are concentrated and overlap the Star "
            "microburst cohort."
        )
    elif issue_campaign or fork_campaign:
        strength = "moderate"
        reason = (
            f"The {'Issue' if issue_campaign else 'Fork'} cohort is concentrated and overlaps "
            "the Star microburst cohort."
        )
    else:
        strength = "none"
        reason = (
            "No sufficiently covered Issue/Fork pattern meets both concentration and cross-cohort "
            "criteria."
        )

    return {
        "method": "privacy-minimized-issue-fork-consistency",
        "coverage": {
            "issues": {
                "declared": declared_issues,
                "collected": len(issues),
                "rate": round(issue_coverage, 4) if issue_coverage is not None else None,
            },
            "forks": {
                "declared": declared_forks,
                "collected": len(forks),
                "rate": round(fork_coverage, 4) if fork_coverage is not None else None,
            },
        },
        "issues": {
            "unique_authors": len(issue_authors),
            "densest_24h": issue_24h,
            "densest_7d": _window_summary(issues, "created_at", 24 * 7),
            "exact_duplicate_groups": len(duplicate_groups),
            "duplicate_issue_count": sum(item["count"] for item in duplicate_groups),
            "largest_duplicate_group": largest_duplicate,
            "old_open_zero_response_30d": _rate(zero_response_30d, len(issues)),
            "campaign_qualifies": issue_campaign,
        },
        "forks": {
            "unique_owners": len(fork_owners),
            "densest_24h": fork_24h,
            "densest_7d": _window_summary(forks, "created_at", 24 * 7),
            "push_timestamp_known": push_timestamp_known,
            "visible_later_push": _rate(visible_later_push, push_timestamp_known),
            "no_visible_later_push": _rate(passive_forks, push_timestamp_known),
            "campaign_qualifies": fork_campaign,
        },
        "cross_cohort": {
            "star_microburst_accounts": len(star_accounts),
            "issue_author_overlap": issue_overlap,
            "fork_owner_overlap": fork_overlap,
        },
        "strength": strength,
        "reason": reason,
    }

from __future__ import annotations

from collections import Counter
from typing import Any

from .community import detected_star_microburst_accounts

AUTHOR_CATEGORIES = (
    "owner",
    "member_or_collaborator",
    "contributor",
    "first_time",
    "external",
    "bot",
    "unknown",
)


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


def _author_category(item: dict[str, Any]) -> str:
    author = item.get("author") if isinstance(item.get("author"), dict) else {}
    if str(author.get("type") or "").casefold() == "bot":
        return "bot"
    association = str(item.get("author_association") or "").upper()
    if association == "OWNER":
        return "owner"
    if association in {"MEMBER", "COLLABORATOR"}:
        return "member_or_collaborator"
    if association == "CONTRIBUTOR":
        return "contributor"
    if association in {"FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER"}:
        return "first_time"
    if association == "NONE":
        return "external"
    return "unknown"


def _rate(count: int, total: int) -> dict[str, Any]:
    return {"count": count, "rate": round(count / total, 4) if total else None}


def _stream_summary(
    rows: list[dict[str, Any]], star_accounts: set[str], *, include_merge: bool = False
) -> dict[str, Any]:
    categories = Counter(_author_category(row) for row in rows)
    authors_by_category: dict[str, set[str]] = {category: set() for category in AUTHOR_CATEGORIES}
    for row in rows:
        author = row.get("author") if isinstance(row.get("author"), dict) else {}
        login = str(author.get("login") or "")
        if login:
            authors_by_category[_author_category(row)].add(login)

    internal = categories["owner"] + categories["member_or_collaborator"]
    external = categories["contributor"] + categories["first_time"] + categories["external"]
    all_authors = set().union(*authors_by_category.values())
    external_authors = (
        authors_by_category["contributor"]
        | authors_by_category["first_time"]
        | authors_by_category["external"]
    )
    result: dict[str, Any] = {
        "collected": len(rows),
        "unique_authors": len(all_authors),
        "categories": {
            category: {
                **_rate(categories[category], len(rows)),
                "unique_authors": len(authors_by_category[category]),
            }
            for category in AUTHOR_CATEGORIES
        },
        "internal": _rate(internal, len(rows)),
        "external_community": _rate(external, len(rows)),
        "star_microburst_overlap": {
            "all_authors": len(all_authors & star_accounts),
            "external_authors": len(external_authors & star_accounts),
        },
    }
    if include_merge:
        merged = sum(bool(row.get("merged_at")) for row in rows)
        result["merged"] = _rate(merged, len(rows))
        result["draft"] = _rate(sum(bool(row.get("draft")) for row in rows), len(rows))
    return result


def _coverage(declared: int, collected: int, requested: bool) -> dict[str, Any]:
    rate = min(1.0, collected / declared) if declared else (1.0 if requested else None)
    return {
        "declared": declared,
        "collected": collected,
        "rate": round(rate, 4) if rate is not None else None,
    }


def _contributor_summary(raw: dict[str, Any], requested: bool) -> dict[str, Any]:
    contributors = _flatten_pages(raw, "contributor_pages", "login")
    anonymous_rows = []
    for page in raw.get("contributor_pages", {}).values():
        anonymous_rows.extend(item for item in page if item.get("anonymous"))
    rows = contributors + anonymous_rows
    declared = int(raw.get("community", {}).get("contributors_total") or 0)
    total_contributions = sum(int(row.get("contributions") or 0) for row in rows)
    ordered = sorted((int(row.get("contributions") or 0) for row in rows), reverse=True)
    owner = raw.get("repository", {}).get("owner", {})
    owner_login = str(owner.get("login") or "") if owner.get("type") == "User" else ""
    owner_contributions = sum(
        int(row.get("contributions") or 0)
        for row in rows
        if owner_login and str(row.get("login") or "").casefold() == owner_login.casefold()
    )
    return {
        "coverage": _coverage(declared, len(rows), requested),
        "named_contributors": len(contributors),
        "anonymous_contributors": len(anonymous_rows),
        "total_contributions": total_contributions,
        "owner_contributions": _rate(owner_contributions, total_contributions),
        "top_contributor_share": round(ordered[0] / total_contributions, 4)
        if ordered and total_contributions
        else None,
        "top_three_share": round(sum(ordered[:3]) / total_contributions, 4)
        if ordered and total_contributions
        else None,
    }


def analyze_participation_provenance(
    raw: dict[str, Any], timing: dict[str, Any] | None = None
) -> dict[str, Any]:
    collection = raw.get("collection", {})
    requested = "max_community_pages" in collection and collection.get("max_community_pages", 0) > 0
    issues = _flatten_pages(raw, "issue_pages", "number")
    pulls = _flatten_pages(raw, "pull_pages", "number")
    declared_issues = int(raw.get("community", {}).get("issues_total") or 0)
    declared_pulls = int(raw.get("community", {}).get("pulls_total") or 0)
    star_accounts = detected_star_microburst_accounts(raw, timing)

    pull_collection_known = "pull_pages" in raw or "total_pull_pages" in collection
    contributor_collection_known = (
        "contributor_pages" in raw or "total_contributor_pages" in collection
    )
    strength = "descriptive" if requested and pull_collection_known else "not_run"
    return {
        "method": "aggregate-community-participant-provenance",
        "strength": strength,
        "interpretation": (
            "Descriptive context only; maintainer-led or externally led activity is not "
            "independently suspicious."
        ),
        "star_microburst_accounts": len(star_accounts),
        "issues": {
            "coverage": _coverage(declared_issues, len(issues), requested),
            **_stream_summary(issues, star_accounts),
        },
        "pull_requests": {
            "coverage": _coverage(declared_pulls, len(pulls), requested and pull_collection_known),
            **_stream_summary(pulls, star_accounts, include_merge=True),
        },
        "contributors": _contributor_summary(raw, requested and contributor_collection_known),
    }

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from . import METHODOLOGY_VERSION, RAW_SCHEMA_VERSION, SOFTWARE_VERSION

EVENT_SCHEMA_VERSION = "1.0"
SOURCE_TYPES = {
    "article",
    "conference",
    "discussion",
    "launch",
    "release",
    "social",
    "other",
}


def _parse_timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _https_url(value: Any) -> str:
    candidate = str(value or "").strip()
    parsed = urlparse(candidate)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.port
    ):
        raise ValueError("External-event URLs must be ordinary HTTPS URLs")
    return candidate


def validate_external_event_evidence(value: dict[str, Any], repository: str) -> dict[str, Any]:
    if value.get("schema_version") != EVENT_SCHEMA_VERSION:
        raise ValueError(f"External-event schema must be {EVENT_SCHEMA_VERSION}")
    if str(value.get("repository") or "").casefold() != repository.casefold():
        raise ValueError("External-event evidence belongs to a different repository")
    if value.get("status") != "checked":
        raise ValueError("External-event status must be checked")
    checked_at = str(value.get("checked_at") or "")
    if _parse_timestamp(checked_at) is None:
        raise ValueError("External-event checked_at must be an ISO-8601 timestamp")
    events = value.get("events")
    if not isinstance(events, list) or len(events) > 100:
        raise ValueError("External-event events must be a list with at most 100 items")

    sanitized = []
    seen: set[tuple[str, str]] = set()
    for item in events:
        if not isinstance(item, dict):
            raise ValueError("Every external event must be an object")
        source_type = str(item.get("source_type") or "").casefold()
        if source_type not in SOURCE_TYPES:
            raise ValueError(f"Unsupported external-event source_type: {source_type}")
        published_at = str(item.get("published_at") or "")
        if _parse_timestamp(published_at) is None:
            raise ValueError("External-event published_at must be an ISO-8601 timestamp")
        url = _https_url(item.get("url"))
        key = (url, published_at)
        if key in seen:
            raise ValueError("External-event entries must be unique by URL and timestamp")
        seen.add(key)
        sanitized.append({"source_type": source_type, "published_at": published_at, "url": url})
    sanitized.sort(key=lambda item: (item["published_at"], item["url"]))
    return {
        "schema_version": EVENT_SCHEMA_VERSION,
        "repository": repository,
        "status": "checked",
        "checked_at": checked_at,
        "events": sanitized,
    }


def attach_external_event_evidence(raw: dict[str, Any], evidence: dict[str, Any]) -> dict[str, Any]:
    repository = str(
        raw.get("repository", {}).get("full_name") or raw.get("repository_input") or ""
    )
    if not repository:
        raise ValueError("Raw artifact does not identify a repository")
    result = deepcopy(raw)
    result["schema_version"] = RAW_SCHEMA_VERSION
    result["software_version"] = SOFTWARE_VERSION
    result["methodology_version"] = METHODOLOGY_VERSION
    result["external_event_evidence"] = validate_external_event_evidence(evidence, repository)
    result.setdefault("collection", {})["external_event_attribution"] = (
        "checked_with_events" if evidence.get("events") else "checked_no_events"
    )
    return result


def analyze_external_events(raw: dict[str, Any], timing: dict[str, Any]) -> dict[str, Any]:
    evidence = raw.get("external_event_evidence")
    if not isinstance(evidence, dict) or evidence.get("status") != "checked":
        return {
            "status": "not_checked",
            "checked_at": None,
            "submitted_events": 0,
            "nearby_events": 0,
            "correlations": [],
        }

    burst_dates = [str(item.get("date")) for item in timing.get("bursts", [])]
    primary_windows = {}
    for candidate in timing.get("microbursts", {}).get("candidate_days", []):
        window = candidate.get("windows", {}).get("30", {})
        start = _parse_timestamp(window.get("start"))
        end = _parse_timestamp(window.get("end"))
        if start is not None and end is not None:
            primary_windows[str(candidate.get("date"))] = (start, end)

    correlations = []
    nearby = 0
    for event in evidence.get("events", []):
        published = _parse_timestamp(event.get("published_at"))
        assert published is not None
        nearest_date = None
        delta_days = None
        if burst_dates:
            nearest_date = min(
                burst_dates,
                key=lambda value: abs((_parse_timestamp(value).date() - published.date()).days),
            )
            delta_days = (_parse_timestamp(nearest_date).date() - published.date()).days

        relation = "no_detected_burst"
        if nearest_date is not None and delta_days is not None:
            window = primary_windows.get(nearest_date)
            if window and window[0] <= published <= window[1]:
                relation = "inside_30m_star_window"
            elif delta_days == 0:
                relation = "same_day"
            elif 1 <= delta_days <= 7:
                relation = "within_7d_before_burst"
            elif -7 <= delta_days <= -1:
                relation = "within_7d_after_burst"
            else:
                relation = "outside_7d"
        if relation in {
            "inside_30m_star_window",
            "same_day",
            "within_7d_before_burst",
        }:
            nearby += 1
        correlations.append(
            {
                **event,
                "nearest_burst_date": nearest_date,
                "days_before_burst": delta_days,
                "relation": relation,
            }
        )

    return {
        "status": "checked_with_events" if correlations else "checked_no_events",
        "checked_at": evidence.get("checked_at"),
        "submitted_events": len(correlations),
        "nearby_events": nearby,
        "correlations": correlations,
        "interpretation": (
            "A dated match is a plausible alternative explanation, not automatic exoneration or "
            "proof of causation."
        ),
    }

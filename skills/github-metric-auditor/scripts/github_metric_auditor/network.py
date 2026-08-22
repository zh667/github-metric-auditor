from __future__ import annotations

import math
import random
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

WINDOW_MINUTES = (1, 5, 10, 30, 60)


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


def _timestamped_unique(stargazers: list[dict[str, str]]) -> list[dict[str, Any]]:
    unique: dict[str, dict[str, Any]] = {}
    for entry in stargazers:
        login = str(entry.get("login") or "")
        timestamp = _parse_timestamp(entry.get("starred_at"))
        if login and timestamp is not None:
            unique.setdefault(login, {**entry, "timestamp": timestamp})
    return sorted(unique.values(), key=lambda item: (item["timestamp"], item["login"]))


def densest_window(entries: list[dict[str, Any]], minutes: int) -> dict[str, Any]:
    if not entries:
        return {"minutes": minutes, "start": None, "end": None, "count": 0}
    ordered = sorted(entries, key=lambda item: (item["timestamp"], item.get("login", "")))
    left = 0
    best_left = 0
    best_right = 0
    width = timedelta(minutes=minutes)
    for right, current in enumerate(ordered):
        while current["timestamp"] - ordered[left]["timestamp"] > width:
            left += 1
        if right - left > best_right - best_left:
            best_left, best_right = left, right
    return {
        "minutes": minutes,
        "start": ordered[best_left]["timestamp"].isoformat().replace("+00:00", "Z"),
        "end": ordered[best_right]["timestamp"].isoformat().replace("+00:00", "Z"),
        "count": best_right - best_left + 1,
    }


def detect_microbursts(stargazers: list[dict[str, str]], burst_dates: set[str]) -> dict[str, Any]:
    timestamped = _timestamped_unique(stargazers)
    by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in timestamped:
        day = entry["timestamp"].date().isoformat()
        if day in burst_dates:
            by_day[day].append(entry)

    candidates: list[dict[str, Any]] = []
    for day in sorted(by_day):
        rows = by_day[day]
        windows = {str(minutes): densest_window(rows, minutes) for minutes in WINDOW_MINUTES}
        primary = windows["30"]
        share_of_day = primary["count"] / len(rows)
        qualifies = primary["count"] >= 8 and share_of_day >= 0.25
        candidates.append(
            {
                "date": day,
                "day_count": len(rows),
                "windows": windows,
                "primary_window_minutes": 30,
                "primary_count": primary["count"],
                "primary_share_of_day": round(share_of_day, 4),
                "primary_share_of_all": round(primary["count"] / len(timestamped), 4),
                "qualifies_for_network_sample": qualifies,
            }
        )

    strongest = max(
        (item for item in candidates if item["qualifies_for_network_sample"]),
        key=lambda item: (item["primary_count"], item["primary_share_of_day"], item["date"]),
        default=None,
    )
    return {
        "window_minutes": list(WINDOW_MINUTES),
        "candidate_days": candidates,
        "strongest_candidate_date": strongest["date"] if strongest else None,
    }


def _time_stratified_sample(
    items: list[dict[str, Any]], target: int, rng: random.Random
) -> list[dict[str, Any]]:
    if target <= 0 or not items:
        return []
    ordered = sorted(items, key=lambda item: (item["timestamp"], item["login"]))
    target = min(target, len(ordered))
    bins = min(5, target, len(ordered))
    selected: list[dict[str, Any]] = []
    remaining = target
    for index in range(bins):
        start = math.floor(index * len(ordered) / bins)
        end = math.floor((index + 1) * len(ordered) / bins)
        bucket = ordered[start:end]
        take = min(len(bucket), math.ceil(remaining / (bins - index)))
        selected.extend(rng.sample(bucket, take))
        remaining -= take
    return selected


def select_network_sample(
    stargazers: list[dict[str, str]],
    microbursts: dict[str, Any],
    target: int,
    seed: int,
) -> list[dict[str, str]]:
    candidates = microbursts.get("candidate_days", [])
    strongest = max(
        (item for item in candidates if item.get("qualifies_for_network_sample")),
        key=lambda item: (
            int(item.get("primary_count") or 0),
            float(item.get("primary_share_of_day") or 0),
            str(item.get("date") or ""),
        ),
        default=None,
    )
    if target <= 0 or strongest is None:
        return []

    primary = strongest["windows"]["30"]
    start = _parse_timestamp(primary.get("start"))
    end = _parse_timestamp(primary.get("end"))
    if start is None or end is None:
        return []

    timestamped = _timestamped_unique(stargazers)
    target_candidates = [item for item in timestamped if start <= item["timestamp"] <= end]
    rng = random.Random(seed ^ 0x4E455457)
    sample_size = min(target, len(target_candidates))
    if len(target_candidates) > sample_size:
        target_rows = rng.sample(target_candidates, sample_size)
    else:
        target_rows = target_candidates

    excluded_intervals = []
    for candidate in candidates:
        if not candidate.get("qualifies_for_network_sample"):
            continue
        window = candidate.get("windows", {}).get("30", {})
        interval_start = _parse_timestamp(window.get("start"))
        interval_end = _parse_timestamp(window.get("end"))
        if interval_start is not None and interval_end is not None:
            excluded_intervals.append((interval_start, interval_end))
    baseline_candidates = [
        item
        for item in timestamped
        if not any(begin <= item["timestamp"] <= finish for begin, finish in excluded_intervals)
    ]
    baseline_rows = _time_stratified_sample(baseline_candidates, sample_size, rng)

    result = [
        {
            "login": item["login"],
            "starred_at": item["starred_at"],
            "cohort": "microburst",
        }
        for item in target_rows
    ]
    result.extend(
        {
            "login": item["login"],
            "starred_at": item["starred_at"],
            "cohort": "baseline",
        }
        for item in baseline_rows
    )
    result.sort(key=lambda item: (item["cohort"], item["starred_at"], item["login"]))
    return result


def _max_synchronized_count(timestamps: list[datetime], minutes: int = 30) -> int:
    if not timestamps:
        return 0
    ordered = sorted(timestamps)
    left = 0
    maximum = 1
    width = timedelta(minutes=minutes)
    for right, current in enumerate(ordered):
        while current - ordered[left] > width:
            left += 1
        maximum = max(maximum, right - left + 1)
    return maximum


def analyze_network(raw: dict[str, Any], target_repository: str | None) -> dict[str, Any]:
    network = raw.get("network_sample") or {}
    selection = network.get("selection") or []
    results = network.get("results") or {}
    requested = {
        cohort: sum(1 for item in selection if item.get("cohort") == cohort)
        for cohort in ("microburst", "baseline")
    }
    completed_accounts: dict[str, set[str]] = {"microburst": set(), "baseline": set()}
    truncated = {"microburst": 0, "baseline": 0}
    repositories: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "microburst_accounts": set(),
            "baseline_accounts": set(),
            "microburst_timestamps": [],
            "baseline_timestamps": [],
            "stars": [],
        }
    )

    for login, result in results.items():
        cohort = result.get("cohort")
        if cohort not in completed_accounts or result.get("status") != "ok":
            continue
        completed_accounts[cohort].add(login)
        truncated[cohort] += int(bool(result.get("truncated")))
        seen_repositories: set[str] = set()
        for event in result.get("events") or []:
            full_name = str(event.get("repository") or "")
            if not full_name or full_name.lower() == str(target_repository or "").lower():
                continue
            timestamp = _parse_timestamp(event.get("starred_at"))
            if timestamp is None or full_name in seen_repositories:
                continue
            seen_repositories.add(full_name)
            repositories[full_name][f"{cohort}_accounts"].add(login)
            repositories[full_name][f"{cohort}_timestamps"].append(timestamp)
            stars = event.get("stargazers_count")
            if isinstance(stars, int) and stars >= 0:
                repositories[full_name]["stars"].append(stars)

    completed = {cohort: len(logins) for cohort, logins in completed_accounts.items()}
    coverage = {
        cohort: round(completed[cohort] / requested[cohort], 4) if requested[cohort] else None
        for cohort in requested
    }
    enough_coverage = (
        completed["microburst"] >= 20
        and completed["baseline"] >= 20
        and (coverage["microburst"] or 0) >= 0.8
        and (coverage["baseline"] or 0) >= 0.8
    )

    rows = []
    for full_name, values in repositories.items():
        target_count = len(values["microburst_accounts"])
        baseline_count = len(values["baseline_accounts"])
        target_share = target_count / completed["microburst"] if completed["microburst"] else 0.0
        baseline_share = baseline_count / completed["baseline"] if completed["baseline"] else 0.0
        target_sync = _max_synchronized_count(values["microburst_timestamps"])
        baseline_sync = _max_synchronized_count(values["baseline_timestamps"])
        target_sync_share = (
            target_sync / completed["microburst"] if completed["microburst"] else 0.0
        )
        baseline_sync_share = (
            baseline_sync / completed["baseline"] if completed["baseline"] else 0.0
        )
        qualifies = (
            enough_coverage
            and target_count >= max(8, math.ceil(0.25 * completed["microburst"]))
            and target_share - baseline_share >= 0.2
            and target_sync >= max(5, math.ceil(0.15 * completed["microburst"]))
            and target_sync_share - baseline_sync_share >= 0.1
        )
        rows.append(
            {
                "repository": full_name,
                "current_stars": (
                    int(statistics.median(values["stars"])) if values["stars"] else None
                ),
                "microburst_accounts": target_count,
                "microburst_share": round(target_share, 4),
                "baseline_accounts": baseline_count,
                "baseline_share": round(baseline_share, 4),
                "overlap_excess": round(target_share - baseline_share, 4),
                "microburst_max_30m": target_sync,
                "microburst_sync_share": round(target_sync_share, 4),
                "baseline_max_30m": baseline_sync,
                "baseline_sync_share": round(baseline_sync_share, 4),
                "synchrony_excess": round(target_sync_share - baseline_sync_share, 4),
                "qualifies": qualifies,
            }
        )
    rows.sort(
        key=lambda item: (
            not item["qualifies"],
            -item["microburst_accounts"],
            -item["microburst_max_30m"],
            item["repository"].lower(),
        )
    )
    qualifying_count = sum(1 for item in rows if item["qualifies"])
    if not selection:
        strength = "not_run"
        reason = "Network sampling was not requested or no qualifying microburst was available."
    elif not enough_coverage:
        strength = "insufficient"
        reason = "Both cohorts require at least 20 completed accounts and 80% request coverage."
    elif qualifying_count >= 3:
        strength = "strong"
        reason = (
            f"{qualifying_count} repositories exceed both background-adjusted overlap and "
            "30-minute synchrony thresholds."
        )
    elif qualifying_count:
        strength = "moderate"
        reason = (
            f"{qualifying_count} repository exceeds both background-adjusted overlap and "
            "30-minute synchrony thresholds."
        )
    else:
        strength = "none"
        reason = "No repository exceeds both background-adjusted overlap and synchrony thresholds."

    return {
        "method": "microburst-cohort-vs-time-stratified-baseline",
        "history_scope": "most-recent-first-page-per-selected-account",
        "requested": requested,
        "completed": completed,
        "completion_rate": coverage,
        "truncated_accounts": truncated,
        "repository_count_observed": len(rows),
        "qualifying_repository_count": qualifying_count,
        "strength": strength,
        "reason": reason,
        "repositories": rows[:100],
    }

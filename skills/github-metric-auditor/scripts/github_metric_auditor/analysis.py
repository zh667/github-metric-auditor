from __future__ import annotations

import math
import random
import statistics
from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from typing import Any

from . import ANALYSIS_SCHEMA_VERSION, METHODOLOGY_VERSION, SOFTWARE_VERSION
from .community import analyze_community
from .events import analyze_external_events
from .network import analyze_network, detect_microbursts
from .provenance import analyze_participation_provenance
from .utils import utc_now


def parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def flatten_stargazers(raw: dict[str, Any]) -> list[dict[str, str]]:
    seen: set[tuple[str, str]] = set()
    stargazers: list[dict[str, str]] = []
    pages = raw.get("star_pages", {})
    for page in sorted(pages, key=lambda value: int(value)):
        for entry in pages[page]:
            login = str(entry.get("login") or "")
            starred_at = str(entry.get("starred_at") or "")
            if not login or not starred_at or parse_timestamp(starred_at) is None:
                continue
            key = (login, starred_at)
            if key in seen:
                continue
            seen.add(key)
            stargazers.append(
                {
                    "login": login,
                    "starred_at": starred_at,
                    "type": str(entry.get("type") or "User"),
                }
            )
    stargazers.sort(key=lambda item: item["starred_at"])
    return stargazers


def _days_inclusive(start: date, end: date) -> Iterable[date]:
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def detect_bursts(stargazers: list[dict[str, str]]) -> dict[str, Any]:
    timestamps = [parse_timestamp(entry.get("starred_at")) for entry in stargazers]
    timestamps = [value for value in timestamps if value is not None]
    if not timestamps:
        return {
            "daily_counts": [],
            "baseline_median": 0.0,
            "median_absolute_deviation": 0.0,
            "threshold": None,
            "bursts": [],
            "burst_star_count": 0,
            "burst_share": 0.0,
        }

    counts = Counter(value.date() for value in timestamps)
    first_day = min(counts)
    last_day = max(counts)
    series = [(day, counts.get(day, 0)) for day in _days_inclusive(first_day, last_day)]
    values = [count for _, count in series]
    median_count = float(statistics.median(values))
    mad = float(statistics.median(abs(value - median_count) for value in values))
    robust_sigma = 1.4826 * mad
    threshold = max(
        5,
        math.ceil(median_count + 6 * max(1.0, robust_sigma)),
        math.ceil(max(1.0, median_count) * 5),
    )

    bursts: list[dict[str, Any]] = []
    burst_count = 0
    for day, count in series:
        if count < threshold:
            continue
        day_timestamps = sorted(value for value in timestamps if value.date() == day)
        gaps = [
            (day_timestamps[index] - day_timestamps[index - 1]).total_seconds()
            for index in range(1, len(day_timestamps))
        ]
        interval_cv: float | None = None
        if len(gaps) >= 3 and statistics.mean(gaps) > 0:
            interval_cv = statistics.pstdev(gaps) / statistics.mean(gaps)
        bursts.append(
            {
                "date": day.isoformat(),
                "count": count,
                "ratio_to_median": round(count / max(1.0, median_count), 2),
                "interval_cv": round(interval_cv, 4) if interval_cv is not None else None,
            }
        )
        burst_count += count

    return {
        "daily_counts": [{"date": day.isoformat(), "count": count} for day, count in series],
        "baseline_median": round(median_count, 3),
        "median_absolute_deviation": round(mad, 3),
        "threshold": threshold,
        "bursts": bursts,
        "burst_star_count": burst_count,
        "burst_share": round(burst_count / len(timestamps), 4),
    }


def _time_stratified_sample(
    items: list[dict[str, str]], target: int, rng: random.Random
) -> list[dict[str, str]]:
    if target <= 0 or not items:
        return []
    ordered = sorted(items, key=lambda item: item["starred_at"])
    target = min(target, len(ordered))
    bins = min(5, target, len(ordered))
    selected: list[dict[str, str]] = []
    remaining_target = target
    for index in range(bins):
        start = math.floor(index * len(ordered) / bins)
        end = math.floor((index + 1) * len(ordered) / bins)
        bucket = ordered[start:end]
        buckets_left = bins - index
        take = min(len(bucket), math.ceil(remaining_target / buckets_left))
        selected.extend(rng.sample(bucket, take))
        remaining_target -= take
    return selected


def select_profile_sample(
    stargazers: list[dict[str, str]],
    burst_dates: set[str],
    target: int,
    seed: int,
) -> list[dict[str, str]]:
    unique: dict[str, dict[str, str]] = {}
    for entry in stargazers:
        unique.setdefault(entry["login"], entry)
    candidates = list(unique.values())
    target = min(max(0, target), len(candidates))
    if target == 0:
        return []

    rng = random.Random(seed)
    burst = [entry for entry in candidates if entry["starred_at"][:10] in burst_dates]
    baseline = [entry for entry in candidates if entry["starred_at"][:10] not in burst_dates]

    selected: list[dict[str, str]] = []
    if burst and baseline:
        burst_target = min(len(burst), max(1, target // 2))
        selected.extend(rng.sample(burst, burst_target))
        selected.extend(_time_stratified_sample(baseline, target - burst_target, rng))
    else:
        selected.extend(_time_stratified_sample(candidates, target, rng))

    selected_logins = {entry["login"] for entry in selected}
    if len(selected) < target:
        remaining = [entry for entry in candidates if entry["login"] not in selected_logins]
        selected.extend(_time_stratified_sample(remaining, target - len(selected), rng))

    result = []
    for entry in selected[:target]:
        result.append(
            {
                "login": entry["login"],
                "starred_at": entry["starred_at"],
                "stratum": "burst" if entry["starred_at"][:10] in burst_dates else "baseline",
            }
        )
    result.sort(key=lambda item: (item["stratum"], item["starred_at"], item["login"]))
    return result


def wilson_interval(successes: int, total: int, z: float = 1.96) -> list[float] | None:
    if total <= 0:
        return None
    proportion = successes / total
    denominator = 1 + (z * z / total)
    center = (proportion + z * z / (2 * total)) / denominator
    margin = (
        z * math.sqrt((proportion * (1 - proportion) + z * z / (4 * total)) / total) / denominator
    )
    return [round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4)]


def _metric(successes: int, total: int) -> dict[str, Any]:
    return {
        "count": successes,
        "rate": round(successes / total, 4) if total else None,
        "wilson95": wilson_interval(successes, total),
    }


def _maximum_creation_cluster(created: list[datetime]) -> dict[str, Any] | None:
    if not created:
        return None
    ordered = sorted(created)
    left = 0
    best_left = 0
    best_right = 0
    for right, current in enumerate(ordered):
        while current - ordered[left] > timedelta(days=14):
            left += 1
        if right - left > best_right - best_left:
            best_left, best_right = left, right
    count = best_right - best_left + 1
    return {
        "count": count,
        "share": round(count / len(ordered), 4),
        "start": ordered[best_left].date().isoformat(),
        "end": ordered[best_right].date().isoformat(),
        "known_creation_dates": len(ordered),
    }


def _numeric_distribution(values: list[int]) -> dict[str, Any]:
    if not values:
        return {
            "known": 0,
            "minimum": None,
            "p25": None,
            "median": None,
            "p75": None,
            "maximum": None,
        }
    ordered = sorted(values)

    def percentile(fraction: float) -> float:
        position = (len(ordered) - 1) * fraction
        lower = math.floor(position)
        upper = math.ceil(position)
        if lower == upper:
            return float(ordered[lower])
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)

    return {
        "known": len(ordered),
        "minimum": ordered[0],
        "p25": round(percentile(0.25), 1),
        "median": round(percentile(0.5), 1),
        "p75": round(percentile(0.75), 1),
        "maximum": ordered[-1],
    }


def _profile_sampling_summary(raw: dict[str, Any]) -> dict[str, Any]:
    sample = raw.get("profile_sample", {})
    selection = sample.get("selection", [])
    results = sample.get("results", {})
    strata: dict[str, dict[str, int | float | None]] = {}
    for stratum in ("burst", "baseline"):
        selected = sum(item.get("stratum") == stratum for item in selection)
        completed = sum(
            entry.get("stratum") == stratum and entry.get("status") == "ok"
            for entry in results.values()
        )
        strata[stratum] = {
            "selected": selected,
            "completed": completed,
            "completion_rate": round(completed / selected, 4) if selected else None,
        }
    return {
        "method": "seeded-burst-and-time-stratified",
        "seed": raw.get("collection", {}).get("sample_seed"),
        "target": int(raw.get("collection", {}).get("profile_sample_target") or 0),
        "selected": len(selection),
        "strata": strata,
    }


def _profile_rows(raw: dict[str, Any], stratum: str | None = None) -> list[dict[str, Any]]:
    rows = []
    results = raw.get("profile_sample", {}).get("results", {})
    for entry in results.values():
        if entry.get("status") != "ok" or not isinstance(entry.get("profile"), dict):
            continue
        if stratum is not None and entry.get("stratum") != stratum:
            continue
        rows.append(entry)
    return rows


def summarize_profiles(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    same_day = 0
    new_7d = 0
    new_30d = 0
    zero_repos = 0
    zero_followers = 0
    zero_following = 0
    low_activity = 0
    ghost = 0
    ages: list[int] = []
    repository_counts: list[int] = []
    follower_counts: list[int] = []
    created_dates: list[datetime] = []
    account_types: Counter[str] = Counter()

    for entry in rows:
        profile = entry["profile"]
        raw_type = str(profile.get("type") or "unknown").casefold()
        account_type = {
            "user": "user",
            "bot": "bot",
            "organization": "organization",
        }.get(raw_type, "unknown")
        account_types[account_type] += 1
        created = parse_timestamp(profile.get("created_at"))
        starred = parse_timestamp(entry.get("starred_at"))
        if created is not None:
            created_dates.append(created)
        if created is not None and starred is not None:
            age = max(0, (starred - created).days)
            ages.append(age)
            same_day += int(age == 0)
            new_7d += int(age <= 7)
            new_30d += int(age <= 30)

        repos = int(profile.get("public_repos") or 0)
        followers = int(profile.get("followers") or 0)
        following = int(profile.get("following") or 0)
        gists = int(profile.get("public_gists") or 0)
        has_bio = bool(profile.get("has_bio", bool(str(profile.get("bio") or "").strip())))
        repository_counts.append(repos)
        follower_counts.append(followers)
        zero_repos += int(repos == 0)
        zero_followers += int(followers == 0)
        zero_following += int(following == 0)
        is_low_activity = repos == 0 and following == 0 and gists == 0
        low_activity += int(is_low_activity)
        ghost += int(is_low_activity and followers == 0 and not has_bio)

    age_total = len(ages)
    return {
        "sample_size": total,
        "account_types": {
            account_type: _metric(account_types[account_type], total)
            for account_type in ("user", "bot", "organization", "unknown")
        },
        "account_age_known": age_total,
        "median_account_age_days": round(statistics.median(ages), 1) if ages else None,
        "account_age_days": _numeric_distribution(ages),
        "public_repositories": _numeric_distribution(repository_counts),
        "followers": _numeric_distribution(follower_counts),
        "same_day_accounts": _metric(same_day, age_total),
        "new_accounts_7d": _metric(new_7d, age_total),
        "new_accounts_30d": _metric(new_30d, age_total),
        "zero_public_repos": _metric(zero_repos, total),
        "zero_followers": _metric(zero_followers, total),
        "zero_following": _metric(zero_following, total),
        "low_activity_accounts": _metric(low_activity, total),
        "ghost_accounts": _metric(ghost, total),
        "maximum_14d_creation_cluster": _maximum_creation_cluster(created_dates),
    }


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 6) if denominator else None


def _release_correlations(
    bursts: list[dict[str, Any]], releases: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    correlations = []
    for burst in bursts:
        burst_day = date.fromisoformat(burst["date"])
        matches = []
        for release in releases:
            published = parse_timestamp(release.get("published_at"))
            if published is None:
                continue
            delta = (burst_day - published.date()).days
            if 0 <= delta <= 7:
                matches.append(
                    {
                        "tag": release.get("tag_name"),
                        "name": release.get("name"),
                        "published_at": release.get("published_at"),
                        "days_before_burst": delta,
                    }
                )
        correlations.append({"burst_date": burst["date"], "matching_releases": matches})
    return correlations


def _profile_rate(summary: dict[str, Any], key: str) -> float | None:
    return summary.get(key, {}).get("rate")


def _evidence_families(
    timing: dict[str, Any],
    profiles: dict[str, Any],
    network: dict[str, Any],
    community_consistency: dict[str, Any],
) -> list[dict[str, str]]:
    families: list[dict[str, str]] = []
    bursts = timing["bursts"]
    if bursts:
        max_ratio = max(item["ratio_to_median"] for item in bursts)
        strong = timing["burst_share"] >= 0.4 or max_ratio >= 8
        families.append(
            {
                "family": "timing",
                "strength": "strong" if strong else "moderate",
                "reason": (
                    f"{len(bursts)} burst day(s) contain {timing['burst_share']:.1%} "
                    f"of collected stars; maximum is {max_ratio:.1f}x the daily median."
                ),
            }
        )

    if network.get("strength") in {"moderate", "strong"}:
        families.append(
            {
                "family": "co_starring_network",
                "strength": network["strength"],
                "reason": network["reason"],
            }
        )

    if community_consistency.get("strength") in {"moderate", "strong"}:
        families.append(
            {
                "family": "issue_fork_consistency",
                "strength": community_consistency["strength"],
                "reason": community_consistency["reason"],
            }
        )

    overall = profiles["overall"]
    sample_size = overall["sample_size"]
    new_interval = overall["new_accounts_7d"]["wilson95"]
    ghost_interval = overall["ghost_accounts"]["wilson95"]
    if sample_size >= 20 and new_interval and ghost_interval:
        new_lower = new_interval[0]
        ghost_lower = ghost_interval[0]
        if new_lower >= 0.15 and ghost_lower >= 0.15:
            families.append(
                {
                    "family": "profile_activity",
                    "strength": "strong",
                    "reason": (
                        "New-account and ghost-account rates are both elevated in the sample."
                    ),
                }
            )
        elif new_lower >= 0.1 or ghost_lower >= 0.1:
            families.append(
                {
                    "family": "profile_activity",
                    "strength": "moderate",
                    "reason": (
                        "At least one low-activity profile indicator is elevated in the sample."
                    ),
                }
            )

    cluster = overall.get("maximum_14d_creation_cluster")
    if cluster and sample_size >= 20 and cluster["count"] >= 8 and cluster["share"] >= 0.35:
        families.append(
            {
                "family": "account_creation",
                "strength": "strong" if cluster["share"] >= 0.5 else "moderate",
                "reason": (
                    f"{cluster['count']} sampled accounts ({cluster['share']:.1%}) were created "
                    "inside one rolling 14-day window."
                ),
            }
        )

    burst = profiles["burst"]
    baseline = profiles["baseline"]
    if burst["sample_size"] >= 8 and baseline["sample_size"] >= 8:
        deltas = []
        for key in ("new_accounts_7d", "ghost_accounts", "low_activity_accounts"):
            burst_rate = _profile_rate(burst, key)
            baseline_rate = _profile_rate(baseline, key)
            if burst_rate is not None and baseline_rate is not None:
                deltas.append(burst_rate - baseline_rate)
        max_delta = max(deltas, default=0.0)
        if max_delta >= 0.2:
            families.append(
                {
                    "family": "burst_profile_contrast",
                    "strength": "strong" if max_delta >= 0.35 else "moderate",
                    "reason": (
                        "Burst-period profiles exceed baseline low-activity indicators by "
                        f"up to {max_delta:.1%}."
                    ),
                }
            )
    return families


def analyze_raw(raw: dict[str, Any]) -> dict[str, Any]:
    repository = raw.get("repository", {})
    declared_stars = int(repository.get("stargazers_count") or 0)
    stargazers = flatten_stargazers(raw)
    collected_stars = len(stargazers)
    timeline_coverage = min(1.0, collected_stars / declared_stars) if declared_stars else 1.0
    timing = detect_bursts(stargazers)
    burst_dates = {item["date"] for item in timing["bursts"]}
    timing["microbursts"] = detect_microbursts(stargazers, burst_dates)

    profile_results = raw.get("profile_sample", {}).get("results", {})
    requested_profiles = len(raw.get("profile_sample", {}).get("selection", []))
    completed_profiles = sum(1 for entry in profile_results.values() if entry.get("status") == "ok")
    profiles = {
        "requested": requested_profiles,
        "completed": completed_profiles,
        "completion_rate": (
            round(completed_profiles / requested_profiles, 4) if requested_profiles else None
        ),
        "sampling": _profile_sampling_summary(raw),
        "overall": summarize_profiles(_profile_rows(raw)),
        "burst": summarize_profiles(_profile_rows(raw, "burst")),
        "baseline": summarize_profiles(_profile_rows(raw, "baseline")),
    }

    forks = int(repository.get("forks_count") or 0)
    subscribers = int(repository.get("subscribers_count") or 0)
    issues = int(raw.get("community", {}).get("issues_total") or 0)
    pulls = int(raw.get("community", {}).get("pulls_total") or 0)
    contributors = int(raw.get("community", {}).get("contributors_total") or 0)
    engagement = {
        "stars": declared_stars,
        "forks": forks,
        "subscribers": subscribers,
        "issues": issues,
        "pull_requests": pulls,
        "contributors": contributors,
        "forks_per_star": _ratio(forks, declared_stars),
        "subscribers_per_star": _ratio(subscribers, declared_stars),
        "issues_per_star": _ratio(issues, declared_stars),
        "pull_requests_per_star": _ratio(pulls, declared_stars),
        "contributors_per_star": _ratio(contributors, declared_stars),
    }

    releases = raw.get("releases", [])
    release_correlations = _release_correlations(timing["bursts"], releases)
    external_events = analyze_external_events(raw, timing)
    network = analyze_network(raw, repository.get("full_name"))
    community_consistency = analyze_community(raw, timing)
    participation_provenance = analyze_participation_provenance(raw, timing)
    families = _evidence_families(timing, profiles, network, community_consistency)

    depth = raw.get("collection", {}).get("depth", "unknown")
    if declared_stars < 10 or collected_stars < 10 or timeline_coverage < 0.8:
        level = "insufficient"
    elif len(families) >= 2:
        level = "moderate"
    else:
        level = "low"

    network_requested = sum(network["requested"].values())
    network_completion_ok = not network_requested or all(
        (network["completion_rate"][cohort] or 0) >= 0.9
        for cohort in ("microburst", "baseline")
        if network["requested"][cohort]
    )
    community_completion_ok = community_consistency["strength"] == "not_run" or all(
        stream["rate"] is None or stream["rate"] >= 0.9
        for stream in community_consistency["coverage"].values()
    )
    provenance_completion_ok = participation_provenance["strength"] == "not_run" or all(
        stream["coverage"]["rate"] is None or stream["coverage"]["rate"] >= 0.9
        for stream in (
            participation_provenance["pull_requests"],
            participation_provenance["contributors"],
        )
    )
    if (
        timeline_coverage >= 0.95
        and network_completion_ok
        and community_completion_ok
        and provenance_completion_ok
        and (
            depth == "triage"
            or profiles["completion_rate"] is None
            or profiles["completion_rate"] >= 0.9
        )
    ):
        completeness = "high"
    elif timeline_coverage >= 0.8:
        completeness = "medium"
    else:
        completeness = "low"

    limitations = []
    if timeline_coverage < 1:
        limitations.append(
            f"Star timeline coverage is {timeline_coverage:.1%}; uncollected pages may contain "
            "bursts."
        )
    if raw.get("collection", {}).get("star_timeline_availability") == "restricted":
        limitations.append(
            "GitHub restricted the Stargazer listing because the authenticated account is not a "
            "repository admin or collaborator; timing, profile, and Star-network analysis did "
            "not run."
        )
    if depth != "triage" and requested_profiles and completed_profiles < requested_profiles:
        limitations.append(
            f"Only {completed_profiles}/{requested_profiles} selected profiles were available."
        )
    if not requested_profiles:
        limitations.append("Profile analysis was not run for this audit.")
    if external_events["status"] == "not_checked":
        limitations.append("External web-event attribution was not checked.")
    elif external_events["status"] == "checked_no_events":
        limitations.append(
            "The submitted external-event check found no dated events; its source scope may not "
            "be exhaustive."
        )
    else:
        limitations.append(
            "Submitted external events are date correlations and do not establish causation or "
            "automatically explain an anomalous pattern."
        )
    if network["strength"] == "not_run":
        limitations.append(
            "Co-starring analysis was not run or no microburst met the sampling threshold."
        )
    elif network["strength"] == "insufficient":
        limitations.append("Co-starring coverage was insufficient for a calibrated network signal.")
    else:
        limitations.append(
            "Co-starring analysis covers only the most recent public Star-history page per "
            "selected account; capped histories are truncated."
        )
        limitations.append(
            "The time-stratified baseline corrects for exposure inside this repository, not a "
            "global GitHub population."
        )
    if community_consistency["strength"] == "not_run":
        limitations.append("Issue/Fork consistency collection was not run for this audit.")
    elif community_consistency["strength"] == "insufficient":
        limitations.append("Issue/Fork page coverage was insufficient for a calibrated signal.")
    else:
        limitations.append(
            "Issue title fingerprints detect normalized exact matches only; they do not infer "
            "semantic duplication."
        )
        limitations.append(
            "Title fingerprints are pseudonymous descriptors, not encryption; common titles may "
            "be guessable, so raw evidence must remain local."
        )
        limitations.append(
            "A later Fork push is repository-level activity and does not identify an author or "
            "prove independent development."
        )
    if participation_provenance["strength"] == "not_run":
        limitations.append("Pull Request and contributor provenance collection was not run.")
    else:
        limitations.append(
            "GitHub author associations and contribution concentration describe participation "
            "structure; owner-led work is not independently anomalous."
        )

    return {
        "schema_version": ANALYSIS_SCHEMA_VERSION,
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "analyzed_at": utc_now(),
        "repository": {
            "full_name": repository.get("full_name"),
            "html_url": repository.get("html_url"),
            "created_at": repository.get("created_at"),
            "pushed_at": repository.get("pushed_at"),
            "language": repository.get("language"),
        },
        "depth": depth,
        "coverage": {
            "declared_stars": declared_stars,
            "collected_timestamped_stars": collected_stars,
            "timeline_coverage": round(timeline_coverage, 4),
            "data_completeness": completeness,
            "star_timeline_availability": raw.get("collection", {}).get(
                "star_timeline_availability", "unknown"
            ),
            "external_event_attribution": raw.get("collection", {}).get(
                "external_event_attribution", "not_checked"
            ),
        },
        "engagement": engagement,
        "timing": timing,
        "profiles": profiles,
        "network": network,
        "community_consistency": community_consistency,
        "participation_provenance": participation_provenance,
        "release_correlations": release_correlations,
        "external_events": external_events,
        "evidence": {
            "level": level,
            "families": families,
            "high_level_reserved": True,
            "meaning": "Anomalous interaction evidence, not repository-owner attribution.",
        },
        "limitations": limitations,
    }

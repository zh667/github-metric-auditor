from __future__ import annotations

from github_metric_auditor.analysis import (
    analyze_raw,
    detect_bursts,
    flatten_stargazers,
    select_profile_sample,
    wilson_interval,
)


def test_detects_synthetic_burst(synthetic_raw: dict) -> None:
    timing = detect_bursts(flatten_stargazers(synthetic_raw))

    assert timing["bursts"] == [
        {
            "date": "2026-01-16",
            "count": 20,
            "ratio_to_median": 20.0,
            "interval_cv": timing["bursts"][0]["interval_cv"],
        }
    ]
    assert timing["threshold"] == 7
    assert timing["burst_share"] == 0.4082


def test_profile_sampling_is_deterministic_and_stratified(synthetic_raw: dict) -> None:
    stars = flatten_stargazers(synthetic_raw)

    first = select_profile_sample(stars, {"2026-01-16"}, 20, 42)
    second = select_profile_sample(stars, {"2026-01-16"}, 20, 42)

    assert first == second
    assert len(first) == 20
    assert {item["stratum"] for item in first} == {"burst", "baseline"}


def test_wilson_interval_is_bounded() -> None:
    assert wilson_interval(0, 0) is None
    assert wilson_interval(5, 10) == [0.2366, 0.7634]


def test_analysis_separates_coverage_and_evidence(synthetic_raw: dict) -> None:
    analysis = analyze_raw(synthetic_raw)

    assert analysis["coverage"]["timeline_coverage"] == 1.0
    assert analysis["coverage"]["external_event_attribution"] == "not_checked"
    assert analysis["evidence"]["level"] == "moderate"
    assert analysis["evidence"]["high_level_reserved"] is True
    assert {item["family"] for item in analysis["evidence"]["families"]} >= {
        "timing",
        "profile_activity",
    }
    assert analysis["profiles"]["sampling"] == {
        "method": "seeded-burst-and-time-stratified",
        "seed": 12345,
        "target": 30,
        "selected": 30,
        "strata": {
            "burst": {"selected": 15, "completed": 15, "completion_rate": 1.0},
            "baseline": {"selected": 15, "completed": 15, "completion_rate": 1.0},
        },
    }
    assert analysis["profiles"]["overall"]["account_types"]["user"]["count"] == 30
    assert analysis["profiles"]["overall"]["public_repositories"]["median"] == 6.0
    assert analysis["profiles"]["overall"]["followers"]["p75"] == 8.0


def test_incomplete_timeline_cannot_yield_moderate(synthetic_raw: dict) -> None:
    synthetic_raw["repository"]["stargazers_count"] = 500

    analysis = analyze_raw(synthetic_raw)

    assert analysis["coverage"]["data_completeness"] == "low"
    assert analysis["evidence"]["level"] == "insufficient"


def test_restricted_stargazer_access_is_not_treated_as_zero_stars(synthetic_raw: dict) -> None:
    synthetic_raw["star_pages"] = {}
    synthetic_raw["profile_sample"] = {"selection": [], "results": {}}
    synthetic_raw["collection"]["star_timeline_availability"] = "restricted"

    analysis = analyze_raw(synthetic_raw)

    assert analysis["engagement"]["stars"] == 49
    assert analysis["coverage"]["collected_timestamped_stars"] == 0
    assert analysis["coverage"]["star_timeline_availability"] == "restricted"
    assert analysis["evidence"]["level"] == "insufficient"
    assert any("admin or collaborator" in item for item in analysis["limitations"])

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from github_metric_auditor.analysis import detect_bursts, flatten_stargazers
from github_metric_auditor.network import (
    analyze_network,
    detect_microbursts,
    select_network_sample,
)

FIXTURES = Path(__file__).parent / "fixtures" / "network_cases.json"


def _event_time(pattern: str, index: int) -> str:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    delta = timedelta(minutes=index % 15) if pattern == "synchronized" else timedelta(days=index)
    return (start + delta).isoformat().replace("+00:00", "Z")


def _network_raw(case: dict) -> dict:
    requested = 30
    completed = case["completed_per_cohort"]
    selection = []
    results = {}
    for cohort in ("microburst", "baseline"):
        prefix = "target" if cohort == "microburst" else "baseline"
        for index in range(requested):
            login = f"{prefix}-{index:02d}"
            selection.append(
                {
                    "login": login,
                    "starred_at": "2026-02-01T00:00:00Z",
                    "cohort": cohort,
                }
            )
            if index >= completed:
                continue
            events = []
            for repository in case["repositories"]:
                count = repository["target" if cohort == "microburst" else "baseline"]
                if index < count:
                    events.append(
                        {
                            "repository": repository["name"],
                            "starred_at": _event_time(
                                repository[
                                    "target_timing" if cohort == "microburst" else "baseline_timing"
                                ],
                                index,
                            ),
                            "stargazers_count": 10000,
                        }
                    )
            results[login] = {
                **selection[-1],
                "status": "ok",
                "http_status": 200,
                "events": events,
                "returned_count": len(events),
                "total_pages": 1,
                "truncated": False,
            }
    return {
        "network_sample": {"selection": selection, "results": results},
        "repository": {"full_name": "fixture/target"},
    }


@pytest.mark.parametrize(
    "case_name",
    ["coordinated", "popular_exposure", "organic_viral", "missing_history", "holdout"],
)
def test_calibrated_network_cases(case_name: str) -> None:
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    case = cases[case_name]

    result = analyze_network(_network_raw(case), "fixture/target")

    assert result["strength"] == case["expected_strength"]
    if case_name == "popular_exposure":
        assert result["repositories"][0]["microburst_accounts"] == 27
        assert result["repositories"][0]["qualifies"] is False


def test_sub_hour_windows_and_network_sample_are_deterministic(synthetic_raw: dict) -> None:
    stargazers = flatten_stargazers(synthetic_raw)
    bursts = detect_bursts(stargazers)
    microbursts = detect_microbursts(stargazers, {item["date"] for item in bursts["bursts"]})

    first = select_network_sample(stargazers, microbursts, 8, 42)
    second = select_network_sample(stargazers, microbursts, 8, 42)

    assert microbursts["window_minutes"] == [1, 5, 10, 30, 60]
    assert microbursts["candidate_days"][0]["qualifies_for_network_sample"] is True
    assert first == second
    assert {item["cohort"] for item in first} == {"microburst", "baseline"}
    assert sum(item["cohort"] == "microburst" for item in first) == 8

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import METHODOLOGY_VERSION, SOFTWARE_VERSION
from .analysis import analyze_raw
from .utils import sha256_file, utc_now, write_json_atomic, write_text_atomic


def _percent(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.1%}"


def _number(value: float | int | None) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, float):
        return f"{value:.4f}"
    return f"{value:,}"


def _metric_value(metric: dict[str, Any]) -> str:
    rate = metric.get("rate")
    interval = metric.get("wilson95")
    if rate is None:
        return "N/A"
    if interval:
        return f"{rate:.1%} (95% CI {interval[0]:.1%}–{interval[1]:.1%})"
    return f"{rate:.1%}"


def render_markdown(analysis: dict[str, Any]) -> str:
    repository = analysis["repository"]
    coverage = analysis["coverage"]
    engagement = analysis["engagement"]
    timing = analysis["timing"]
    profiles = analysis["profiles"]
    network = analysis["network"]
    community_consistency = analysis["community_consistency"]
    participation = analysis["participation_provenance"]
    external_events = analysis["external_events"]
    evidence = analysis["evidence"]

    lines = [
        f"# GitHub Metric Audit: {repository.get('full_name')}",
        "",
        f"> Generated {analysis['analyzed_at']} by GitHub Metric Auditor "
        f"{analysis['software_version']} (methodology {analysis['methodology_version']}).",
        "",
        "## Verdict",
        "",
        f"**Anomaly evidence: `{evidence['level']}`.** "
        "This level describes interaction patterns, not repository-owner intent.",
        "",
        "## Data coverage",
        "",
        "| Item | Value |",
        "|---|---:|",
        f"| Analysis depth | {analysis['depth']} |",
        f"| Declared stars | {_number(coverage['declared_stars'])} |",
        f"| Timestamped stars collected | {_number(coverage['collected_timestamped_stars'])} |",
        f"| Timeline coverage | {_percent(coverage['timeline_coverage'])} |",
        f"| Star timeline availability | {coverage['star_timeline_availability']} |",
        f"| Data completeness | {coverage['data_completeness']} |",
        f"| External event attribution | {coverage['external_event_attribution']} |",
        "",
        "## Observation — repository metrics",
        "",
        "GitHub's `subscribers_count` is used for watchers. Issue and pull-request totals are "
        "separated because GitHub's Issues endpoint includes pull requests.",
        "",
        "| Metric | Count | Per star |",
        "|---|---:|---:|",
        f"| Stars | {_number(engagement['stars'])} | — |",
        f"| Forks | {_number(engagement['forks'])} | {_number(engagement['forks_per_star'])} |",
        f"| Subscribers | {_number(engagement['subscribers'])} | "
        f"{_number(engagement['subscribers_per_star'])} |",
        f"| Issues | {_number(engagement['issues'])} | {_number(engagement['issues_per_star'])} |",
        f"| Pull requests | {_number(engagement['pull_requests'])} | "
        f"{_number(engagement['pull_requests_per_star'])} |",
        f"| Contributors | {_number(engagement['contributors'])} | "
        f"{_number(engagement['contributors_per_star'])} |",
        "",
        "These ratios are observations. The auditor does not apply one universal healthy range "
        "across different repository types.",
        "",
        "## Observation — star timing",
        "",
        f"Daily median: **{timing['baseline_median']}**; MAD: "
        f"**{timing['median_absolute_deviation']}**; provisional burst threshold: "
        f"**{timing['threshold'] if timing['threshold'] is not None else 'N/A'}**.",
        "",
    ]

    if timing["bursts"]:
        lines.extend(
            [
                "| Burst date | Stars | Ratio to median | Interval CV |",
                "|---|---:|---:|---:|",
            ]
        )
        for burst in timing["bursts"]:
            cv = "N/A" if burst["interval_cv"] is None else f"{burst['interval_cv']:.4f}"
            lines.append(
                f"| {burst['date']} | {burst['count']} | {burst['ratio_to_median']:.2f}x | {cv} |"
            )
        lines.extend(
            [
                "",
                f"Burst days contain **{timing['burst_star_count']}** collected stars "
                f"({_percent(timing['burst_share'])}).",
                "",
            ]
        )
    else:
        lines.extend(["No burst day crossed the provisional robust threshold.", ""])

    microbursts = timing.get("microbursts", {}).get("candidate_days", [])
    if microbursts:
        lines.extend(
            [
                "### Sub-hour concentration on burst days",
                "",
                "| Date | 1m | 5m | 10m | 30m | 60m | 30m share of day | Network cohort |",
                "|---|---:|---:|---:|---:|---:|---:|---|",
            ]
        )
        for candidate in microbursts:
            windows = candidate["windows"]
            lines.append(
                f"| {candidate['date']} | {windows['1']['count']} | {windows['5']['count']} | "
                f"{windows['10']['count']} | {windows['30']['count']} | "
                f"{windows['60']['count']} | {_percent(candidate['primary_share_of_day'])} | "
                f"{'yes' if candidate['qualifies_for_network_sample'] else 'no'} |"
            )
        lines.extend(
            [
                "",
                "Window counts are inclusive rolling maxima. A network cohort requires at least "
                "8 stars and 25% of that burst day's stars inside the densest 30-minute window.",
                "",
            ]
        )

    daily = timing["daily_counts"]
    if len(daily) <= 90:
        lines.extend(["### Daily timeline", "", "| Date | Stars |", "|---|---:|"])
        lines.extend(f"| {item['date']} | {item['count']} |" for item in daily)
        lines.append("")
    else:
        lines.extend(
            [
                "The daily series contains more than 90 rows and is retained in `analysis.json`; "
                "the Markdown report shows burst days only.",
                "",
            ]
        )

    lines.extend(
        [
            "## Observation — sampled profiles",
            "",
            f"Requested: **{profiles['requested']}**; completed: **{profiles['completed']}**; "
            f"completion: **{_percent(profiles['completion_rate'])}**.",
            "",
            f"Sampling: `{profiles['sampling']['method']}` with recorded seed "
            f"`{profiles['sampling']['seed']}`.",
            "",
            "| Sampling stratum | Selected | Completed | Completion |",
            "|---|---:|---:|---:|",
            f"| Burst | {profiles['sampling']['strata']['burst']['selected']} | "
            f"{profiles['sampling']['strata']['burst']['completed']} | "
            f"{_percent(profiles['sampling']['strata']['burst']['completion_rate'])} |",
            f"| Time-stratified baseline | "
            f"{profiles['sampling']['strata']['baseline']['selected']} | "
            f"{profiles['sampling']['strata']['baseline']['completed']} | "
            f"{_percent(profiles['sampling']['strata']['baseline']['completion_rate'])} |",
            "",
            "| Indicator | Overall | Burst stratum | Baseline stratum |",
            "|---|---:|---:|---:|",
        ]
    )
    metric_labels = (
        ("same_day_accounts", "Created on star day"),
        ("new_accounts_7d", "At most 7 days old when starring"),
        ("zero_public_repos", "Zero public repositories"),
        ("low_activity_accounts", "Low public activity"),
        ("ghost_accounts", "Ghost profile combination"),
    )
    for key, label in metric_labels:
        lines.append(
            f"| {label} | {_metric_value(profiles['overall'][key])} | "
            f"{_metric_value(profiles['burst'][key])} | "
            f"{_metric_value(profiles['baseline'][key])} |"
        )
    lines.append("")

    lines.extend(
        [
            "| Account type | Overall | Burst stratum | Baseline stratum |",
            "|---|---:|---:|---:|",
        ]
    )
    for key, label in (
        ("user", "User"),
        ("bot", "Bot"),
        ("organization", "Organization"),
        ("unknown", "Unknown"),
    ):
        lines.append(
            f"| {label} | {_metric_value(profiles['overall']['account_types'][key])} | "
            f"{_metric_value(profiles['burst']['account_types'][key])} | "
            f"{_metric_value(profiles['baseline']['account_types'][key])} |"
        )
    lines.extend(
        ["", "| Numeric profile field | Median | Interquartile range |", "|---|---:|---:|"]
    )
    for key, label in (
        ("account_age_days", "Account age at Star (days)"),
        ("public_repositories", "Public repositories"),
        ("followers", "Followers"),
    ):
        distribution = profiles["overall"][key]
        median = distribution["median"] if distribution["median"] is not None else "N/A"
        p25 = distribution["p25"] if distribution["p25"] is not None else "N/A"
        p75 = distribution["p75"] if distribution["p75"] is not None else "N/A"
        lines.append(f"| {label} | {median} | {p25}–{p75} |")
    lines.append("")

    cluster = profiles["overall"].get("maximum_14d_creation_cluster")
    if cluster:
        lines.extend(
            [
                f"Largest rolling 14-day creation cluster: **{cluster['count']} / "
                f"{cluster['known_creation_dates']} ({_percent(cluster['share'])})**, "
                f"from {cluster['start']} through {cluster['end']}.",
                "",
            ]
        )

    lines.extend(
        [
            "## Observation — background-adjusted co-starring",
            "",
            f"Method: `{network['method']}`. Signal: **{network['strength']}**. "
            f"{network['reason']}",
            "",
            "| Cohort | Requested | Completed | Completion | Truncated histories |",
            "|---|---:|---:|---:|---:|",
            f"| Microburst | {network['requested']['microburst']} | "
            f"{network['completed']['microburst']} | "
            f"{_percent(network['completion_rate']['microburst'])} | "
            f"{network['truncated_accounts']['microburst']} |",
            f"| Time-stratified baseline | {network['requested']['baseline']} | "
            f"{network['completed']['baseline']} | "
            f"{_percent(network['completion_rate']['baseline'])} | "
            f"{network['truncated_accounts']['baseline']} |",
            "",
        ]
    )
    network_rows = network.get("repositories", [])[:10]
    if network_rows:
        lines.extend(
            [
                "Repository identities are intentionally omitted from this human-facing report; "
                "ranked aggregate values remain reproducible in `analysis.json` and raw evidence.",
                "",
                "| Rank | Target overlap | Baseline overlap | Overlap excess | Target max 30m | "
                "Baseline max 30m | Synchrony excess | Qualifies |",
                "|---:|---:|---:|---:|---:|---:|---:|---|",
            ]
        )

        for rank, row in enumerate(network_rows, start=1):
            lines.append(
                f"| {rank} | {row['microburst_accounts']} "
                f"({_percent(row['microburst_share'])}) | {row['baseline_accounts']} "
                f"({_percent(row['baseline_share'])}) | {_percent(row['overlap_excess'])} | "
                f"{row['microburst_max_30m']} | {row['baseline_max_30m']} | "
                f"{_percent(row['synchrony_excess'])} | "
                f"{'yes' if row['qualifies'] else 'no'} |"
            )
        lines.extend(
            [
                "",
                "High raw overlap alone does not qualify: both overlap and 30-minute synchrony "
                "must exceed the same-size baseline by calibrated margins.",
                "",
            ]
        )

    community_coverage = community_consistency["coverage"]
    issue_observation = community_consistency["issues"]
    fork_observation = community_consistency["forks"]
    cross_cohort = community_consistency["cross_cohort"]
    lines.extend(
        [
            "## Observation — Issue and Fork consistency",
            "",
            f"Method: `{community_consistency['method']}`. Signal: "
            f"**{community_consistency['strength']}**. {community_consistency['reason']}",
            "",
            "| Stream | Declared | Collected | Coverage | Unique accounts | Densest 24h |",
            "|---|---:|---:|---:|---:|---:|",
            f"| Issues | {community_coverage['issues']['declared']} | "
            f"{community_coverage['issues']['collected']} | "
            f"{_percent(community_coverage['issues']['rate'])} | "
            f"{issue_observation['unique_authors']} | "
            f"{issue_observation['densest_24h']['count']} |",
            f"| Forks | {community_coverage['forks']['declared']} | "
            f"{community_coverage['forks']['collected']} | "
            f"{_percent(community_coverage['forks']['rate'])} | "
            f"{fork_observation['unique_owners']} | "
            f"{fork_observation['densest_24h']['count']} |",
            "",
            "| Privacy-safe descriptor | Value |",
            "|---|---:|",
            f"| Normalized exact duplicate-title groups | "
            f"{issue_observation['exact_duplicate_groups']} |",
            f"| Issues in duplicate groups | {issue_observation['duplicate_issue_count']} |",
            f"| Open Issues with zero responses after 30 days | "
            f"{issue_observation['old_open_zero_response_30d']['count']} "
            f"({_percent(issue_observation['old_open_zero_response_30d']['rate'])}) |",
            f"| Forks with a visible later push | "
            f"{fork_observation['visible_later_push']['count']} / "
            f"{fork_observation['push_timestamp_known']} "
            f"({_percent(fork_observation['visible_later_push']['rate'])}) |",
            "",
            "| Cross-cohort overlap | Accounts | Share of Issue/Fork cohort |",
            "|---|---:|---:|",
            f"| Issue authors also in Star microburst | "
            f"{cross_cohort['issue_author_overlap']['count']} | "
            f"{_percent(cross_cohort['issue_author_overlap']['share_of_community'])} |",
            f"| Fork owners also in Star microburst | "
            f"{cross_cohort['fork_owner_overlap']['count']} | "
            f"{_percent(cross_cohort['fork_owner_overlap']['share_of_community'])} |",
            "",
            "Low participation, unanswered Issues, and Forks without later pushes are descriptive "
            "only. They do not qualify without a concentrated pattern and cross-cohort overlap.",
            "",
        ]
    )

    issue_source = participation["issues"]
    pull_source = participation["pull_requests"]
    contributor_source = participation["contributors"]
    source_labels = (
        ("owner", "Owner"),
        ("member_or_collaborator", "Member or collaborator"),
        ("contributor", "Existing contributor"),
        ("first_time", "First-time contributor"),
        ("external", "External"),
        ("bot", "Bot"),
        ("unknown", "Unknown"),
    )
    lines.extend(
        [
            "## Observation — community participant provenance",
            "",
            f"Method: `{participation['method']}`. Status: **{participation['strength']}**. "
            f"{participation['interpretation']}",
            "",
            "| Author source | Issues | Pull requests |",
            "|---|---:|---:|",
        ]
    )
    for key, label in source_labels:
        issue_metric = issue_source["categories"][key]
        pull_metric = pull_source["categories"][key]
        lines.append(
            f"| {label} | {issue_metric['count']} ({_percent(issue_metric['rate'])}) | "
            f"{pull_metric['count']} ({_percent(pull_metric['rate'])}) |"
        )
    lines.extend(
        [
            "",
            "| Participation descriptor | Value |",
            "|---|---:|",
            f"| External-community Issues | {issue_source['external_community']['count']} "
            f"({_percent(issue_source['external_community']['rate'])}) |",
            f"| External-community Pull Requests | "
            f"{pull_source['external_community']['count']} "
            f"({_percent(pull_source['external_community']['rate'])}) |",
            f"| Merged Pull Requests | {pull_source['merged']['count']} "
            f"({_percent(pull_source['merged']['rate'])}) |",
            f"| External Issue authors also in Star microburst | "
            f"{issue_source['star_microburst_overlap']['external_authors']} |",
            f"| External Pull Request authors also in Star microburst | "
            f"{pull_source['star_microburst_overlap']['external_authors']} |",
            f"| Contributor rows collected | "
            f"{contributor_source['coverage']['collected']} / "
            f"{contributor_source['coverage']['declared']} "
            f"({_percent(contributor_source['coverage']['rate'])}) |",
            f"| Owner share of collected contributions | "
            f"{_percent(contributor_source['owner_contributions']['rate'])} |",
            f"| Top contributor share | {_percent(contributor_source['top_contributor_share'])} |",
            f"| Top three contributor share | {_percent(contributor_source['top_three_share'])} |",
            "",
            "These values describe where participation comes from. Maintainer-created Issues, "
            "owner-concentrated commits, and limited external Pull Requests are common in small "
            "projects and do not independently qualify as anomaly evidence.",
            "",
        ]
    )

    lines.extend(["## Inference — evidence families", ""])
    if evidence["families"]:
        lines.extend(["| Family | Strength | Reason |", "|---|---|---|"])
        for family in evidence["families"]:
            lines.append(f"| {family['family']} | {family['strength']} | {family['reason']} |")
        lines.append("")
    else:
        lines.extend(
            [
                "No evidence family crossed the provisional criteria. This is not proof that "
                "all interactions are organic.",
                "",
            ]
        )

    lines.extend(["## Release correlations", ""])
    matched_releases = []
    for correlation in analysis["release_correlations"]:
        for release in correlation["matching_releases"]:
            matched_releases.append((correlation["burst_date"], release))
    if matched_releases:
        lines.extend(
            [
                "| Burst date | Release | Published | Days before burst |",
                "|---|---|---|---:|",
            ]
        )
        for burst_date, release in matched_releases:
            label = release.get("name") or release.get("tag") or "Unnamed release"
            lines.append(
                f"| {burst_date} | {label} | {release['published_at']} | "
                f"{release['days_before_burst']} |"
            )
        lines.append("")
        alternative = (
            "A nearby release is a plausible alternative explanation for at least one burst."
        )
    elif timing["bursts"]:
        alternative = (
            "No GitHub release was found in the preceding seven days. External launch, community, "
            "media, and social events still require web research."
        )
    else:
        alternative = "No detected burst currently requires an event explanation."

    lines.extend(["## External event evidence", ""])
    if external_events["status"] == "not_checked":
        lines.extend(
            ["Status: **not_checked**. No structured external-event evidence was supplied.", ""]
        )
    elif external_events["correlations"]:
        lines.extend(
            [
                f"Status: **{external_events['status']}**; checked at "
                f"{external_events['checked_at']}.",
                "",
                "| Source type | Published | Nearest burst | Relation | Source |",
                "|---|---|---|---|---|",
            ]
        )
        for event in external_events["correlations"]:
            lines.append(
                f"| {event['source_type']} | {event['published_at']} | "
                f"{event['nearest_burst_date'] or 'N/A'} | {event['relation']} | "
                f"[source]({event['url']}) |"
            )
        lines.extend(
            [
                "",
                external_events["interpretation"],
                "",
            ]
        )
    else:
        lines.extend(
            [
                f"Status: **checked_no_events**; checked at {external_events['checked_at']}. ",
                "No dated event was submitted from the checked source set. This is not an "
                "exhaustive proof that no external explanation exists.",
                "",
            ]
        )

    if external_events["nearby_events"]:
        alternative = (
            "At least one submitted external event matches or precedes a burst by no more than "
            "seven days and is a plausible alternative explanation; date alignment alone does "
            "not establish causation."
        )

    lines.extend(
        [
            "## Strongest alternative explanation",
            "",
            alternative,
            "",
            "## Limitations",
            "",
        ]
    )
    lines.extend(f"- {item}" for item in analysis["limitations"])
    lines.extend(
        [
            "",
            "## What would change this interpretation",
            "",
            "- A dated launch, article, conference talk, social post, or community discussion that "
            "matches a burst.",
            "- Higher timeline or profile coverage if the current collection is incomplete.",
            "- Broader account-history coverage or an independent population baseline that "
            "confirms or weakens the observed network contrast.",
            "- Higher Issue/Fork page coverage or evidence that concentrated community events "
            "came from a documented campaign, migration, classroom, or launch.",
            "",
            "## Attribution boundary",
            "",
            "This report identifies statistical patterns in public interactions. It does not "
            "prove that a repository owner purchased, requested, or controlled those interactions. "
            "Repositories can receive unusual or unwanted artificial activity without the "
            "owner's involvement.",
            "",
        ]
    )
    return "\n".join(lines)


def write_artifacts(
    raw: dict[str, Any], output_dir: Path, partial_path: Path | None = None
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = output_dir / "raw.json"
    analysis_path = output_dir / "analysis.json"
    report_path = output_dir / "report.md"
    manifest_path = output_dir / "manifest.json"

    write_json_atomic(raw_path, raw)
    analysis = analyze_raw(raw)
    write_json_atomic(analysis_path, analysis)
    write_text_atomic(report_path, render_markdown(analysis))

    manifest = {
        "schema_version": "1.0",
        "generated_at": utc_now(),
        "software_version": SOFTWARE_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "repository": analysis["repository"]["full_name"],
        "sample_seed": raw.get("collection", {}).get("sample_seed"),
        "coverage": analysis["coverage"],
        "files": {
            "raw.json": {"sha256": sha256_file(raw_path)},
            "analysis.json": {"sha256": sha256_file(analysis_path)},
            "report.md": {"sha256": sha256_file(report_path)},
        },
    }
    write_json_atomic(manifest_path, manifest)

    if partial_path is not None and partial_path.exists() and partial_path != raw_path:
        partial_path.unlink()

    return {
        "raw": raw_path,
        "analysis": analysis_path,
        "report": report_path,
        "manifest": manifest_path,
    }

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).parents[1]
SKILL = ROOT / "skills" / "github-metric-auditor"


def test_skill_has_required_structure() -> None:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    assert text.startswith("---\nname: github-metric-auditor\n")
    assert "description:" in text.split("---", 2)[1]
    assert "TODO" not in text
    assert (SKILL / "agents" / "openai.yaml").is_file()
    assert (SKILL / "scripts" / "ghma.py").is_file()

"""The skill size report (public issue C1) counts every skill, keeps the
whole contract out of a task's load, names whoever is over budget, shows the
change since the previous run and never fails the run it reports on."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _report_module():
    spec = importlib.util.spec_from_file_location("skill_size_report", ROOT / "scripts" / "skill_size_report.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_every_skill_is_measured_and_the_budgets_are_applied_as_stated() -> None:
    sizes = _report_module()
    report = sizes.measure()
    shipped = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md") if not p.parent.name.startswith("_")}
    assert set(report["skills"]) == shipped
    for name, s in report["skills"].items():
        assert s["skill_md"] > 0, name
        assert s["task"] == s["skill_md"] + s["api_md"], "the whole contract is not part of a task since C3"
        assert s["total"] == s["skill_md"] + s["references"] + s["contract"]
        assert ("SKILL.md" in s["over_budget"]) == (s["skill_md"] > sizes.SKILL_MD_BUDGET), name
        assert ("task" in s["over_budget"]) == (s["task"] > sizes.TASK_BUDGET), name


def test_the_markdown_names_who_is_over_budget_and_what_changed() -> None:
    sizes = _report_module()
    report = sizes.measure()
    previous = copy.deepcopy(report)
    previous["measured_at"] = "2026-01-01T00:00:00+00:00"
    first = sorted(report["skills"])[0]
    previous["skills"][first]["task"] -= 100
    previous["skills"]["oryh-retired-skill"] = dict(report["skills"][first])
    del previous["skills"][sorted(report["skills"])[1]]

    text = sizes.render(report, previous)
    over = [name for name, s in report["skills"].items() if s["over_budget"]]
    assert f"## Over budget: {len(over)} of {len(report['skills'])} skills" in text
    for name in over:
        assert f"- `{name}`:" in text
    row = next(line for line in text.splitlines() if line.startswith(f"| `{first}`"))
    assert "| +100 |" in row, "the change since the previous run"
    new_row = next(line for line in text.splitlines() if line.startswith(f"| `{sorted(report['skills'])[1]}`"))
    assert "| new |" in new_row
    assert "Removed since the previous run: `oryh-retired-skill`" in text
    assert "Compared with: 2026-01-01T00:00:00+00:00" in text
    assert "Compared with: no previous run" in sizes.render(report, None)


def test_it_writes_the_artifact_and_never_fails(tmp_path: Path) -> None:
    sizes = _report_module()
    assert sizes.main(["--out", str(tmp_path), "--previous", str(tmp_path / "missing.json")]) == 0
    written = json.loads((tmp_path / "skill-size.json").read_text(encoding="utf-8"))
    assert written["budgets"] == {"skill_md": 4000, "task": 12000}
    assert (tmp_path / "skill-size.md").read_text(encoding="utf-8").startswith("# Skill size report")
    again = tmp_path / "again"
    assert sizes.main(["--out", str(again), "--previous", str(tmp_path / "skill-size.json")]) == 0
    assert "Compared with: no previous run" not in (again / "skill-size.md").read_text(encoding="utf-8")

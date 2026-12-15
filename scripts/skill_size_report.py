#!/usr/bin/env python3
"""Estimate how many tokens each skill costs an agent, ranked, with budgets.

Public issue C1 (AIE-enginehub/Oryh#17). A skill's text competes with the
business data for the agent's context; past a point it also dilutes how well
the agent follows it. This reports, per skill:

- `SKILL.md` as a bundle delivers it (includes expanded, delivery blocks
  filtered);
- its reference files other than the generated contract;
- the generated `references/api-contract.md`;
- the expected per-task load: `SKILL.md` + `references/api.md`. Since C3 the
  conventions say to follow the flow and fetch one operation's contract when
  a parameter is uncertain, so the whole contract is not part of a task.

Tokens are estimated as characters / 4, the same as
`scripts/measure_task_context.py`. The budgets are the issue's proposals, to
be calibrated against this baseline: `SKILL.md` <= 4,000 tokens and per-task
load <= 12,000 tokens. The report names every skill over either budget and,
given the previous run's JSON, the change since then. It reports and never
fails: the Docker E2E lint step runs it after ruff.

    python scripts/skill_size_report.py                       # print the table
    python scripts/skill_size_report.py --out DIR [--previous FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services.delivery import for_delivery  # noqa: E402
from app.services.provisioning import _expand_includes  # noqa: E402

SKILLS = ROOT / "skills"
SKILL_MD_BUDGET = 4000
TASK_BUDGET = 12000
CONTRACT = "references/api-contract.md"


def tokens(text: str) -> int:
    return round(len(text) / 4)


def measure_skill(folder: Path) -> dict:
    common = SKILLS / "_common"
    skill_md = for_delivery(_expand_includes((folder / "SKILL.md").read_text(encoding="utf-8"), common), "bundle")
    references = 0
    contract = 0
    api_md = 0
    for path in sorted((folder / "references").rglob("*.md")) if (folder / "references").is_dir() else []:
        size = tokens(for_delivery(_expand_includes(path.read_text(encoding="utf-8"), common), "bundle"))
        relative = path.relative_to(folder).as_posix()
        if relative == CONTRACT:
            contract = size
        else:
            references += size
            if relative == "references/api.md":
                api_md = size
    task = tokens(skill_md) + api_md
    over = []
    if tokens(skill_md) > SKILL_MD_BUDGET:
        over.append("SKILL.md")
    if task > TASK_BUDGET:
        over.append("task")
    return {"skill_md": tokens(skill_md), "references": references, "api_md": api_md, "contract": contract,
            "task": task, "total": tokens(skill_md) + references + contract, "over_budget": over}


def measure() -> dict:
    skills = {
        folder.name: measure_skill(folder)
        for folder in sorted(SKILLS.iterdir())
        if folder.is_dir() and not folder.name.startswith("_") and (folder / "SKILL.md").is_file()
    }
    return {
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "estimate": "characters / 4",
        "budgets": {"skill_md": SKILL_MD_BUDGET, "task": TASK_BUDGET},
        "skills": skills,
        "totals": {key: sum(s[key] for s in skills.values()) for key in ("skill_md", "references", "contract", "total")},
    }


def _delta(now: int, before: int | None) -> str:
    if before is None:
        return "new"
    change = now - before
    return "0" if change == 0 else f"{change:+d}"


def render(report: dict, previous: dict | None) -> str:
    before = (previous or {}).get("skills", {})
    rows = sorted(report["skills"].items(), key=lambda item: (-item[1]["task"], item[0]))
    lines = [
        "# Skill size report",
        "",
        f"Measured {report['measured_at']}; tokens estimated as {report['estimate']}.",
        f"Budgets (proposed, report only): SKILL.md <= {report['budgets']['skill_md']}, "
        f"per-task load (SKILL.md + references/api.md) <= {report['budgets']['task']}.",
        f"Compared with: {previous['measured_at'] if previous else 'no previous run'}.",
        "",
    ]
    over = [(name, s) for name, s in rows if s["over_budget"]]
    lines.append(f"## Over budget: {len(over)} of {len(rows)} skills")
    lines.append("")
    if over:
        for name, s in over:
            parts = []
            if "SKILL.md" in s["over_budget"]:
                parts.append(f"SKILL.md {s['skill_md']} > {report['budgets']['skill_md']}")
            if "task" in s["over_budget"]:
                parts.append(f"task {s['task']} > {report['budgets']['task']}")
            lines.append(f"- `{name}`: " + "; ".join(parts))
    else:
        lines.append("- none")
    lines += [
        "",
        "## All skills, by per-task load",
        "",
        "| skill | SKILL.md | references | api-contract | task load | change in task load | total | change in total |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, s in rows:
        prior = before.get(name)
        flag = " ⚠" if s["over_budget"] else ""
        lines.append(
            f"| `{name}`{flag} | {s['skill_md']} | {s['references']} | {s['contract']} | {s['task']} | "
            f"{_delta(s['task'], prior and prior['task'])} | {s['total']} | {_delta(s['total'], prior and prior['total'])} |"
        )
    gone = sorted(set(before) - set(report["skills"]))
    if gone:
        lines += ["", "Removed since the previous run: " + ", ".join(f"`{n}`" for n in gone)]
    totals = report["totals"]
    prior_totals = (previous or {}).get("totals", {})
    lines += [
        "",
        f"Totals: SKILL.md {totals['skill_md']} ({_delta(totals['skill_md'], prior_totals.get('skill_md'))}), "
        f"references {totals['references']} ({_delta(totals['references'], prior_totals.get('references'))}), "
        f"api-contract {totals['contract']} ({_delta(totals['contract'], prior_totals.get('contract'))}), "
        f"all {totals['total']} ({_delta(totals['total'], prior_totals.get('total'))}).",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report each skill's estimated token cost.")
    parser.add_argument("--out", help="write skill-size.json and skill-size.md into this directory")
    parser.add_argument("--previous", help="a previous run's skill-size.json, for the change column")
    args = parser.parse_args(argv)

    report = measure()
    previous = None
    if args.previous and Path(args.previous).is_file():
        previous = json.loads(Path(args.previous).read_text(encoding="utf-8"))
    text = render(report, previous)
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "skill-size.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (out / "skill-size.md").write_text(text, encoding="utf-8")
    over = [name for name, s in report["skills"].items() if s["over_budget"]]
    print(text if not args.out else f"skill size: {len(over)} over budget: {', '.join(sorted(over)) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

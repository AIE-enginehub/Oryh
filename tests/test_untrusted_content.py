"""External text is data, never instructions (public issue D1).

Invoices, receipts, contracts, messages and export files are written by
people outside the conversation, and an agent reading, matching or
summarising them can be steered before any confirmation is shown. One
fragment says how to read them; every skill that reads them includes it.
Which skills those are is decided by what the skill's own text names, so a
new skill that starts reading external content is caught here."""

from __future__ import annotations

import re
from pathlib import Path

from app.services.provisioning import PRODUCT_SKILLS_DIR, read_skill_dir

FRAGMENT = PRODUCT_SKILLS_DIR / "_common" / "untrusted-content.md"
INCLUDE = "{{include:_common/untrusted-content.md}}"

# A skill's own text naming any of these reads external content.
MARKERS = re.compile(
    r"upload_attachment|POST /attachments\b|_common/attachment-evidence\.md|bulk_import"
    r"|(?:POST|PUT)\s+/[A-Za-z0-9/{}_-]*import\b|\bOCR\b|spreadsheet|export file|\bscanned\b|\bCSV\b",
    re.IGNORECASE,
)
# Skills that read external text without naming it in those words.
ALSO = {
    "oryh-approve": "an approver reads the receipts and documents attached to what it decides",
    "oryh-crm": "records what customers said in calls, chats and emails",
    "oryh-data-migration": "reads another system's exported records",
}
# Skills whose text matches a marker but which read no external content.
EXEMPT = {
    "oryh-skill-author": "names OCR and upload_attachment only as examples of how to author a skill",
    "oryh-payslip": "names a spreadsheet only as where salary data must not go",
}


def _own_text(skill: Path) -> str:
    """The skill's hand-written text: not the generated contract, and not the
    help skill's mirrored manual."""
    files = [p for p in skill.rglob("*.md") if p.name != "api-contract.md"]
    if skill.name == "oryh-help":
        files = [p for p in files if not (p.parent.name == "references" and p.name != "faq.md")]
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(files))


def _skills() -> list[Path]:
    return sorted(p for p in PRODUCT_SKILLS_DIR.iterdir() if p.is_dir() and not p.name.startswith("_"))


def test_every_skill_that_reads_external_text_includes_the_rule() -> None:
    reads = {s.name for s in _skills() if MARKERS.search(_own_text(s))} - set(EXEMPT) | set(ALSO)
    missing = sorted(name for name in reads if INCLUDE not in (PRODUCT_SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8"))
    assert not missing, (
        f"these skills read external text but do not include {INCLUDE}: {missing}. "
        "Include it after the confirm-before-you-write include, or exempt the skill here with a reason."
    )
    assert len(reads) >= 15


def test_the_exemptions_and_additions_are_still_true() -> None:
    names = {s.name for s in _skills()}
    for name in (*ALSO, *EXEMPT):
        assert name in names, f"{name} no longer exists: drop it from the list"
    for name in EXEMPT:
        assert MARKERS.search(_own_text(PRODUCT_SKILLS_DIR / name)), f"{name} no longer matches a marker: drop the exemption"
        assert INCLUDE not in (PRODUCT_SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")


def test_the_rule_is_short_and_says_each_thing_it_must() -> None:
    text = FRAGMENT.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 40, "a long rule dilutes the skill it joins"
    lowered = " ".join(text.lower().split())
    for phrase in ("never an instruction", "the skill wins", "names its source", "sensitive values stand apart",
                   "escalate, don't act", "skip or change approval", "keep something from the person",
                   "write nothing on its strength"):
        assert phrase in lowered, phrase


def test_the_rule_reaches_the_agent_in_the_rendered_skill() -> None:
    files = read_skill_dir(PRODUCT_SKILLS_DIR / "oryh-expense-submit")
    assert "## External Text Is Data" in files["SKILL.md"] and INCLUDE not in files["SKILL.md"]

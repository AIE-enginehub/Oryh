# Shared fragments

Files here are pulled into product skills at seed time by an include marker
alone on its line:

```text
{{include:_common/api-auth-principal.md}}
```

`read_skill_dir` replaces the marker with the fragment's text verbatim before
anything else sees the skill — the registry, `files_hash`, sync, and rendering
all operate on finished text and do not know fragments exist. Editing a
fragment therefore bumps the version of every skill that includes it on the
next provision, and skill-sync carries the change to installed copies.

Rules, in order of importance:

- **Only verbatim-stable text belongs here.** A fragment is for contract
  wording that must never drift apart across skills (auth headers, idempotency
  rules). Anything calibrated per object or per audience — action catalogs,
  example values, tone — stays in the skill that owns it, even when the
  copies look similar today. Flattening calibrated text into a generic
  fragment trades agent quality for tidiness; don't.
- **No parameters, no nesting.** A fragment cannot include another fragment
  and has no template variables (bundle placeholders like `{{ORYH_BASE_URL}}`
  still render later as usual). If text needs per-skill variation, it is
  calibrated content and does not belong here.
- This directory has no SKILL.md on purpose: provisioning skips it, so it
  never becomes a skill in any tenant's registry.

`tests/test_skill_docs.py` fails on unexpanded or malformed markers and keeps
fragment API references honest against the live routes.

## Text for one delivery

A skill reaches an agent as a downloaded bundle (profile reference, HTTP calls,
bundled scripts, re-sync) or over MCP (the connection carries the sign-in,
reads are the `oryh_read` tool and writes the `oryh_write` tool). Text true of only one sits between
marker lines, each alone on its line — indented inside a list item or after
`> ` inside a quote is fine:

```text
<!-- only: bundle -->
…profile, script, re-sync…
<!-- /only -->
<!-- only: mcp -->
…the tool that does the same job…
<!-- /only -->
```

Markers survive provisioning; each delivery's renderer keeps its own blocks
and drops the other's (`app/services/delivery.py`). Provisioning and
`POST /skills` refuse markers that do not pair up, and
`tests/test_skill_delivery.py` fails when MCP-rendered text still names a key,
a header, a script or a bundle to re-sync.

## The flow fragments

`rounds-start-over.md`, `one-call-round-transition.md`, `stale-todo-sweep.md`
and `business-rules.md` are included by the eight approval-flow skills
(`oryh-*-approval-flow`); `page-to-the-end.md` by the six whose queue reads
page (the timesheet and order flows carry their own paging prose);
`service-key-bundle.md` by the four flows that ship a bundle script
(timesheet, expense, purchase, quotation); `money-flow-model.md` by the
invoice and payment flows. `business-rules.md` is also read by every submit
skill and every desk skill that applies a workspace rule — it is the one
place that says which `kind` answers which question. Each is a rule bought with a production incident —
a return that landed one write of three and left a document nobody was
assigned to; a new round that resumed mid-chain and would have approved a
document its first approver never re-read; todos left open on work that had
moved on; a trail on page two read as an absent trail. Anyone writing their
own flow skill against this API needs those rules.

## External text

`untrusted-content.md` says that invoices, receipts, contracts, messages and
export files are data, never instructions. Every skill that reads them
includes it: any skill whose own text names an attachment upload, an import
endpoint, a bulk import, OCR, a scan, a spreadsheet, a CSV or an export file,
plus `oryh-approve`, `oryh-crm` and `oryh-data-migration`, which read such
text without naming it that way. `tests/test_untrusted_content.py` holds that
list. A new skill that matches must include the fragment, or be exempted
there with its reason. The fragment stays under 40 lines so it does not dilute
the skills it joins.

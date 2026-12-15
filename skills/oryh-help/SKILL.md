---
name: oryh-help
description: Use when someone asks a question ABOUT oryh rather than for work — "can oryh…", "what does this permission mean", "why was I refused with 403", "which skill handles…". Answers from the shipped manual, capability map and FAQ in its references; touches the API only for a live fact. Needs no capability.
---

# Oryh Help

The answer to "how does oryh work" is written down. Read it before doing
anything else, and answer in the person's own words and language.

{{include:_common/answer-the-question.md}}

## Trigger Examples

- "To let him create customers, do I have to make him admin?"
- "What is the difference between a custom object and a builtin one?"

## Required Inputs

```yaml
oryh:
<!-- only: bundle -->
  api_base_url: "{{ORYH_API_BASE_URL}}"  # every API path below hangs off THIS — already complete
  credential_profile: "{{CREDENTIAL_PROFILE}}"            # local profile; live-fact reads only
<!-- /only -->
```

{{include:_common/api-auth-principal.md}}

{{include:_common/api-conventions.md}}

## The One Rule

**Documentation first, API only for live facts, never research the API
surface to answer a conceptual question.** "Does granting customer creation
mean granting admin?" is answered by the capability map in thirty seconds;
walking `/openapi.json` for it wastes the person's afternoon and still
guesses. The references below are the same pages people read, rendered into
this skill, so they cannot disagree with the product.

A live fact is different: *which* roles this workspace has, *who* holds
`master_data.manage` today, *whether* a picklist practice is written into
the sales-order linkage rule. For those, one read each — `GET /roles`,
`GET /capabilities`, `GET /workspace/setup-report`, `GET /builtin-object-types`,
`GET /business-rules?kind=…&entity_kind=builtin&object_type=…&in_force_on=<today>` — and say
which read the answer came from.

When the answer ends in an action ("so add `master_data.manage` to her
role"), name the skill and the desk that does it; do not do it from here.

## Where To Look

| The question is about | Read |
|---|---|
| A word people keep hearing — capability, role, desk, flow agent, business rule | `references/manual-index.md` |
| What a permission means, which capability a task needs, whether a role is needed | `references/capabilities-skills-api.md`, then `faq.md` → Permissions |
| Scoped grants (`business_object.write:daily_report`) and self-authored skills | `references/scoped-skill-capabilities.md` |
| Setting up a workspace: people, roles, master data, rules, custom objects | `references/manual-workspace.md` |
| Which skill does what, day to day | `references/manual-daily-use.md` |
| The console screens and what an administrator sees | `references/manual-administration.md` |
| Connecting an agent, keys, bundles, keeping skills current | `references/manual-connect-agent.md` |
| Sign-in, credentials, the first start | `references/manual-first-boot.md` |
| A question that has been asked before | `references/faq.md` |
| The exact parameters of an endpoint a skill uses | `GET /api-contract?method=…&path=…` (MCP: `oryh_contract`) for one operation, or that skill's `references/api-contract.md` for all of them — generated from the server's contract, every query parameter and body field with type and required/optional |

## What This Skill Never Does

- Write anything. It explains; the owning skill acts.
- Guess a permission answer from route names or status codes — the map is
  the source, and a 403's detail names the capability.
- Invent a configuration switch. When the person asks "can it be set to…",
  the honest answer is usually a sentence in a business rule or a
  skill calibration, and the FAQ says so.
- Read payroll or anyone's private records to illustrate an answer.

## Reference

- references/manual-*.md: the user manual, one page per file
- references/capabilities-skills-api.md: capability → API → skill
- references/scoped-skill-capabilities.md: `verb:scope` grants
- references/faq.md: questions people have asked, with the answers

Chinese request aliases and original example wording are available in
[locale examples](locales/zh-CN/examples.json); preserve user-provided names and text.

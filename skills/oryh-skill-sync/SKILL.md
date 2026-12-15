---
name: oryh-skill-sync
description: Use to check whether this company's installed oryh skills are current — on session start, periodically, or on demand ("update the oryh skills"). Compares the local manifest with the server's and refreshes this company's bundle when it changed. Touches no business data.
---

# Oryh Skill Sync

Tenant admins publish new skills and revise existing ones; this skill keeps your installed copy current without asking an admin. Syncing never rotates your API key — your other devices keep working.

This copy serves **one employer**. Its profile, its manifest and its directory all belong to that company. Someone who works for two companies has two of these, one per directory, and each syncs only its own — never reach across into a sibling `oryh-skills-*` directory.

{{include:_common/answer-the-question.md}}

## Trigger Examples

- "Are my oryh skills up to date?"
- "Update my oryh skills"
- On session start, before running any other oryh skill (cheap: one GET when current).

## Required Inputs

```yaml
oryh:
<!-- only: bundle -->
  api_base_url: "{{ORYH_API_BASE_URL}}"   # every path below hangs off THIS
  credential_profile: "{{CREDENTIAL_PROFILE}}"                # local profile, for THIS company
<!-- /only -->
  install_dir: <where this company's {{INSTALL_DIR}}/ directory lives locally —
                the installed manifest.json carries it>
```

Use `python3 scripts/oryh_request.py GET /my/skills/manifest` from this skill's directory
for the check. The helpers select the credential profile automatically.
Never open a credential file or pass a secret on the command line.
If the manifest lacks a profile, follow the legacy instructions below.

## The Check

```text
1. Read the installed manifest:
   {{INSTALL_DIR}}/manifest.json →
     {generated_at,
      tenant: {id, slug, name},   ← which company this directory serves
      environment_id,            ← which DEPLOYMENT, not a company
      install_dir, site_base_url, api_base_url,
      skills: [{name, installed_as, version, files_hash}]}

2. GET {api_base_url}/my/skills/manifest — issued in the same turn as step 1
   (the local file and the server list are independent; read both, then compare)
   → the server's current list for YOUR role, plus the same identity block:
     {"data": [{name, installed_as, title, version, files_hash}],
      "meta": {total, withheld: [{name, title, reasons}],
                tenant: {id, slug, name}, environment_id, install_dir,
                site_base_url,
                api_base_url}}
   `meta.withheld` names the skills you could run but were not named to
   (`not_in_audience` — the flow skills ship targeted, and reach nobody until
   an admin names roles or people). They are not installed and not an error:
   say so in one line — *"the timesheet approval flow skill exists but you are
   not in its audience; ask your admin"* — instead of letting it vanish silently.

3. Compare:
   - `meta.tenant.id` must equal the installed `tenant.id`. If it does not, this
     key does not belong to this directory — STOP, write nothing, and tell the
     person: two companies' wires have crossed.
   - Then compare skills by `name` (the stable registry name; `installed_as` is
     only what it is called on disk):
     - same names, same version + files_hash everywhere, and an unchanged tenant
       block → up to date. Say so in one line — UNLESS they named a skill they
       expected to get, in which case "you are already up to date" answers the wrong
       question: go to `GET {api_base_url}/my/skills/reach` and tell them why
       that skill is not theirs (see "Why Don't You Have The X Skill?").
     - any version/files_hash differs, a skill appears/disappears (role changes
       move skills in and out of your entitlement), or the company renamed
       itself (`meta.tenant.name` differs) → refresh.
```

## The Refresh

Run `python3 scripts/oryh_connect.py --sync` from this skill's directory.
The helper retrieves `GET {api_base_url}/my/skill-bundle` and verifies its
identity and contents before replacing the entire company directory.
Report changes by comparing the two manifests. If a skill disappeared,
use `GET {api_base_url}/my/skills/reach` to explain why.

## What Sync Covers — And What Never Needs It

Skills carry the **mechanism**: which endpoint to call, what to ask before
writing, what to check. The tenant's **rules** — who approves, at what
threshold, what a submission must contain — are NOT in these files. Every
skill that needs them fetches them at the moment it runs
(`GET /business-rules?kind=…&entity_kind=builtin&object_type=…&in_force_on=<today>`), so a rule
change is live immediately, for everyone, with nothing to install.

| The admin changed… | Does sync report a change? | When does it take effect? |
|---|---|---|
| a **business rule** (approval flow, data rule, linkage, policy) | **No** — no skill file moved | already in effect; the next run reads it |
| an **object type definition** (fields, state machine) | **No** — same reason | already in effect |
| a **tenant skill** in `/skills` (new, revised, archived) | Yes | after this sync |
| **who a skill is aimed at** (audience / distribution mode) | Yes | after this sync |
| the **shipped product catalog** (a deploy) | Yes | after this sync |
| **your role** (skills gained or lost) | Yes | after this sync |

So "everything is current" is the expected answer after a business-rule
edit — and it is not the same as "your change did nothing". **When someone
asks you to sync right after editing a rule, say both**: the installed skills
are unchanged *because rules do not live in them*, and their edit is already
live. Offer to read the rule back so they can see it landed.

## "Why Don't You Have The X Skill?"

Sync answers "am I current". This answers "why is that skill not here at
all" — a different question, and one you could previously only guess at.

```text
GET {api_base_url}/my/skills/reach
```

**Call it in three situations, not only when asked outright:**

1. The person names a skill they expect and sync reports no change. "You are
   already up to date" is then the literally correct answer and the single most misleading
   thing you can say — it reads as "sync is broken" when the real answer is
   "that skill was never sent to you". Answer the question they asked.
2. **A skill disappeared during sync.** Reporting "X is missing" alone sounds like
   the skill was archived or re-aimed; usually their permissions changed. Say
   which.
3. They ask directly.

Each withheld skill carries **every** reason that applies, in `reasons`:

- `missing_capability` — their role does not grant the skill's
  `required_capability`.
- `not_in_audience` — they could run it, but the admin aimed it elsewhere.
  A capability grant does nothing here.

**Both can be present at once, and then both must be fixed.** Relay every
reason in `reasons`. Passing on one of two sends the person to their admin
for half a fix; they wait, re-sync, still do not have it, and come back.

`granted_by_roles` names the roles that hold the capability **today**. It is
context, not an instruction: those roles are usually more privileged than
the person asking, and "ask to be made a partner" to get a meeting-room skill back is an
escalation, not a fix. Ask for **the capability**, and name the roles only if
the admin needs a precedent to copy.

**If the skill was there yesterday and is gone today, that is a role change,
not a missing entitlement** — say so plainly and let them ask their admin why
it changed. Do not turn it into a request for a bigger role.

Never offer to fix any of this yourself. All of it is the admin's to change,
and none of it is something a re-sync can produce — syncing again after this
answer just wastes the person's time.

## A Legacy Unprefixed `oryh-skills/` Directory

Use the latest public `$oryh-connect` helper with `--migrate <old-directory>`.
This also applies to company directories with no credential profile.
Never read an embedded key or delete the old installation by hand.
Advise the person to retire any key stored in old files or backups.

## Failure Handling

- `401 invalid API key`: this device's key was revoked. Stop syncing and hand over to `$oryh-connect` — the shared, company-agnostic bootstrap skill; the principal reconnects through the browser, no admin needed. If it is not installed, it is a public download that needs no credential: `GET {{ORYH_API_BASE_URL}}/connect-skill`.
- `403 a user-bound API key is required`: the configured key is a tenant service key; this skill only works with a personal profile.
- Network failure mid-refresh: keep the currently installed skills; retry the whole check next session.

## What This Skill Never Does

- Ask for credentials or print authorization results.
- Edit skill content locally (tenant admins own skill content; local edits are overwritten on the next sync).
- Modify another company's installation.

## Reference

- [references/api.md](references/api.md): the exact endpoints and response shapes.

Chinese request aliases and original example wording are available in
[locale examples](locales/zh-CN/examples.json); preserve user-provided names and text.

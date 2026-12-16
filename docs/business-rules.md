# Business rule versions and scope {#business-rules-a-published-rule-of-the-house}

The `business_rules` table records policy text, author, publisher, dates and visibility. An agent retrieves the applicable version when deciding what to do. The server enforces access and data integrity.

| Kind | Question | Identity | Authority |
|---|---|---|---|
| `policy` | Which company standard applies? | Code and category | `policy.manage` to draft, `policy.publish` to release |
| `approval_flow` | Who reviews the document? | Entity kind, object type and optional name | `workflows.publish` |
| `data_rule` | What evidence must accompany it? | Same scope | `workflows.publish` |
| `linkage` | What follows a state change? | Same scope | `workflows.publish` |

To reproduce a decision, query the business date, check the scope and cite the returned version. For example, `GET /business-rules?kind=approval_flow&entity_kind=builtin&object_type=expense_claim&in_force_on=2026-03-15`. A policy may be restricted. An empty result can reflect visibility.

## What was copied from OFBiz, and what was refused

**The document half** is `Content` + `DataResource` + `ContentRevision` +
`ContentApproval`. Between them they carry a `contentTypeId`, a `statusId`, a
`privilegeEnumId`, a `createdByUserLogin`, a revision sequence with a
`committedByPartyId`, an approval with a `partyId` and an `approvalDate` — and,
on `DataResource`, an `isPublic` flag. That is the entire feature list of "a
policy with a version, a publisher and a visibility."

What was left behind is the CMS around it: `decoratorContentId`,
`instanceOfContentId`, `childLeafCount`, `localeString`, and a `DataResource`
indirection that costs four joins to read one paragraph. `business_rules` keeps
the shape and puts the body in a column.

`isPublic` became three-valued. An employee handbook (everyone here), a
compensation policy (management only) and a service commitment (customers too)
are three different answers, and
a boolean holds two.

### The term table was built, then removed

OFBiz's other half is `Agreement` + `AgreementTerm`, where every figure gets a
row: `termValue` / `textValue` / `minQuantity` / `maxQuantity`, effective-dated
independently of the agreement. That shape was implemented here as
`policy_rules`, with a key namespace and a `resolve?key=…&on=…` lookup, and then
deleted before it shipped. The reason it went is worth more than the table was.

**A term table exists because traditional software cannot read a policy.** It
has to be told, in fields, that the tier-one city lodging cap is 600, because its consumer
parses columns and not paragraphs. The consumer here is an agent that reads the
paragraph. So the table bought nothing — and cost the one thing that actually
matters: **a second source of truth for the same rule.** The body would say
600, the row would say `travel.hotel.cap.tier1 = 600`, and nothing in the
schema could notice when they stopped agreeing.

Two smaller tells pointed the same way. The key had to carry the dimensions
(`travel.hotel.cap.tier1`) with a rule that `scope_json` "documents but never
disambiguates" — inventing a namespace to hold what prose holds for free. And
the argument that a rule needs dating independent of the document (the
contribution base changes every July while the compensation policy does not)
only bites if the government figure is crammed into the compensation policy,
which it should not be: it has its own
`external_standard` policy row, and a new notice is a new version of that.

So the figures ride the document, in **`rules_json`** — a free-shape object the
server never parses, versioned and published and frozen with the body it
restates, because it IS the body. And what is deliberately not copied from
`Agreement` at all is `partyIdFrom` / `partyIdTo` / `roleTypeId`: an agreement
is negotiated between two parties, a company policy is published by one.

**The cost, stated plainly:** changing one figure now means publishing a new
version of the policy that contains it, rather than closing a single row. That
is how policy documents actually work, and it is what keeps the version history
from lying about what changed.

## Four kinds, one lifecycle

A draft can be reviewed and revised. Publication fixes its content, effective dates govern use, and a later publication supersedes it. Repeal ends applicability while preserving history. A scoped rule can use `entity_kind=builtin` or `entity_kind=business_object`. Keep approval routing, required evidence and the next document separate so each consumer can retrieve the relevant text.

Publishing a rule does not run it. [Use your own agent](https://docs.oryh.ai/concepts/flow-runner/#use-your-own-agent) to interpret it on demand or on your schedule. If you use [Flow Runner](manual/operations.md#run-the-flow-runner), publishing an approval flow can clear a parked subscription for the same family. The runner still needs an active driver and an enabled subscription.

## Seeded drafts and workspace changes {#seeded-drafts-the-catalog-ships-a-starting-text}

The catalog supplies starter texts under `rules/<kind>/<object_type>.md`. Untouched templates can follow catalog updates. A draft the workspace adopts or edits belongs to the workspace. Review the approver, exceptions and effective date before releasing it. A draft cannot route a document.

The local sample company includes a published example. Check existing versions before drafting. A new company defines its own policy codes and categories.

## Status is a marker; the dates are the truth

`status = 'published'` means "the current version of this code", and a partial
unique index holds one per code. What actually applied in March is answered by
`effective_from` / `effective_thru` across every non-draft version —
`GET /business-rules?in_force_on=2026-03-15`.

This is the same stance settlement takes, where `paid` is a flow marker and
`outstanding_amount` is the fact. A v1 that reads `superseded` today is still
the document that governed March, and answering "what were the rules then" from
the current version is the error the effective dates exist to prevent.

Publishing performs the handover in one transaction: the previous version's
`effective_thru` lands the day before the new one starts, and the response
returns both. That is the same shape `POST /pay-histories` uses for a raise, for
the same reason — as two calls they eventually drift, and a policy history with
a gap in it cannot answer what applied in March.

One implementation note worth keeping: the supersede is flushed **before** the
new version is promoted. SQLAlchemy's unit of work orders UPDATEs by its own
bookkeeping, not by assignment order, so without the flush the new version can
reach `published` while the old one still is — and the partial unique index
refuses, correctly, in the middle of an entirely legal handover.

## The read gate

- Drafts are for the kind's authorized editors and publishers.
- Published internal policies are visible within the workspace. Restricted policies require the row's `required_capability` or appropriate authoring authority.
- Historical versions remain available by ID or `in_force_on`, subject to visibility. A hidden single record may return 404.

Always check the caller before concluding that no policy existed.

## What publication freezes, and what it does not

Publication freezes what the rule SAYS. That is what lets the handbook answer
"what were people told in March", and it is why a published policy is amended
by publishing a new version rather than edited in place.

It does not freeze **who may read it**, and for a while it did, which left the
worst case with no remedy at all. A policy published to a wider audience than
intended could not be edited (409), could not be deleted (published policies
never are), and repealing it would retire a rule that is still in force — so
the only way to stop people reading it was to stop applying it. That is not a
choice a workspace should have to make about its own handbook.

```text
POST /business-rules/{rule_id}/visibility
{"visibility": "restricted", "required_capability": "payroll.read", "note": "published company-wide by mistake"}
```

Any status, including `superseded` and `repealed` — and it matters most there,
since an old version stays readable to whoever could read it, so one that
should never have been broadly visible has to be closable after the fact. It
touches `visibility` and `required_capability` and nothing else: a call that
could move a word of the body would be the in-place edit the freeze exists to
prevent, wearing a different name.

It needs `policy.publish`, not `policy.manage`. Deciding who in the company may
read a published rule is the authority act that drafting is deliberately kept
apart from — the same line publish and repeal already draw. And it is audited
as `policy.visibility_changed`, with the before and after, because a change to
who can read the rules is exactly the kind of decision a trail is for.

Two facts, one date each: what the rule said on a date, and who could read it
at a time. Conflating them cost the second one.

The whole gate is a SQL predicate rather than a post-filter, which matters more
than it looks. Filtering rows after the query would leave `total` counting
documents the caller cannot see — and how many restricted policies a workspace
has is itself worth hiding. Since a row's `required_capability` is decided in
Python (`has_permission` knows about scopes and bypasses) the predicate is built
from the DISTINCT capability strings actually in use — a handful of rows, tested
once, then an `IN` clause. Exact, and paginable.

`rules_json` rides the policy row, so the figures need no gate of their own —
and a restricted compensation policy cannot be read one number at a time, which a
separate rule table would have offered as a side door.

## Structured values alongside the text {#rules_json-the-same-rules-in-a-machine-shape}

```json
{
  "body": "Escalate discounts above ten percent.",
  "rules_json": {"discount": {"escalate_above_percent": 10}}
}
```

`rules_json` is optional. Its contents share the document's version, publication lock and visibility. The server stores the values without interpreting the policy. Check that text and numbers agree before publishing. If they differ, ask the publisher to resolve the inconsistency.

## Published inputs for payroll {#what-this-changes-for-payroll-and-what-it-does-not}

`GET /business-rules?kind=policy&category=external_standard&in_force_on=2026-07-15` retrieves visible standards for the example date. Verify jurisdiction, source, publisher and version. Record the inputs and calculation on the [payslip](payroll.md). When no reliable standard applies, ask HR and hold the calculation.

## What the integrity audit asserts

- one published version per rule code — a scoped kind's code being its scope
- a published rule names who published it and when
- a restricted rule names the capability that may read it
- no rule stops applying before it starts
- a version chain points backwards, at the same code, in the same tenant
- **only the newest version of a code is ever repealed** — repealing a
  superseded one would move an `effective_thru` the handover already set, and
  publish-v2-from-July then repeal-v1-as-of-March leaves April through June
  governed by nothing at all. The gap itself is not checkable portably (SQLite
  reads `'2026-06-30' + 1` as numeric addition), so the audit asserts the cause
  instead of the symptom

There is nothing to assert about `rules_json`. The server does not parse it, so
it cannot meaningfully audit it — which is the same reason it cannot audit an
approval flow or a `formula`, and the same trade the whole system makes.

Advisory, not a violation: rules drafted long ago and never published.

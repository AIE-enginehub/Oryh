---
name: oryh-contracts
description: Use to file or consult contracts in oryh — record a signed contract ("record this manufacturing contract"), answer from its clauses ("what is the payment schedule?", "how much is the deposit?"), record supplements and renewals, link the orders, invoices and payments that execute it. Requires contract.manage, scoped :purchase or :sales.
required_capability: contract.manage
---

# Oryh Contracts

{{include:_common/answer-the-question.md}}

{{include:_common/confirm-before-you-write.md}}

{{include:_common/untrusted-content.md}}

A contract in oryh is a natural-language file plus the clauses located
inside it. The originals — PDF, scanned pages, Word — live in the
attachment store, linked to the contract with the text you extracted from
each; the located clauses are the contract's OWN WORDS, verbatim, tagged
by type, pointing at the file and page they came from. That is the whole
design: a question about payment is one lookup by type, never a re-read
of forty pages, and never your memory of them.

## Trigger Examples

- "Here is the signed scan"
- "What is this contract's payment schedule?"
- "When is delivery?"

## Three rules

- **Verbatim in `content`, your reading in `summary`.** A term's `content`
  is copied from the contract exactly — punctuation, clause number,
  percentages. What it means ("30% deposit on signing, 60% before
  shipment, 10% after acceptance") goes in `summary`. A scalar you are sure of (a deposit percentage, a lead time
  in days) may ride `metadata`; never invent one.
- **What the contract does not say, say it does not say.** Asked about a
  clause type with no term, answer that the contract has no such clause
  — then offer to search the extracted text, and only then the original.
  Never answer a contract question from recollection.
- **The original is never edited.** A supplement, a renewal, a changed
  price is a NEW contract with `parent_contract_id` pointing at the one
  it modifies, with its own originals and terms — on the same side; the
  server refuses a parent on the other side, a deleted one, or a loop. A
  signed contract's own fields are frozen; the desk's notes (`summary`,
  `remarks`) are not. Once signed, a term's `content` is frozen too (its
  `summary`, type and page are not): a quote you got wrong is deleted
  and the passage filed again as the original says it. Its originals
  stay linked — only a `draft` file may be unlinked; a mis-typed one is
  retyped, and later scans are still filed.

## Required Inputs

```yaml
oryh:
<!-- only: bundle -->
  api_base_url: "{{ORYH_API_BASE_URL}}"  # every API path below hangs off THIS — already complete
  credential_profile: "{{CREDENTIAL_PROFILE}}"            # local profile (contract.manage:purchase / :sales)
<!-- /only -->
```

## Filing a contract

1. **Header**: `POST /contracts` with `title`, `contract_type` (the
   tenant's `contract_type` vocabulary: purchase / oem / sales /
   framework / service / nda / …), ONE counterparty (`vendor_id` for the
   purchase side, `customer_id` for the sales side — the side follows
   from it and is what your scope is checked against), dates, `total_amount`,
   signatories, and `items` where the contract lists what is contracted
   (product, quantity, unit price, delivery note). Omit `contract_no` for
   `CT-NNNNNN`. Two more things a header may say: `opportunity_id`, the
   deal this agreement closes — its parties (end client, referrer, …)
   ride onto the contract — and `upstream`, a reference to a contract that
   is NOT ours but governs this one: the agreement between our customer
   and their client that our subcontract serves (`{"contract_no",
   "parties": [...], "signed_date", "effective_from", "effective_to",
   "summary", "attachment_id"}`, the copy filed as an attachment, and as a
   contract document of type `upstream_reference` when the person wants it
   beside the originals). It is a reference: never a contract row, never
   in the list, never summed.

   A counterparty not yet in master data — a new factory, a first-time
   client — is filed by name: `counterparty_name_snapshot` plus `side`
   (`"purchase"` when we buy, `"sales"` when we sell). Ask which if the
   paper does not make it plain; never guess, because the side decides
   which desk reads the contract. Once the vendor or customer exists,
   `PATCH /contracts/{id}` with its `vendor_id` / `customer_id` links it
   — at any status, the snapshot kept — while the contract names no
   counterparty yet. Moving a snapshot-only contract to the other side
   (`PATCH {"side": …}`) needs that side's grant too, and is refused once
   orders, invoices or payments execute it.
2. **Originals**: for every file the person hands you, `POST /attachments`
   (any format — a PDF, each scanned page, the Word draft) then
   `POST /contract-documents` with `document_type` (signed / draft / annex
   / scan_page / amendment / translation), `page_no` for scanned pages,
   and **`extracted_text`: the text YOU read out of that file** with your
   own tools (OCR for images, the text layer for PDFs). oryh runs no OCR;
   this is where the text lives so nobody reads pictures twice. Files over
   10 MB are split by page.
3. **Locate the clauses**: read the text once and for each core type
   present — payment_terms, deposit, payment_method, delivery_schedule,
   delivery_terms, acceptance, quality, warranty, price, penalty,
   term_period, termination, dispute — `POST /contract-terms` with the
   verbatim passage, `clause_ref`, your `summary`, and `document_id` +
   `page_no`. Several clauses of one type are several rows. A type the
   contract lacks gets no row. A kind of clause the vocabulary lacks is a
   new type option, not `other`.
4. **Sign**: `PATCH /contracts/{id} {"status": "signed"}` when it is —
   `signed_at` stamps itself; then `active` when it governs. Review
   before signing, where the workspace wants it, is todos and approval
   facts against the contract; the server records the signing, never the
   verdict.

## Answering questions

`GET /contract-terms?contract_id=&term_type=payment_terms` → quote the
`content`, give the `summary`, name the clause and page. Then stop; the
person asked one question. A question the types do not cover →
`GET /contract-documents?contract_id=&keyword=` searches the extracted
text and returns the passages. Across contracts: `GET /contracts?
vendor_id=&status=active` first, then the terms.

## Executing under a contract

Orders, invoices and payments name the contract they execute
(`contract_id` on `POST /purchase-orders`, `/sales-orders`, `/invoices`,
`/payments`) — on the contract's own side, which the server checks. A
deposit is an outbound payment with `contract_id` and no invoice to apply
to ($oryh-payables); `GET /contracts/{id}/execution` derives what has
happened — ordered, invoiced, paid, contracted vs ordered by product —
and stores nothing. Only what happened counts: orders from confirmation
on (a draft or one in approval is not yet ordered), invoices from issue
on, payments that are paid — nothing voided or cancelled. The figures are
in the contract's `currency`; anything in another currency is in
`other_currencies`, summed apart. Report those separately — never add
them in.

## What This Skill Never Does

- Paraphrase into `content`, or answer a clause question from memory.
- Edit a signed contract's agreement fields, or "update" a contract for a
  supplement — that is a new contract pointing at its parent.
- File somebody else's contract as one of ours because it governs ours —
  the customer's agreement with their client is `upstream` on our contract,
  a reference with a copy attached.
- Write a term type the vocabulary lacks as `other` because it was quicker.
- Read a contract it is not scoped to: a buyer's key sees purchase
  contracts; the seller's desk sees its own.

## Reference

- [references/api.md](references/api.md): endpoints and shapes.

Chinese request aliases and original example wording are available in
[locale examples](locales/zh-CN/examples.json); preserve user-provided names and text.

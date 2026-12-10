from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.entity_types import DOCUMENT_ENTITY_TYPES, KIND_SPLIT_MACHINE_TYPES
from app.models import ObjectTypeDefinition

# Shipped default for the builtin timesheet lifecycle. Every tenant gets a
# copy as an editable definition row at provisioning time; this constant is
# only the fallback when that row is missing.
DEFAULT_TIMESHEET_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "submitted", "approved", "rejected", "returned"],
    "transitions": {
        "draft": ["submitted"],
        "submitted": ["approved", "rejected", "returned"],
        "returned": ["submitted"],
        "approved": [],
        "rejected": [],
    },
    "editable_states": ["draft", "returned"],
}

# Shipped default for the builtin leave lifecycle. Two states the other
# families do not have, and both are about time passing after approval:
#
# `cancelled` — approved leave the person did not take. It cannot be deleted:
# an approver said yes, and the record of what was approved has to survive the
# plan changing. Since the balance is COMPUTED, cancelling is the whole of the
# refund — nothing is credited back because nothing was ever debited.
# `taken` — the leave actually happened. Optional in the sense that a workspace
# that never records it just leaves rows at `approved`; for one that does, it
# is what separates "was allowed to" from "did", which payroll may care about.
DEFAULT_LEAVE_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "submitted", "approved", "rejected", "returned", "cancelled", "taken"],
    "transitions": {
        "draft": ["submitted", "cancelled"],
        "submitted": ["approved", "rejected", "returned", "cancelled"],
        "returned": ["submitted", "cancelled"],
        "approved": ["taken", "cancelled"],
        "taken": [],
        "rejected": [],
        "cancelled": [],
    },
    "editable_states": ["draft", "returned"],
}

# Shipped default for the builtin expense-claim lifecycle. Same contract as
# the timesheet machine; "paid" models the finance payout step and tenants
# may edit it away.
DEFAULT_EXPENSE_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "submitted", "approved", "rejected", "returned", "paid"],
    "transitions": {
        "draft": ["submitted"],
        "submitted": ["approved", "rejected", "returned"],
        "returned": ["submitted"],
        "approved": ["paid"],
        "rejected": [],
        "paid": [],
    },
    "editable_states": ["draft", "returned"],
}

# Shipped default for the builtin purchase-request lifecycle. "ordered"
# models the procurement execution step (order placed); receiving/PO life
# beyond that is out of scope for a requisition — tenants may add states.
DEFAULT_PURCHASE_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "submitted", "approved", "rejected", "returned", "ordered"],
    "transitions": {
        "draft": ["submitted"],
        "submitted": ["approved", "rejected", "returned"],
        "returned": ["submitted"],
        "approved": ["ordered"],
        "rejected": [],
        "ordered": [],
    },
    "editable_states": ["draft", "returned"],
}

# Shipped default for the builtin sales-quotation lifecycle. The front half
# (draft→submitted→approved) is the internal approval segment shared with the
# other builtins; the back half is the customer-facing outcome. "superseded"
# is the revision hinge: a sent/approved quotation is an immutable fact, and
# renegotiation issues a new revision while this one steps aside. Tenants who
# don't track customer outcomes may prune the back half.
DEFAULT_QUOTATION_MACHINE: dict = {
    "initial": "draft",
    "states": [
        "draft", "submitted", "approved", "rejected", "returned",
        "sent", "accepted", "declined", "expired", "superseded",
    ],
    "transitions": {
        "draft": ["submitted"],
        "submitted": ["approved", "rejected", "returned"],
        "returned": ["submitted"],
        "approved": ["sent", "superseded"],
        "sent": ["accepted", "declined", "expired", "superseded"],
        "rejected": [],
        "accepted": [],
        "declined": [],
        "expired": [],
        "superseded": [],
    },
    "editable_states": ["draft", "returned"],
}

# Shipped default for the builtin sales-order lifecycle (OFBiz status flow
# CREATED→APPROVED→SENT→COMPLETED mapped onto the family idiom). The front
# half is the shared approval segment — "confirmed" is this family's
# "approved" — and the back half is fulfilment: shipped → signed. Service
# tenants typically rename the back half (e.g. in_delivery → delivered);
# anchors only pin draft/submitted. Record-won agents may create directly
# at "confirmed" — create accepts any declared state, like every builtin.
DEFAULT_ORDER_MACHINE: dict = {
    "initial": "draft",
    "states": [
        "draft", "submitted", "confirmed", "rejected", "returned",
        "shipped", "signed", "cancelled",
    ],
    "transitions": {
        "draft": ["submitted", "cancelled"],
        "submitted": ["confirmed", "rejected", "returned"],
        "returned": ["submitted", "cancelled"],
        "confirmed": ["shipped", "cancelled"],
        "shipped": ["signed"],
        "signed": [],
        "rejected": [],
        "cancelled": [],
    },
    "editable_states": ["draft", "returned"],
}

# Shipped default for the purchase-order lifecycle. One procurement role
# drives the whole thing, so there is no returned/rejected half: a PO the
# vendor cannot honour is cancelled and re-issued. Partial receiving is not a
# state — it is confirmed with received_quantity < quantity on the lines.
DEFAULT_PURCHASE_ORDER_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "submitted", "confirmed", "received", "closed", "cancelled"],
    "transitions": {
        "draft": ["submitted", "cancelled"],
        "submitted": ["confirmed", "cancelled"],
        "confirmed": ["received", "cancelled"],
        "received": ["closed"],
        "closed": [],
        "cancelled": [],
    },
    "editable_states": ["draft"],
}


# Shipped default for the SALES RETURN lifecycle — rows in `sales_orders`
# with order_kind='return', shaped by the e-commerce reality that decided
# the model: customer request (submitted) → seller acceptance (approved) → return dispatched
# (in_transit) → receipt (received) → inspection and stocking (inspected) → refund (refunded).
# The graph is permissive where reality is: seller-arranged pickup skips
# in_transit, cheap goods are refunded without waiting for the parcel
# (approved → refunded), and a received parcel may be refunded before formal
# inspection. Money and goods are still separate FACTS — the refund itself
# is a payment document, the restock an inventory movement naming this row;
# `refunded` here is the flow marker, the same stance as invoice `paid`.
DEFAULT_SALES_RETURN_MACHINE: dict = {
    "initial": "draft",
    "states": [
        "draft", "submitted", "approved", "rejected",
        "in_transit", "received", "inspected", "refunded", "cancelled",
    ],
    "transitions": {
        "draft": ["submitted", "cancelled"],
        "submitted": ["approved", "rejected", "cancelled"],
        "approved": ["in_transit", "received", "refunded", "cancelled"],
        "in_transit": ["received", "cancelled"],
        "received": ["inspected", "refunded"],
        "inspected": ["refunded"],
        "refunded": [],
        "rejected": [],
        "cancelled": [],
    },
    "editable_states": ["draft"],
}

# Shipped default for the PURCHASE RETURN lifecycle — rows in
# `purchase_orders` with order_kind='return': goods going BACK to a vendor.
# Mirror-image of the sales return with the transit leg outbound; the
# vendor's money coming back is a payment document, `refunded` the marker.
DEFAULT_PURCHASE_RETURN_MACHINE: dict = {
    "initial": "draft",
    "states": [
        "draft", "submitted", "approved", "rejected",
        "shipped", "refunded", "cancelled",
    ],
    "transitions": {
        "draft": ["submitted", "cancelled"],
        "submitted": ["approved", "rejected", "cancelled"],
        "approved": ["shipped", "refunded", "cancelled"],
        "shipped": ["refunded"],
        "refunded": [],
        "rejected": [],
        "cancelled": [],
    },
    "editable_states": ["draft"],
}


# Shipped default for the shipment lifecycle — one freight leg, one machine
# for BOTH directions (the invoice precedent): draft → packed → shipped →
# received, where `received` means "arrived at the destination" — the
# customer's hands outbound, our dock inbound. OFBiz keeps two status sets
# (SHIPMENT_/PURCH_SHIP_); we keep one vocabulary and let the tenant rename
# or extend (in_transit, delivered, parcel collection…) in a sentence. The stock effect
# is NOT a state: /post-stock bridges to the inventory ledger exactly once,
# whatever the status says — the same money/goods-as-facts stance as
# invoice `paid`.
DEFAULT_SHIPMENT_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "packed", "shipped", "received", "cancelled"],
    "transitions": {
        "draft": ["packed", "shipped", "cancelled"],
        "packed": ["shipped", "cancelled"],
        "shipped": ["received"],
        "received": [],
        "cancelled": [],
    },
    "editable_states": ["draft", "packed"],
}


# Shipped default for the builtin invoice lifecycle, shared by both directions
# (OFBiz keeps one status vocabulary across sales and purchase invoices too).
# `submitted` is invoice request on the sales side and awaiting verification on the purchase side.
#
# `paid` is a FLOW MARKER, not the settlement truth: how much is actually
# settled is `applied_amount` against the payment-application ledger, and a
# partly-paid invoice deliberately has no state of its own — the same stance
# that keeps partial receiving out of the purchase-order machine. Tenants who
# never chase payment status can prune it.
DEFAULT_INVOICE_MACHINE: dict = {
    "initial": "draft",
    "states": [
        "draft", "submitted", "returned", "issued",
        "paid", "written_off", "void", "cancelled",
    ],
    "transitions": {
        "draft": ["submitted", "cancelled"],
        "submitted": ["issued", "returned", "cancelled"],
        "returned": ["submitted", "cancelled"],
        "issued": ["paid", "written_off", "void"],
        "paid": [],
        "written_off": [],
        "void": [],
        "cancelled": [],
    },
    "editable_states": ["draft", "returned"],
}

# Shipped default for the builtin payment lifecycle. The approval half is here
# for outbound payments — payment approval is the most-approved document there is — and
# an inbound receipt simply gets created at `paid`, since create accepts any
# declared state in every family. `void` after `paid` covers a bounced or
# recalled transfer; the applications it carried are reversed by counter-entry,
# never by deleting the ledger rows.
DEFAULT_PAYMENT_MACHINE: dict = {
    "initial": "draft",
    "states": [
        "draft", "submitted", "approved", "rejected", "returned",
        "paid", "cancelled", "void",
    ],
    "transitions": {
        "draft": ["submitted", "cancelled"],
        "submitted": ["approved", "rejected", "returned", "cancelled"],
        "returned": ["submitted", "cancelled"],
        "approved": ["paid", "cancelled"],
        "paid": ["void"],
        "rejected": [],
        "cancelled": [],
        "void": [],
    },
    "editable_states": ["draft", "returned"],
}


# Shipped defaults for the sales pipeline. No approval half in either: a
# lead is qualified by the salesperson's judgment and an opportunity is won
# by the customer's signature, neither of which is a review step. States are
# the tenant's vocabulary as everywhere — rename or extend freely; the one
# server-written state is the lead's `converted` (the conversion bridge
# lands there), anchored by ROLE so renaming it keeps the bridge working.
DEFAULT_LEAD_MACHINE: dict = {
    "initial": "new",
    "states": ["new", "contacted", "qualified", "converted", "disqualified"],
    "transitions": {
        "new": ["contacted", "qualified", "disqualified"],
        "contacted": ["qualified", "disqualified"],
        "qualified": ["converted", "disqualified"],
        # a dead lead may come back to life — funding returns six months later
        "disqualified": ["contacted"],
        "converted": [],
    },
    "editable_states": ["new", "contacted", "qualified"],
}

# Shipped default for a marketing campaign — a trade fair, a webinar, a
# mailing. Not personal (marketing runs it for everyone) and approval-free:
# one functional grant files and advances. Its worth is read from the leads
# and opportunities that name it, never stored on it.
DEFAULT_CAMPAIGN_MACHINE: dict = {
    "initial": "planned",
    "states": ["planned", "active", "completed", "cancelled"],
    "transitions": {
        "planned": ["active", "cancelled"],
        "active": ["completed", "cancelled"],
        "completed": [],
        "cancelled": [],
    },
    "editable_states": ["planned", "active"],
}

# Shipped default for a scheduled event — a visit, a meeting, a demo. It
# is planned, then it happened or it did not; what was said is the
# activity logged from it, not a state of the event.
DEFAULT_EVENT_MACHINE: dict = {
    "initial": "planned",
    "states": ["planned", "held", "cancelled"],
    "transitions": {
        "planned": ["held", "cancelled"],
        "held": [],
        "cancelled": ["planned"],
    },
    "editable_states": ["planned"],
}

DEFAULT_OPPORTUNITY_MACHINE: dict = {
    "initial": "open",
    "states": ["open", "quoting", "negotiating", "won", "lost"],
    "transitions": {
        "open": ["quoting", "negotiating", "won", "lost"],
        "quoting": ["negotiating", "won", "lost"],
        "negotiating": ["won", "lost"],
        "won": [],
        "lost": [],
    },
    "editable_states": ["open", "quoting", "negotiating"],
}

# Shipped default for the picking run. Warehouse work like the shipment:
# no approval half, one functional grant files and advances. `picked` is
# the handoff point — the shipment copies the lines and the stock posts
# there; `completed` closes the run after the goods left.
DEFAULT_PICKLIST_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "picking", "picked", "completed", "cancelled"],
    "transitions": {
        "draft": ["picking", "cancelled"],
        "picking": ["picked", "cancelled"],
        "picked": ["completed", "cancelled"],
        "completed": [],
        "cancelled": [],
    },
    # picked_quantity is recorded WHILE picking, so lines stay editable there
    "editable_states": ["draft", "picking"],
}

# Shipped default for contracts. Signing is a fact the desk records, not a
# review step the server owns: one functional grant files and advances,
# and a tenant that wants review before signing says so in its workflow
# definition and works it as todos and approval facts against the
# contract. `signed` is a literal-name stamp (signed_at), the shipment
# convention; `active` is when it governs, `expired`/`terminated` how it
# ends.
DEFAULT_CONTRACT_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "negotiating", "signed", "active", "expired", "terminated", "cancelled"],
    "transitions": {
        "draft": ["negotiating", "signed", "cancelled"],
        "negotiating": ["draft", "signed", "cancelled"],
        "signed": ["active", "terminated"],
        "active": ["expired", "terminated"],
        "expired": [],
        "terminated": [],
        "cancelled": [],
    },
    "editable_states": ["draft", "negotiating"],
}

# Shipped default for a budget (plan docs/plans/budgets-2026-10-27.md). Its
# figures move only through posted budget changes; the header's life is
# whether spending is collected against it: active collects, frozen pauses
# while finance reviews, closed is final.
DEFAULT_BUDGET_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "active", "frozen", "closed"],
    "transitions": {
        "draft": ["active"],
        "active": ["frozen", "closed"],
        "frozen": ["active", "closed"],
        "closed": [],
    },
    "editable_states": ["draft"],
}

# Shipped default for a change to a budget's plan. `draft -> posted` is the
# small business's path: the owner sets the plan and posts it. A workspace
# that wants changes approved drops that transition from its own machine and
# routes them `draft -> submitted -> approved -> posted` under its approval
# flow. Reaching `posted` (by role) is what writes the ledger.
DEFAULT_BUDGET_CHANGE_MACHINE: dict = {
    "initial": "draft",
    "states": ["draft", "submitted", "approved", "returned", "rejected", "posted", "cancelled"],
    "transitions": {
        "draft": ["submitted", "posted", "cancelled"],
        "submitted": ["approved", "returned", "rejected"],
        "returned": ["submitted", "cancelled"],
        "approved": ["posted", "cancelled"],
        "rejected": [],
        "posted": [],
        "cancelled": [],
    },
    "editable_states": ["draft", "returned"],
}

# Fallback statuses for custom business object types without a machine —
# the pre-existing free mode.
DEFAULT_BUSINESS_OBJECT_STATES = {"open", "in_review", "approved", "rejected", "archived"}

# One row per builtin lifecycle: the shipped default machine, and the anchor
# states its endpoints rely on (POST .../submit targets "submitted", new
# documents start at "draft"). The purchase order has no submit endpoint but
# keeps the same anchors — its machine still starts at draft and the console
# and skills lean on those two names existing.
BUILTIN_MACHINES: dict[str, dict] = {
    "budget": DEFAULT_BUDGET_MACHINE,
    "budget_change": DEFAULT_BUDGET_CHANGE_MACHINE,
    "timesheet_header": DEFAULT_TIMESHEET_MACHINE,
    "employee_leave": DEFAULT_LEAVE_MACHINE,
    "expense_claim": DEFAULT_EXPENSE_MACHINE,
    "purchase_request": DEFAULT_PURCHASE_MACHINE,
    "sales_quotation": DEFAULT_QUOTATION_MACHINE,
    "sales_order": DEFAULT_ORDER_MACHINE,
    "purchase_order": DEFAULT_PURCHASE_ORDER_MACHINE,
    # kind-split types: rows live in the order tables under order_kind
    # ='return', with their own lifecycle — see KIND_SPLIT_MACHINE_TYPES
    "sales_return": DEFAULT_SALES_RETURN_MACHINE,
    "purchase_return": DEFAULT_PURCHASE_RETURN_MACHINE,
    "shipment": DEFAULT_SHIPMENT_MACHINE,
    "picklist": DEFAULT_PICKLIST_MACHINE,
    "contract": DEFAULT_CONTRACT_MACHINE,
    "lead": DEFAULT_LEAD_MACHINE,
    "opportunity": DEFAULT_OPPORTUNITY_MACHINE,
    "campaign": DEFAULT_CAMPAIGN_MACHINE,
    "event": DEFAULT_EVENT_MACHINE,
    "invoice": DEFAULT_INVOICE_MACHINE,
    "payment": DEFAULT_PAYMENT_MACHINE,
}
# one machine per document family and per kind-split type — the family list
# is app/core/entity_types.py's; a family added there without a machine here
# fails at import, not at month-end
assert set(BUILTIN_MACHINES) == set(DOCUMENT_ENTITY_TYPES) | set(KIND_SPLIT_MACHINE_TYPES), (
    set(BUILTIN_MACHINES) ^ (set(DOCUMENT_ENTITY_TYPES) | set(KIND_SPLIT_MACHINE_TYPES))
)
# What the SERVER needs from a machine, named by ROLE rather than by state
# name. State names are the tenant's vocabulary — a workspace may call the
# post-approval invoice state `approved` instead of `issued`, start claims at
# `open` instead of `draft` — and the server has no business freezing their
# words. What it does need is to find its own anchor points inside whatever
# vocabulary the tenant chose:
#
#   submitted — where POST /{family}/submit lands a document (every family)
#   issued    — an invoice that is live and settleable, past any approval:
#               issued_at stamps on entering it, reimbursement invoices
#               arrive in it
#   paid      — a payment that has actually moved: paid_at stamps on it
#
# A machine says nothing → each role resolves to its own name (the shipped
# machines all use role names as state names, so every existing tenant
# machine keeps working untouched). A machine that renames a state carries a
# `roles` map pointing the role at the new name:
#
#   {"states": ["draft", "submitted", "approved", ...],
#    "roles": {"issued": "approved"}, ...}
#
# The previous anchor ({"required_states": {"draft", "submitted"}, initial ==
# "draft"}) enforced the NAMES, which made renaming impossible by validation
# — and left `issued` unanchored, so renaming IT passed validation and then
# broke the reimbursement route at runtime.
STATE_ROLES: dict[str, tuple[str, ...]] = {
    object_type: ("submitted",) for object_type in BUILTIN_MACHINES
}
STATE_ROLES["invoice"] = ("submitted", "issued")
# revising a quotation steps the source aside, and /send marks it delivered —
# the server writes both states. `accepted` it only reads: an order may fulfil
# a quotation on that branch of the machine, and no other finished one
STATE_ROLES["sales_quotation"] = ("submitted", "superseded", "sent", "accepted")
STATE_ROLES["payment"] = ("submitted", "paid")
# where money starts to count (counted_states): read by aging, statements,
# budgets and contract execution. A machine that renames one of these maps
# it, or the reads refuse — they never guess wider (FIN-05)
STATE_ROLES["expense_claim"] = ("submitted", "approved")
STATE_ROLES["purchase_request"] = ("submitted", "approved")
STATE_ROLES["sales_return"] = ("submitted", "approved")
STATE_ROLES["purchase_order"] = ("submitted", "confirmed")
# a timesheet's hours are recorded from approval on; before that they are
# pending, and a rejected sheet's never count
STATE_ROLES["timesheet_header"] = ("submitted", "approved")
# the server writes `confirmed` when no human node stands between submit and
# fulfilment, and `cancelled` when a replacement order supersedes one — both
# were resolved by role at runtime without being listed here, so a rename
# passed validation and then 422ed in the middle of a confirmation
STATE_ROLES["sales_order"] = ("submitted", "confirmed", "cancelled")
# a shipment is never submitted-for-approval: the warehouse records it and
# moves it; the server writes none of its states by role
STATE_ROLES["shipment"] = ()
# picking is warehouse work too: recorded and advanced, never submitted
STATE_ROLES["picklist"] = ()
# a contract is never submitted-for-approval by the server: signing is
# recorded, review is the tenant's own todos and approval facts
STATE_ROLES["contract"] = ()
# a budget is never submitted; its figures move through its changes. The
# server reads two states: `active` takes new tags and stamps activated_at,
# `closed` stops the plan moving
STATE_ROLES["budget"] = ("active", "closed")
# reaching `posted` writes the plan ledger, whatever the workspace calls it
STATE_ROLES["budget_change"] = ("submitted", "posted")
# the pipeline has no submit: the salesperson records and advances their own.
# The lead keeps one anchor — the conversion bridge writes `converted` — and
# the opportunity writes none: won/lost are the salesperson's PATCH, and
# closed_at stamps on the literal names (the shipment convention: renamed
# states move without stamping, and the fact is PATCHed by whoever knows it)
STATE_ROLES["lead"] = ("converted",)
# no state of a deal is written by the server; `won` is read, by the funnel
STATE_ROLES["opportunity"] = ("won",)
# a campaign has no server anchor: nothing is written to it by a bridge
STATE_ROLES["campaign"] = ()
# the log bridge (/events/{id}/log) lands the event in `held`
STATE_ROLES["event"] = ("held",)


def state_for_role(machine: dict, object_type: str, role: str) -> str:
    """The tenant's name for one of the server's anchor states.

    Raises with the exact fix when the machine cannot answer, because the
    caller is mid-request and "the machine is wrong" without saying HOW is a
    dead end for the admin reading the error.
    """
    name = (machine.get("roles") or {}).get(role, role)
    if name not in set(machine.get("states", ())):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"this workspace's {object_type} machine has no state for the "
                f"{role!r} role: neither a state named {role!r} nor a "
                f'`"roles": {{"{role}": "<your name for it>"}}` entry. '
                "Add the role mapping to the machine to use your own state name"
            ),
        )
    return name


# the ledger reasons a tenant-defined stock document may post under: goods
# that moved for a reason no builtin document carries. The reservation pair
# and the opening/count reasons stay with the bridges that own them.
STOCK_DOCUMENT_REASONS = frozenset(
    {"received", "issued", "returned", "adjustment", "damaged", "transfer", "production", "other"}
)
# account-ledger reasons that have their own door and may not be posted by a
# tenant-defined account document: money moves through payments, expiry
# through the sweep, opening balances through the account's creation
RESERVED_ACCOUNT_REASONS = frozenset({"deposit", "charge", "refund", "expired", "initial", "import_initial",
                                      "redemption_reversed"})


def ensure_valid_state_machine(machine: dict, *, entity_kind: str, object_type: str) -> None:
    def fail(detail: str) -> None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"invalid state_machine: {detail}",
        )

    states = machine.get("states")
    if not isinstance(states, list) or not states or not all(isinstance(s, str) and s for s in states):
        fail("states must be a non-empty list of strings")
    state_set = set(states)
    if len(state_set) != len(states):
        fail("states contains duplicates")
    initial = machine.get("initial")
    if initial not in state_set:
        fail("initial must be one of states")
    transitions = machine.get("transitions")
    if not isinstance(transitions, dict):
        fail("transitions must be an object mapping state -> [states]")
    for from_state, to_states in transitions.items():
        if from_state not in state_set:
            fail(f"transition source {from_state!r} is not a declared state")
        if not isinstance(to_states, list) or not all(t in state_set for t in to_states):
            fail(f"transition targets of {from_state!r} must be declared states")
    editable = machine.get("editable_states", [])
    if not isinstance(editable, list) or not all(e in state_set for e in editable):
        fail("editable_states must be a list of declared states")
    roles = machine.get("roles", {})
    if not isinstance(roles, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in roles.items()
    ):
        fail("roles must map role names to state names")
    for role, target in roles.items():
        if target not in state_set:
            fail(f"roles[{role!r}] names {target!r}, which is not a declared state")
    effect = machine.get("stock_effect")
    if effect is not None:
        # a tenant-defined stock document: write-off document, stock-transfer document, loan document, production-receipt document.
        # The definition names the ledger reason its lines post under and
        # the state in which posting is allowed — the tenant's approval
        # state, whatever they call it. Builtin documents post through their
        # own bridges (shipments, purchase receipt, the count import).
        if entity_kind != "business_object":
            fail("stock_effect belongs to a business object type; builtin documents post stock through their own bridges")
        if not isinstance(effect, dict):
            fail("stock_effect must be an object {reason, state}")
        if effect.get("reason") not in STOCK_DOCUMENT_REASONS:
            fail(f"stock_effect.reason must be one of {sorted(STOCK_DOCUMENT_REASONS)}")
        if effect.get("state") not in state_set:
            fail("stock_effect.state must be one of states — the state whose entry lets the lines post")
    account = machine.get("account_effect")
    if account is not None:
        # a tenant-defined account document: points-award document, points-redemption document, balance-adjustment document,
        # transfer document. It names the account-ledger reason its lines post under
        # (from the tenant's billing_account_entry_reason vocabulary, checked
        # at posting) and the state that posts.
        if entity_kind != "business_object":
            fail("account_effect belongs to a business object type")
        if not isinstance(account, dict) or not isinstance(account.get("reason"), str) or not account.get("reason"):
            fail("account_effect must be an object {reason, state}")
        if account["reason"] in RESERVED_ACCOUNT_REASONS:
            fail(f"account_effect.reason {account['reason']!r} has its own door (payments, the expiry sweep, the account's opening balance, restore-points)")
        if account.get("state") not in state_set:
            fail("account_effect.state must be one of states — the state whose entry lets the lines post")
    if entity_kind == "builtin":
        required = STATE_ROLES.get(object_type)
        if required is None:
            fail(f"unknown builtin entity {object_type!r}")
        unknown = set(roles) - set(required)
        if unknown:
            fail(
                f"builtin {object_type} has no {sorted(unknown)} role — "
                f"it anchors {sorted(required)}"
            )
        # every role must RESOLVE — to its own name or through the map. This
        # is what replaced requiring the names themselves: rename freely, but
        # tell the server where its anchors went.
        for role in required:
            if roles.get(role, role) not in state_set:
                fail(
                    f"the {role!r} role resolves to no state: rename it with "
                    f'`"roles": {{"{role}": "<state>"}}` or keep a state named {role!r}'
                )


# A voided or cancelled document never happened. No machine role marks
# these, so they are matched by the shipped names; a tenant that renames
# them keeps them out by never reaching them from the anchors below.
NEVER_HAPPENED = frozenset({"void", "cancelled"})


def states_reached_from(machine: dict, start: str | None) -> frozenset[str]:
    """`start` and every state reachable from it, minus the ones that
    never happened. With no `start`, every state past the initial one."""
    if start is None:
        reached = set(machine.get("states", ())) - {machine.get("initial")}
    else:
        reached, todo = set(), [start]
        while todo:
            state = todo.pop()
            if state not in reached:
                reached.add(state)
                todo.extend(machine.get("transitions", {}).get(state, ()))
    return frozenset(reached - NEVER_HAPPENED)


def counted_states(db: Session, tenant_id: str, object_type: str) -> frozenset[str]:
    """The states in which a document's money counts as having happened —
    read by contract execution (review 2026-10-24, finding 2) and by budget
    consumption (plan 2026-10-27): an order from its confirmation on (a draft
    or one still in approval is not yet ordered), an invoice from its issue
    on, a payment only where money has moved, a claim or a request from its
    approval on. Found by role where the machine has one, by the shipped
    name otherwise."""
    machine = get_builtin_machine(db, tenant_id, object_type)
    if object_type == "invoice":
        return states_reached_from(machine, state_for_role(machine, "invoice", "issued"))
    if object_type == "payment":
        return frozenset({state_for_role(machine, "payment", "paid")})
    if object_type == "sales_order":
        return states_reached_from(machine, state_for_role(machine, "sales_order", "confirmed"))
    # a customer return is owed back from its approval on (plan
    # statements-and-aging §11); before that it is only asked for
    # by role, so a renamed approval state is followed through the machine's
    # `roles` map. A machine that neither keeps the name nor maps it is
    # refused with the fix: falling back to "every state past the first"
    # would count rejected and pending documents as having happened (FIN-05)
    named = {"purchase_order": "confirmed", "expense_claim": "approved", "purchase_request": "approved",
             "sales_return": "approved", "timesheet_header": "approved"}
    role = named.get(object_type)
    if role is not None:
        return states_reached_from(machine, state_for_role(machine, object_type, role))
    return states_reached_from(machine, None)


def get_definition(
    db: Session, tenant_id: str, entity_kind: str, object_type: str
) -> ObjectTypeDefinition | None:
    return db.scalar(
        select(ObjectTypeDefinition).where(
            ObjectTypeDefinition.tenant_id == tenant_id,
            ObjectTypeDefinition.entity_kind == entity_kind,
            ObjectTypeDefinition.object_type == object_type,
            ObjectTypeDefinition.status == "active",
        )
    )


def get_builtin_machine(db: Session, tenant_id: str, object_type: str) -> dict:
    """The tenant's edited machine for a builtin lifecycle, else the shipped
    default. One function for every builtin — the object_type string is the
    whole difference between the families."""
    definition = get_definition(db, tenant_id, "builtin", object_type)
    if definition is not None and definition.state_machine:
        return definition.state_machine
    return BUILTIN_MACHINES[object_type]


def get_business_object_machine(db: Session, tenant_id: str, object_type: str) -> dict | None:
    definition = get_definition(db, tenant_id, "business_object", object_type)
    if definition is not None and definition.state_machine:
        return definition.state_machine
    return None


def validate_transition(machine: dict, current: str, new: str, *, subject: str) -> None:
    """409 on illegal transitions. A current state unknown to the machine
    (definition changed under live objects) may move to any declared state so
    records never get stuck."""
    if new == current:
        return
    states = set(machine.get("states", ()))
    if new not in states:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{subject}: {new!r} is not a state of the configured state machine",
        )
    if current not in states:
        return
    allowed = machine.get("transitions", {}).get(current, [])
    if new not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{subject}: illegal transition {current!r} -> {new!r} (allowed: {sorted(allowed)})",
        )


def is_terminal_state(machine: dict, state: str) -> bool:
    """True when the machine allows nothing to follow this state.

    The server is not allowed an opinion about what a workspace's state NAMES
    mean — void, cancelled, discarded and completed are the tenant's vocabulary, and
    `leave-no-orphan-work.md` says so in as many words. It does not need one.
    A state with no outgoing transitions is a statement the tenant's own
    machine makes: nothing further happens to a document here. That is enough
    to know the open work items pointing at it cannot be done.

    A state the machine has never heard of is NOT terminal — `validate_transition`
    deliberately lets such a document move anywhere so it never gets stuck, and
    a state that can still move is not an ending.
    """
    transitions = machine.get("transitions", {})
    if state not in transitions:
        return False
    return not transitions[state]


def validate_business_object_status(
    db: Session, tenant_id: str, object_type: str, *, current: str | None, new: str
) -> None:
    """Create (current=None): any declared state is acceptable — agents may
    record facts that are already mid-flow. Update: transition must be legal."""
    machine = get_business_object_machine(db, tenant_id, object_type)
    if machine is None:
        if new not in DEFAULT_BUSINESS_OBJECT_STATES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"status must be one of {sorted(DEFAULT_BUSINESS_OBJECT_STATES)} for types without a state machine",
            )
        return
    if current is None:
        if new not in set(machine.get("states", ())):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"status {new!r} is not a state of the '{object_type}' state machine",
            )
        return
    validate_transition(machine, current, new, subject=f"business_object '{object_type}'")


def validate_status_filter(
    db: Session, tenant_id: str, object_type: str, status_filter: str | None
) -> None:
    """Reject a `?status=` this tenant's machine does not declare.

    Only `draft` and `submitted` are anchored (BUILTIN_ANCHORS); every other
    name is the shipped default and the tenant may rename it. Filtering on a
    name that no longer exists used to return 200 with zero rows — which reads
    as "nothing to do", not "you asked the wrong question". An agent then tells
    its principal there are no orders in transit while three sit in
    `in_delivery`.

    A status outside the machine can never match a row, so refusing it loses
    no legitimate query and turns a silent wrong answer into a loud one that
    names the states this tenant actually uses.
    """
    if status_filter is None:
        return
    # a kind-split listing (orders AND returns in one table) may span two
    # machines: pass the tuple, and the vocabulary is their union
    types = (object_type,) if isinstance(object_type, str) else tuple(object_type)
    states: set[str] = set()
    for machine_type in types:
        states |= set(get_builtin_machine(db, tenant_id, machine_type).get("states", ()))
    if status_filter not in states:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"unknown status {status_filter!r} for {' / '.join(types)}; "
                f"this workspace uses: {', '.join(sorted(states))}"
            ),
        )


def validate_business_object_status_filter(
    db: Session, tenant_id: str, object_type: str | None, status_filter: str | None
) -> None:
    """Same guard for custom objects. Without an `object_type` the query spans
    types with different machines, so there is nothing to check it against."""
    if status_filter is None or object_type is None:
        return
    machine = get_business_object_machine(db, tenant_id, object_type)
    states = set(machine["states"]) if machine else DEFAULT_BUSINESS_OBJECT_STATES
    if status_filter not in states:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"unknown status {status_filter!r} for {object_type}; "
                f"this workspace uses: {', '.join(sorted(states))}"
            ),
        )


def editable_states(machine: dict, object_type: str) -> set[str]:
    """Which states allow editing the document's lines. A tenant machine
    that omits editable_states falls back to the shipped default machine's
    own list — one source of truth per family (the purchase order's default
    has no returned half, so its fallback is just draft)."""
    fallback = BUILTIN_MACHINES[object_type]["editable_states"]
    return set(machine.get("editable_states", fallback))

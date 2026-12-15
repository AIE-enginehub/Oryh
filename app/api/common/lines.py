"""The line-item families and everything a line write shares: build, audit, archive.

Part of app/api/common — see its __init__ for the whole shared core.
"""

from __future__ import annotations

from decimal import Decimal

from fastapi import (
    HTTPException,
    status,
)
from sqlalchemy import (
    select,
)
from sqlalchemy.orm import Session

from app.api.deps import (
    enforce_member_employee,
    require_permission,
)
from app.core.business_date import business_today
from app.core.line_math import derive_line_amount
from app.models import (
    ApprovalRecord,
    Attachment,
    Employee,
    PriceRule,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseRequest,
    PurchaseRequestItem,
    SalesOrder,
    SalesOrderItem,
    SalesOrderItemAttribution,
    SalesQuotation,
    SalesQuotationItem,
    Todo,
)
from app.schemas import (
    PurchaseOrderItemRead,
    PurchaseRequestItemRead,
    SalesOrderItemAttributionRow,
    SalesOrderItemRead,
    SalesQuotationItemRead,
)
from app.services import price_rules as price_rule_matching
from app.services.audit import (
    record_audit,
)
from datetime import (
    datetime,
    timezone,
)
from fastapi import (
    Response,
)
from app.api.deps import (
    Actor,
)
from app.api.common.core import (
    ListFilters,
    envelope,
    get_scoped_or_404,
    list_rows,
    require_master_data_manage,
)
from app.api.common.charging import (
    recheck_charged_document,
)
from app.api.common.catalog import (
    catalog_list_price,
    normalize_product_context,
)
from app.api.common.documents import (
    DOCUMENT_FAMILIES,
    ItemFamily,
    _purchase_request_item_for_po_link,
    _sales_order_item_for_link,
    ensure_document_editable,
    get_active_document_or_404,
    get_live_or_404,
    require_live_line,
)

ITEM_FAMILIES: dict[type, ItemFamily] = {
    SalesQuotationItem: ItemFamily(
        SalesQuotation, "quotation_id", "quotation.submit_own", True, SalesQuotationItemRead,
        ("line_no", "tax_rate", "is_gift", "lead_time", "price_rule_id"), capture_list_price=True,
        list_order=lambda m: (m.line_no.asc().nulls_last(), m.created_at.desc()),
    ),
    SalesOrderItem: ItemFamily(
        SalesOrder, "order_id", "order.submit_own", True, SalesOrderItemRead,
        ("line_no", "tax_rate", "is_gift", "promised_date", "original_order_item_id", "price_rule_id"),
        capture_list_price=True,
        list_order=lambda m: (m.line_no.asc().nulls_last(), m.created_at.desc()),
        parent_number="order_no",
    ),
    PurchaseOrderItem: ItemFamily(
        PurchaseOrder, "po_id", "purchase_order.manage", False, PurchaseOrderItemRead,
        ("line_no", "tax_rate", "promised_date", "budget_line_id"),
        link_field="purchase_request_item_id", link_validator=_purchase_request_item_for_po_link,
        list_order=lambda m: (m.line_no.asc().nulls_last(), m.created_at.asc(), m.id.asc()),
    ),
    PurchaseRequestItem: ItemFamily(
        PurchaseRequest, "request_id", "purchase.submit_own", True, PurchaseRequestItemRead,
        ("budget_line_id",),
        link_field="sales_order_item_id", link_validator=_sales_order_item_for_link,
        list_order=lambda m: (m.created_at.desc(),),
    ),
}


def employee_names(db: Session, tenant_id: str, ids) -> dict[str, str]:
    """id → name for the employees named, one query."""
    wanted = {value for value in ids if value}
    if not wanted:
        return {}
    return dict(
        db.execute(
            select(Employee.id, Employee.name).where(
                Employee.tenant_id == tenant_id, Employee.id.in_(wanted)
            )
        ).all()
    )


def with_employee_names(db: Session, tenant_id: str, rows: list[dict]) -> list[dict]:
    """`employee_name` beside `employee_id` on rows that carry one — read live,
    never stored, so a renamed person reads under the current name. One query
    per page: an agent confirming who filed a timesheet spent three calls per
    document on this before the name travelled with the record."""
    names = employee_names(db, tenant_id, (row.get("employee_id") for row in rows))
    for row in rows:
        row["employee_name"] = names.get(row.get("employee_id"))
    return rows


def with_employee_name(db: Session, tenant_id: str, row: dict) -> dict:
    return with_employee_names(db, tenant_id, [row])[0]


def reads_with_employee_names(db: Session, tenant_id: str, read_model, rows) -> list[dict]:
    """A list's `render`: the read model's dump, plus the employee's name."""
    return with_employee_names(
        db, tenant_id, [read_model.model_validate(row).model_dump(by_alias=True) for row in rows]
    )


def named_read(db: Session, tenant_id: str, read_model, instance) -> dict:
    """One record's read, plus the employee's name."""
    return with_employee_name(db, tenant_id, read_model.model_validate(instance).model_dump(by_alias=True))


def _item_read(family: ItemFamily, item) -> dict:
    return family.read_model.model_validate(item).model_dump(by_alias=True)


def item_reads(db: Session, family: ItemFamily, rows) -> list[dict]:
    """Lines as dicts, each carrying its document's number when the family
    has one (`order_no` on an order line). A list of lines showed the order
    as a UUID, and a reader asked for it by number fetched every parent."""
    reads = [_item_read(family, row) for row in rows]
    if family.parent_number is None or not reads:
        return reads
    parent = family.parent_model
    ids = {read[family.parent_field] for read in reads}
    numbers = dict(
        db.execute(
            select(parent.id, getattr(parent, family.parent_number)).where(parent.id.in_(ids))
        ).all()
    )
    for read in reads:
        read[family.parent_number] = numbers.get(read[family.parent_field])
    return reads


def _item_write_gate(db: Session, actor: Actor, family: ItemFamily, parent_id: str):
    parent = get_active_document_or_404(db, family.parent_model, actor.tenant_id, parent_id)
    # Every write that changes a document's lines holds the document's row
    # for the rest of the transaction — the same lock `/save` takes — so a
    # line written while a whole-document save is restating the lines, or
    # while the state is moving past editable, waits and then re-reads the
    # state it is judged by (review 2026-10-10, R04). SQLite ignores the
    # clause; PostgreSQL serialises on it.
    parent = db.scalar(
        select(family.parent_model)
        .where(family.parent_model.id == parent.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    ensure_document_editable(db, parent)
    if family.owner_checked:
        enforce_member_employee(actor, parent.employee_id)
    return parent


def list_items(
    db: Session, tenant_id: str, model, filters: dict[str, str | None], *, where=(),
    pagination: tuple[int, int] | None = None, sort: str | None = None, extra: ListFilters | None = None,
) -> dict:
    """One list shape for every line family: live lines of live documents,
    equality filters, the family's own ordering. `where` carries the odd
    filter that is not an equality on the line's own column."""
    family = ITEM_FAMILIES[model]
    stmt = (
        select(model)
        .join(family.parent_model, getattr(model, family.parent_field) == family.parent_model.id)
        .where(
            model.tenant_id == tenant_id,
            model.deleted_at.is_(None),
            family.parent_model.deleted_at.is_(None),
            *where,
        )
    )
    return list_rows(
        db, stmt,
        filters={getattr(model, column): value for column, value in filters.items()},
        order_by=family.list_order(model),
        pagination=pagination,
        sort=sort,
        render=lambda rows: item_reads(db, family, rows),
        extra=extra,
    )



def dry_run_readback(db: Session, document, read_model, rows, row_model, key: str, extra: dict | None = None):
    """What a validate-only create would have returned, then nothing written.

    Rendered BEFORE the rollback, while the flushed rows still carry their
    ids and defaults, so the caller sees the exact shape a real write gives
    — minus the ids surviving. The envelope says so in `meta`. One helper
    for every document family: the agent's alternative was write, fail, fix,
    write again, with the person waiting through each round."""
    db.flush()
    data = read_model.model_validate(document).model_dump(by_alias=True)
    data[key] = [row_model.model_validate(row).model_dump(by_alias=True) for row in rows]
    for name, value in (extra or {}).items():
        data[name] = value
    db.rollback()
    return {"data": data, "meta": {"validate_only": True, "written": False}}


def require_share_amounts_fit(line_amount, amounts) -> None:
    """Explicit share amounts are parts of the line: each runs the line's way,
    and together they are no more than the line (FIN-06). Two shares of 80 on
    a 100 line say more than happened; the server refuses rather than scale
    them to fit."""
    if not amounts:
        return
    line = Decimal(str(line_amount or 0))
    parts = [Decimal(str(a)) for a in amounts]
    if any(part and line and (part > 0) != (line > 0) for part in parts):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"an attribution share_amount runs the other way from the line's amount ({line})",
        )
    total = sum(parts, Decimal(0))
    if abs(total) > abs(line) + Decimal("0.005"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(f"attribution share_amount total ({total}) is more than the line's amount ({line}) — "
                    "the shares credit more than was sold; restate them"),
        )


def replace_sales_order_item_attributions(
    db: Session,
    tenant_id: str,
    item: SalesOrderItem,
    rows,
) -> list[SalesOrderItemAttribution]:
    """Atomically validate and replace all live staff attributions on a sales
    order item. Enforces employee existence, status/employee pairing,
    per-employee and unattributed uniqueness, total share_ratio <= 1, and
    explicit share amounts that fit the line."""
    seen_employees: set[str] = set()
    seen_unattributed = False
    ratio_sum = 0.0
    prepared: list[dict] = []
    for raw_row in rows:
        row = SalesOrderItemAttributionRow.model_validate(raw_row) if isinstance(raw_row, dict) else raw_row
        attr_status = row.attribution_status or ("attributed" if row.employee_id else "unattributed")
        if attr_status == "attributed":
            if not row.employee_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="an attributed share requires employee_id",
                )
            if row.employee_id in seen_employees:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"duplicate attribution for employee_id {row.employee_id}",
                )
            get_scoped_or_404(db, Employee, tenant_id, row.employee_id)
            seen_employees.add(row.employee_id)
        else:
            if row.employee_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="an unattributed share cannot specify employee_id",
                )
            if seen_unattributed:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="at most one unattributed share is allowed per order item",
                )
            seen_unattributed = True
        ratio_sum += float(row.share_ratio)
        if ratio_sum > 1.0001:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"attribution share_ratio total ({ratio_sum:.6f}) cannot exceed 1",
            )
        eligible = (attr_status == "attributed") if row.eligible_for_ranking is None else bool(row.eligible_for_ranking)
        prepared.append({
            "employee_id": row.employee_id,
            "attribution_status": attr_status,
            "share_ratio": row.share_ratio,
            "share_amount": row.share_amount,
            "eligible_for_ranking": eligible,
            "role": row.role,
            "notes": row.notes,
            "metadata_jsonb": row.metadata,
        })

    require_share_amounts_fit(item.amount, [entry["share_amount"] for entry in prepared
                                            if entry["share_amount"] is not None])

    now = datetime.now(timezone.utc)
    existing = db.scalars(
        select(SalesOrderItemAttribution).where(
            SalesOrderItemAttribution.tenant_id == tenant_id,
            SalesOrderItemAttribution.order_item_id == item.id,
            SalesOrderItemAttribution.deleted_at.is_(None),
        )
    ).all()
    for old in existing:
        old.deleted_at = now
    if existing:
        db.flush()

    created: list[SalesOrderItemAttribution] = []
    for entry in prepared:
        attr = SalesOrderItemAttribution(
            tenant_id=tenant_id,
            order_item_id=item.id,
            **entry,
        )
        db.add(attr)
        created.append(attr)
    if created:
        db.flush()
    return created


def validate_return_total_amount(order_kind: str | None, total_amount: float | None) -> None:
    """Return documents carry non-positive header totals so net sums across
    orders and returns subtract returns without sign-flipping by kind."""
    if order_kind == "return" and total_amount is not None and total_amount > 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="return total_amount must be less than or equal to 0",
        )


def validate_order_item_sign(parent, quantity: float | None, amount: float | None) -> None:
    """Enforce signed line rules on sales and purchase orders: quantity is
    always non-zero, and return documents (order_kind='return') require
    negative quantity and non-positive amount."""
    if quantity is not None and quantity == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="quantity must be non-zero",
        )
    if getattr(parent, "order_kind", None) == "return":
        if quantity is not None and quantity > 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="return items must have a negative quantity",
            )
        if amount is not None and amount > 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="return items must have a non-positive amount",
            )


def require_rule_applied(db: Session, tenant_id: str, rule_id: str, document, *, product_id: str | None,
                         sku_id: str | None, quantity, newly_named: bool) -> None:
    """A line's `price_rule_id` names a rule that applied to it on its
    document's day: scope, window, quantity break and currency. A rule newly
    named must also be active; one archived since a line used it stays on
    that line. The price on the line is the agent's and is not checked."""
    rule = get_scoped_or_404(db, PriceRule, tenant_id, rule_id)
    reasons = price_rule_matching.line_mismatches(
        db, tenant_id, rule, document, product_id=product_id, sku_id=sku_id,
        quantity=float(quantity) if quantity is not None else None, today=business_today())
    if newly_named and rule.status != "active":
        reasons.insert(0, "the rule is archived")
    if reasons:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"price rule {rule.name!r} did not apply to this line: " + "; ".join(reasons),
        )


def require_original_order_item(db: Session, tenant_id: str, order, original_item_id: str) -> SalesOrderItem:
    """A return line names the order line it reverses. The header rule
    (`require_original_order`) holds for lines too: only a return's line
    carries the link, and the line it names belongs to the order the return
    reverses (review 2026-12-09, finding 8). Whether the customer matches or
    more comes back than was sold is the agent's to judge, not refused here."""
    orig_item = get_scoped_or_404(db, SalesOrderItem, tenant_id, original_item_id)
    if orig_item.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="original_order_item_id not found")
    if order.order_kind != "return":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="original_order_item_id belongs on a return's line (order_kind='return'); this line is on an order",
        )
    if order.original_order_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "this return names no original order; set original_order_id on the return first, "
                "then link its lines to that order's lines"
            ),
        )
    if orig_item.order_id != order.original_order_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"original_order_item_id {original_item_id} is a line of order {orig_item.order_id}, "
                f"not of {order.original_order_id}, the order this return reverses"
            ),
        )
    return orig_item


def build_item(db: Session, actor: Actor, model, payload, *, parent=None):
    """One validated line, standalone or inline — the single set of rules for
    both paths; the inline path exists to save turns, not to skip checks.

    `parent` passed = the line rides the document's own create: identity comes
    from the parent, and the editable-state gate does not apply — the person is
    stating the document as a whole, including record-won documents created
    directly in a later state."""
    family = ITEM_FAMILIES[model]
    tenant_id = actor.tenant_id
    require_permission(actor, family.permission)
    if parent is None:
        parent_id = getattr(payload, family.parent_field)
        parent = _item_write_gate(db, actor, family, parent_id)
    else:
        named = getattr(payload, family.parent_field)
        if named and named != parent.id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "inline items belong to the document being created; "
                    f"do not name another {family.parent_field}"
                ),
            )
        parent_id = parent.id
    if payload.attachment_id:
        get_scoped_or_404(db, Attachment, tenant_id, payload.attachment_id)
    link_id = getattr(payload, family.link_field) if family.link_field else None
    if link_id:
        family.link_validator(db, tenant_id, link_id)
    product_id, sku_id, product_name_snapshot, unit = normalize_product_context(
        db, tenant_id, payload.product_id, payload.sku_id, payload.product_name_snapshot, payload.unit
    )
    if product_id is None and not product_name_snapshot:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="an item needs a product_id (or sku_id) or a free-text product_name_snapshot",
        )
    values = {field: getattr(payload, field) for field in family.extra_fields}
    if model is SalesOrderItem and values.get("original_order_item_id"):
        require_original_order_item(db, tenant_id, parent, values["original_order_item_id"])
    if family.link_field:
        values[family.link_field] = link_id
    if family.capture_list_price:
        list_price_snapshot = payload.list_price_snapshot
        if list_price_snapshot is None and (product_id or sku_id):
            # capture the catalog truth at writing time; an explicit payload
            # value (e.g. a customer-tier price list) wins
            list_price_snapshot = catalog_list_price(
                db, tenant_id, product_id, sku_id, currency=getattr(parent, "currency", None),
            )
        values["list_price_snapshot"] = list_price_snapshot
    derived_amount = derive_line_amount(
        payload.quantity, payload.unit_price, payload.amount,
        is_gift=bool(values.get("is_gift")),
        preserve_amount_variance=bool(getattr(payload, "preserve_amount_variance", False)),
    )
    validate_order_item_sign(parent, payload.quantity, derived_amount)
    if values.get("price_rule_id"):
        require_rule_applied(db, tenant_id, values["price_rule_id"], parent, product_id=product_id, sku_id=sku_id,
                             quantity=payload.quantity, newly_named=True)
    item = model(
        tenant_id=tenant_id,
        **{family.parent_field: parent_id},
        product_id=product_id,
        sku_id=sku_id,
        product_name_snapshot=product_name_snapshot,
        spec=payload.spec,
        quantity=payload.quantity,
        unit=unit,
        unit_price=payload.unit_price,
        amount=derived_amount,
        attachment_id=payload.attachment_id,
        notes=payload.notes,
        custom_fields_jsonb=payload.custom_fields,
        **values,
    )
    db.add(item)
    db.flush()
    if model is SalesOrderItem and getattr(payload, "attributions", None):
        replace_sales_order_item_attributions(db, tenant_id, item, payload.attributions)
    return item


def record_line_audit(
    db: Session,
    actor: Actor,
    parent_model,
    parent_id: str,
    line_id: str,
    verb: str,
    *,
    changed: dict | None = None,
) -> None:
    """Audit a line change against the DOCUMENT it belongs to, not the line.

    An approval is a signature on content, and the trail is what anchors the
    two together. Before this, a document's audit carried its status
    transitions and nothing about the lines — so a timesheet could be approved
    twice, have six entries moved to another project, and be resubmitted, with
    the audit showing three status rows and no trace of the edit at all. That
    is HKG-015, found in production by reading `updated_at`, which is the only
    reason it was reconstructable.

    Written against the parent's id on purpose: an approver, or whoever asks
    later what happened to a document, reads ONE trail. Auditing under the
    line's own id would mean already knowing which lines to ask about, which is
    exactly what the investigation does not know.

    `changed` names the fields, not their values: the audit is a trail, not a
    second copy of the record, and a payslip line's numbers do not belong in a
    log that a wider audience can read than the document itself.
    """
    family = DOCUMENT_FAMILIES.get(parent_model)
    if family is None:                      # a line family whose parent is not a document
        return
    parent = db.get(parent_model, parent_id)
    record_audit(
        db,
        tenant_id=actor.tenant_id,
        action=f"{family.audit_prefix}.{verb}",
        entity_type=family.object_type,
        entity_id=parent_id,
        actor=actor.label,
        detail={
            **(family.audit_identity(parent) if parent is not None else {}),
            "line_id": line_id,
            **({"fields": sorted(changed)} if changed else {}),
        },
    )


def create_item(db: Session, actor: Actor, model, payload) -> dict:
    item = build_item(db, actor, model, payload)
    family = ITEM_FAMILIES[model]
    record_line_audit(
        db, actor, family.parent_model, getattr(item, family.parent_field),
        item.id, "line_added",
    )
    # a new line grows a charged parent's occupation; the guard re-runs here
    # (and only here — deleting a line shrinks, which needs no permission)
    parent = db.get(family.parent_model, getattr(item, family.parent_field))
    if parent is not None:
        recheck_charged_document(db, parent, label=family.parent_model.__tablename__)
    db.commit()
    db.refresh(item)
    return envelope(item_reads(db, family, [item])[0])


def get_item(db: Session, tenant_id: str, model, item_id: str) -> dict:
    family = ITEM_FAMILIES[model]
    item = require_live_line(db, tenant_id, model, family.parent_model, family.parent_field, item_id)
    return envelope(item_reads(db, family, [item])[0])


def update_item(db: Session, actor: Actor, model, item_id: str, payload) -> dict:
    family = ITEM_FAMILIES[model]
    tenant_id = actor.tenant_id
    require_permission(actor, family.permission)
    item = get_live_or_404(db, model, tenant_id, item_id)
    _item_write_gate(db, actor, family, getattr(item, family.parent_field))
    apply_item_updates(db, actor, model, item, payload.model_dump(exclude_unset=True))
    parent = db.get(family.parent_model, getattr(item, family.parent_field))
    if parent is not None:
        recheck_charged_document(db, parent, label=family.parent_model.__tablename__)
    db.commit()
    db.refresh(item)
    return envelope(item_reads(db, family, [item])[0])


def apply_item_updates(db: Session, actor: Actor, model, item, updates: dict) -> None:
    """The one set of rules for changing a line — the standalone PATCH and
    the whole-document save both come through here. `updates` is what the
    caller asked for; the audit records those field names."""
    family = ITEM_FAMILIES[model]
    tenant_id = actor.tenant_id
    asked = dict(updates)
    if "attachment_id" in updates and updates["attachment_id"]:
        get_scoped_or_404(db, Attachment, tenant_id, updates["attachment_id"])
    if family.link_field and updates.get(family.link_field):
        family.link_validator(db, tenant_id, updates[family.link_field])
    if "product_id" in updates or "sku_id" in updates or "product_name_snapshot" in updates or "unit" in updates:
        # changing the product without naming a sku drops the old sku — a
        # stale variant must never survive a product swap
        product_unchanged = updates.get("product_id", item.product_id) == item.product_id
        sku_default = item.sku_id if product_unchanged else None
        product_id, sku_id, product_name_snapshot, unit = normalize_product_context(
            db,
            tenant_id,
            updates.get("product_id", item.product_id),
            updates.get("sku_id", sku_default),
            updates.get("product_name_snapshot", item.product_name_snapshot),
            updates.get("unit", item.unit),
        )
        refs_changed = (product_id, sku_id) != (item.product_id, item.sku_id)
        item.product_id = product_id
        item.sku_id = sku_id
        item.product_name_snapshot = product_name_snapshot
        item.unit = unit
        if family.capture_list_price and refs_changed and "list_price_snapshot" not in updates:
            # the snapshot follows the new reference (None when uncataloged);
            # an old product's price must never survive a product swap
            document = db.get(family.parent_model, getattr(item, family.parent_field))
            item.list_price_snapshot = catalog_list_price(
                db, tenant_id, product_id, sku_id, currency=getattr(document, "currency", None),
            )
        updates.pop("product_id", None)
        updates.pop("sku_id", None)
        updates.pop("product_name_snapshot", None)
        updates.pop("unit", None)
    if "custom_fields" in updates:
        item.custom_fields_jsonb = updates.pop("custom_fields")
    preserve_variance = bool(updates.pop("preserve_amount_variance", False))
    pending_attributions = updates.pop("attributions", None) if model is SalesOrderItem else None
    if model is SalesOrderItem and updates.get("original_order_item_id"):
        require_original_order_item(
            db, tenant_id, db.get(family.parent_model, item.order_id), updates["original_order_item_id"])
    # F-28: a stored amount is an override, and an override written for the
    # OLD price is stale the moment the price or quantity changes. Unless this
    # write sets amount itself, drop it so the line reads as price × quantity
    # again (a gift line as 0) — the quotation detail, the flow's tiers and
    # the order's quote_drift all read the effective amount.
    for field, value in updates.items():
        setattr(item, field, value)
    if any(field in updates for field in ("quantity", "unit_price", "is_gift", "amount")):
        # the amount follows the price: a stated one must agree, an unstated
        # one is recomputed (a gift line is 0)
        item.amount = derive_line_amount(
            item.quantity, item.unit_price, updates.get("amount"),
            is_gift=bool(getattr(item, "is_gift", False)),
            preserve_amount_variance=preserve_variance,
        )
        parent = db.get(family.parent_model, getattr(item, family.parent_field))
        validate_order_item_sign(parent, item.quantity, item.amount)
    if getattr(item, "price_rule_id", None) and \
            {"price_rule_id", "product_id", "sku_id", "quantity"} & set(asked):
        # the line changed under its rule, or a rule was named: it must still apply
        require_rule_applied(
            db, tenant_id, item.price_rule_id, db.get(family.parent_model, getattr(item, family.parent_field)),
            product_id=item.product_id, sku_id=item.sku_id, quantity=item.quantity,
            newly_named="price_rule_id" in asked)
    if pending_attributions is not None:
        replace_sales_order_item_attributions(db, tenant_id, item, pending_attributions)
    elif isinstance(item, SalesOrderItem) and {"quantity", "unit_price", "amount"} & set(asked):
        # the line's amount moved under shares stated in money: they must still fit
        require_share_amounts_fit(item.amount, db.scalars(select(SalesOrderItemAttribution.share_amount).where(
            SalesOrderItemAttribution.tenant_id == tenant_id, SalesOrderItemAttribution.order_item_id == item.id,
            SalesOrderItemAttribution.deleted_at.is_(None),
            SalesOrderItemAttribution.share_amount.is_not(None))).all())
    record_line_audit(
        db, actor, family.parent_model, getattr(item, family.parent_field),
        item.id, "line_changed",
        changed=asked,
    )


def delete_item(db: Session, actor: Actor, model, item_id: str) -> Response:
    family = ITEM_FAMILIES[model]
    tenant_id = actor.tenant_id
    require_permission(actor, family.permission)
    item = get_scoped_or_404(db, model, tenant_id, item_id)
    if item.deleted_at is not None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    _item_write_gate(db, actor, family, getattr(item, family.parent_field))
    item.deleted_at = datetime.now(timezone.utc)
    record_line_audit(
        db, actor, family.parent_model, getattr(item, family.parent_field),
        item.id, "line_removed",
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def archive_row(
    db: Session,
    actor: Actor,
    model,
    row_id: str,
    *,
    permission: str | None = None,
    audit_action: str | None = None,
    audit_entity_type: str | None = None,
    audit_detail=None,
) -> Response:
    """Master data archives, never deletes: existing records keep whatever
    they already reference — archiving only removes the row from what NEW
    records may use, and the history beneath it stays readable.

    `audit_action` is opt-in per family rather than always-on: most families
    here have never written an audit entry for an archive, and turning that on
    for all of them at once is a separate decision from fixing the one family
    whose vocabulary changes silently reinterpret existing records."""
    if permission:
        require_permission(actor, permission)
    else:
        require_master_data_manage(actor)
    row = get_scoped_or_404(db, model, actor.tenant_id, row_id)
    row.status = "archived"
    if audit_action:
        # Stated, not singularized off the table name: `rstrip("s")` is right
        # for `type_options` and wrong the first time a table is not spelled
        # that way, and a wrong entity_type in an audit trail is worse than a
        # missing one — it is a record filed under something that never
        # happened.
        assert audit_entity_type, "audit_action needs audit_entity_type"
        record_audit(
            db,
            tenant_id=actor.tenant_id,
            action=audit_action,
            entity_type=audit_entity_type,
            entity_id=row.id,
            actor=actor.label,
            detail=audit_detail(row) if callable(audit_detail) else audit_detail,
        )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def exclude_rows_with_open_todo(stmt, model, tenant_id: str, entity_type: str):
    """NOT-EXISTS filter for work queues: rows someone already has an open
    todo to act on are hidden, leaving what still needs an assignment
    (e.g. status=submitted&without_open_todo=true)."""
    return stmt.where(
        ~select(Todo.id)
        .where(
            Todo.tenant_id == tenant_id,
            Todo.entity_type == entity_type,
            Todo.entity_id == model.id,
            Todo.status == "open",
        )
        .exists()
    )


def document_approvals(db: Session, tenant_id: str, entity_type: str, entity_id: str) -> list:
    """The approval trail every /detail carries, in workflow order."""
    return db.scalars(
        select(ApprovalRecord)
        .where(
            ApprovalRecord.tenant_id == tenant_id,
            ApprovalRecord.entity_type == entity_type,
            ApprovalRecord.entity_id == entity_id,
        )
        .order_by(ApprovalRecord.round_no.asc(), ApprovalRecord.sequence_no.asc(), ApprovalRecord.acted_at.asc())
    ).all()


def attachments_for_items(db: Session, tenant_id: str, items) -> list:
    attachment_ids = {item.attachment_id for item in items if item.attachment_id}
    if not attachment_ids:
        return []
    return db.scalars(
        select(Attachment).where(Attachment.tenant_id == tenant_id, Attachment.id.in_(attachment_ids))
    ).all()

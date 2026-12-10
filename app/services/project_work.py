"""Inside a project — plan docs/plans/project-management-2026-11-15.md,
phases 1 and 2.

What the server holds a project's work to: tasks form a tree inside one
project, dependencies never loop, a timesheet entry's task belongs to the
entry's project, a purchase names a project that exists, a published status
report never changes. Everything else — the schedule, what moves when a task
slips, whether a milestone is truly met, what an issue's severity means — is
the agent's.

The figures are derived on every read and stored nowhere: hours planned
against hours recorded, per task and rolled up; the milestones' standing;
the issue log's counts; and the money — what was spent, ordered and billed
on the project, per currency, each from its own documents and never summed
across them.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import event, func, inspect, or_, select
from sqlalchemy.orm import Session, aliased

from app.models import (
    Contract,
    ExpenseClaim,
    ExpenseItem,
    Invoice,
    JournalEntry,
    JournalLine,
    LedgerAccount,
    Project,
    ProjectBaseline,
    ProjectIssue,
    ProjectMilestone,
    ProjectReport,
    ProjectTask,
    ProjectTaskDependency,
    PurchaseOrder,
    PurchaseRequest,
    TimesheetEntry,
    TimesheetHeader,
)
from app.services.state_machines import (
    counted_states,
    get_builtin_machine,
    is_terminal_state,
    state_for_role,
    states_reached_from,
)

ZERO = Decimal("0")


def refuse(code: int, detail: str):
    raise HTTPException(status_code=code, detail=detail)


def ancestors(db: Session, task: ProjectTask):
    """The chain above a task. Stops at a node already seen: a parent written
    a moment ago may close a loop, and the walk that is meant to find it must
    not run round it forever."""
    seen: set[str] = set()
    node = db.get(ProjectTask, task.parent_task_id) if task.parent_task_id else None
    while node is not None and node.id not in seen:
        seen.add(node.id)
        yield node
        node = db.get(ProjectTask, node.parent_task_id) if node.parent_task_id else None


def check_parent(db: Session, task: ProjectTask) -> None:
    """The parent is a task of the same project, and not the task itself or
    one under it."""
    if not task.parent_task_id:
        return
    parent = db.get(ProjectTask, task.parent_task_id)
    if parent is None or parent.tenant_id != task.tenant_id:
        refuse(status.HTTP_422_UNPROCESSABLE_CONTENT, f"parent_task_id {task.parent_task_id} names no task")
    if parent.project_id != task.project_id:
        refuse(status.HTTP_422_UNPROCESSABLE_CONTENT, "a sub-task belongs to its parent's project")
    if task.id is not None and any(node.id == task.id for node in [parent, *ancestors(db, parent)]):
        refuse(status.HTTP_422_UNPROCESSABLE_CONTENT, "a task cannot sit under itself or under one of its own")


def check_dependency(db: Session, predecessor: ProjectTask, successor: ProjectTask) -> None:
    """Both tasks of one project, and no loop: the successor must not already
    lead, through any chain, back to the predecessor."""
    if predecessor.project_id != successor.project_id:
        refuse(status.HTTP_422_UNPROCESSABLE_CONTENT, "a dependency joins two tasks of one project")
    following: dict[str, list[str]] = defaultdict(list)
    for before, after in db.execute(
        select(ProjectTaskDependency.predecessor_task_id, ProjectTaskDependency.successor_task_id)
        .join(ProjectTask, ProjectTask.id == ProjectTaskDependency.predecessor_task_id)
        .where(ProjectTask.project_id == predecessor.project_id)
    ):
        following[before].append(after)
    seen, stack = set(), [successor.id]
    while stack:
        node = stack.pop()
        if node == predecessor.id:
            refuse(status.HTTP_422_UNPROCESSABLE_CONTENT,
                   "this dependency closes a loop — the successor already leads back to the predecessor")
        if node not in seen:
            seen.add(node)
            stack.extend(following[node])


@event.listens_for(Session, "before_flush")
def _timesheet_tasks(session: Session, flush_context, instances) -> None:
    """Every timesheet write path — an entry's own POST and PATCH, the whole
    timesheet's save — passes here: a task named on an entry is a task of the
    entry's project."""
    entries = [o for o in (*session.new, *session.dirty) if isinstance(o, TimesheetEntry) and o.task_id]
    with session.no_autoflush:
        for entry in entries:
            if entry not in session.new and not any(
                inspect(entry).attrs[name].history.has_changes() for name in ("task_id", "project_id")
            ):
                continue
            task = session.get(ProjectTask, entry.task_id)
            if task is None or task.tenant_id != entry.tenant_id:
                refuse(status.HTTP_422_UNPROCESSABLE_CONTENT, f"task_id {entry.task_id} names no task")
            if entry.project_id != task.project_id:
                refuse(status.HTTP_422_UNPROCESSABLE_CONTENT,
                       f"task {task.task_code or task.name} belongs to another project than this entry — "
                       "name the task's project on the entry")


@event.listens_for(Session, "before_flush")
def _purchase_projects(session: Session, flush_context, instances) -> None:
    """A purchase request or order names a project of this workspace, on
    every write path. The order takes nothing from its request: its writer
    names the project, as cost centres work."""
    documents = [o for o in (*session.new, *session.dirty)
                 if isinstance(o, (PurchaseRequest, PurchaseOrder)) and o.project_id]
    with session.no_autoflush:
        for document in documents:
            if document not in session.new and not inspect(document).attrs.project_id.history.has_changes():
                continue
            project = session.get(Project, document.project_id)
            if project is None or project.tenant_id != document.tenant_id:
                refuse(status.HTTP_422_UNPROCESSABLE_CONTENT, f"project_id: project {document.project_id} does not exist")


@event.listens_for(Session, "before_flush")
def _published_reports(session: Session, flush_context, instances) -> None:
    """A published report — its words and the figures frozen in it — never
    changes and is never removed. A correction is the next revision."""
    for report in session.deleted:
        if isinstance(report, ProjectReport) and _was_published(report):
            refuse(status.HTTP_409_CONFLICT, "a published report is kept — file the next revision to correct it")
    for report in session.dirty:
        if not isinstance(report, ProjectReport) or not _was_published(report):
            continue
        state = inspect(report)
        changed = [attr.key for attr in state.attrs if attr.key not in ("updated_at",) and attr.history.has_changes()]
        if changed:
            refuse(status.HTTP_409_CONFLICT, f"a published report never changes ({', '.join(sorted(changed))}) — "
                                             "file the next revision to correct it")


def _was_published(report: ProjectReport) -> bool:
    history = inspect(report).attrs.status.history
    before = history.deleted[0] if history.deleted else report.status
    return before == "published"


def next_revision(db: Session, tenant_id: str, project_id: str, period_start: date) -> int:
    """The revision a new report for this period takes. A draft already
    open for the period is the one to edit."""
    rows = db.execute(select(ProjectReport.revision, ProjectReport.status).where(
        ProjectReport.tenant_id == tenant_id, ProjectReport.project_id == project_id,
        ProjectReport.period_start == period_start)).all()
    if any(state == "draft" for _, state in rows):
        refuse(status.HTTP_409_CONFLICT, "a draft report for this period is open — edit it, or delete it first")
    return max((revision for revision, _ in rows), default=0) + 1


# the money parts of the figures, each read with its own documents' grant
MONEY_PARTS = ("expenses", "purchase_orders", "purchase_invoices", "billing", "book")


def _day(*candidates) -> date | None:
    for value in candidates:
        if value is None:
            continue
        return value.date() if hasattr(value, "date") and callable(value.date) else value
    return None


def _add(bucket: dict[str, Decimal], currency: str | None, amount) -> None:
    if amount is not None:
        bucket[currency or "?"] = bucket.get(currency or "?", ZERO) + Decimal(str(amount))


def _plain(bucket: dict[str, Decimal]) -> dict[str, float]:
    return {currency: float(amount) for currency, amount in sorted(bucket.items())}


def _invoices(db: Session, tenant_id: str, project_id: str, direction: str, as_of: date) -> dict:
    """Counted invoices of one direction naming the project, net of notes:
    a credit note counts here when it or the invoice it corrects names the
    project. Lines keep their sign, so notes net by plain addition."""
    counted = counted_states(db, tenant_id, "invoice")
    original = aliased(Invoice)
    rows = db.execute(
        select(Invoice).outerjoin(original, original.id == Invoice.original_invoice_id)
        .where(Invoice.tenant_id == tenant_id, Invoice.direction == direction, Invoice.deleted_at.is_(None),
               Invoice.status.in_(counted),
               or_(Invoice.project_id == project_id, original.project_id == project_id))
    ).scalars().all()
    invoiced: dict[str, Decimal] = {}
    credited: dict[str, Decimal] = {}
    count = 0
    for invoice in rows:
        if (_day(invoice.invoice_date, invoice.issued_at, invoice.created_at) or as_of) > as_of:
            continue
        count += 1
        _add(credited if invoice.invoice_kind == "credit_note" else invoiced, invoice.currency, invoice.total_amount)
    net = dict(invoiced)
    for currency, amount in credited.items():
        net[currency] = net.get(currency, ZERO) + amount
    return {"invoiced": _plain(invoiced), "credited": _plain(credited), "net": _plain(net),
            "count": count}


def money(db: Session, project: Project, as_of: date) -> dict:
    """What was spent, ordered and billed on the project up to `as_of`, per
    currency. Each part is its own documents' figure and they are not summed:
    an order becomes an invoice, an expense becomes a reimbursement, and only
    the agent knows which of them a question means. Reimbursement invoices
    are left out: they mirror expense claims already counted."""
    tenant_id, project_id = project.tenant_id, project.id
    expenses: dict[str, Decimal] = {}
    claim_states = counted_states(db, tenant_id, "expense_claim")
    for amount, currency in db.execute(
        select(ExpenseItem.amount, ExpenseClaim.currency)
        .join(ExpenseClaim, ExpenseClaim.id == ExpenseItem.claim_id)
        .where(ExpenseItem.tenant_id == tenant_id, ExpenseItem.project_id == project_id,
               ExpenseItem.deleted_at.is_(None), ExpenseClaim.deleted_at.is_(None),
               ExpenseClaim.status.in_(claim_states), ExpenseItem.expense_date <= as_of)
    ):
        _add(expenses, currency, amount)
    ordered: dict[str, Decimal] = {}
    order_states = counted_states(db, tenant_id, "purchase_order")
    orders = 0
    for order in db.scalars(select(PurchaseOrder).where(
        PurchaseOrder.tenant_id == tenant_id, PurchaseOrder.project_id == project_id,
        PurchaseOrder.deleted_at.is_(None), PurchaseOrder.order_kind == "order",
        PurchaseOrder.status.in_(order_states),
    )):
        if (_day(order.order_date, order.created_at) or as_of) <= as_of:
            orders += 1
            _add(ordered, order.currency, order.total_amount)
    billing = _invoices(db, tenant_id, project_id, "sales", as_of)
    contract = db.get(Contract, project.contract_id) if project.contract_id else None
    billing["contract_value"] = (
        {contract.currency: float(contract.total_amount)}
        if contract is not None and contract.deleted_at is None and contract.total_amount is not None else {}
    )
    book: dict[str, Decimal] = {}
    for account_type, debit, credit in db.execute(
        select(LedgerAccount.account_type, func.sum(JournalLine.debit), func.sum(JournalLine.credit))
        .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
        .join(LedgerAccount, LedgerAccount.id == JournalLine.ledger_account_id)
        .where(JournalLine.tenant_id == tenant_id, JournalLine.project_id == project_id,
               JournalEntry.status == "posted", JournalEntry.deleted_at.is_(None),
               JournalEntry.posting_date <= as_of)
        .group_by(LedgerAccount.account_type)
    ):
        book[account_type] = Decimal(str(debit or 0)) - Decimal(str(credit or 0))
    return {
        "expenses": {"approved": _plain(expenses)},
        "purchase_orders": {"ordered": _plain(ordered), "count": orders},
        "purchase_invoices": _invoices(db, tenant_id, project_id, "purchase", as_of),
        "billing": billing,
        # posted journal lines naming the project: debit less credit per
        # account type, in the book's currency
        "book": {"net_debit_by_account_type": {k: float(v) for k, v in sorted(book.items())}},
    }


def issues(db: Session, tenant_id: str, project_id: str) -> dict:
    """The log's counts: unresolved ones by type and severity, and every
    issue by status. What is worth escalating is the agent's call."""
    by_status: dict[str, int] = defaultdict(int)
    unresolved: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for issue_type, severity, state, resolved_at in db.execute(
        select(ProjectIssue.issue_type, ProjectIssue.severity, ProjectIssue.status, ProjectIssue.resolved_at)
        .where(ProjectIssue.tenant_id == tenant_id, ProjectIssue.project_id == project_id)
    ):
        by_status[state] += 1
        if resolved_at is None:
            unresolved[issue_type][severity or "unrated"] += 1
    return {"by_status": dict(by_status),
            "unresolved_by_type_and_severity": {k: dict(v) for k, v in unresolved.items()},
            "unresolved": sum(sum(v.values()) for v in unresolved.values())}


def visible(figures: dict, parts: set[str]) -> dict:
    """The figures with the money parts the reader may not see left out,
    and named, so a missing part is never read as zero."""
    out = dict(figures)
    withheld = []
    if "money" in out:
        out["money"] = {k: v for k, v in out["money"].items() if k in parts}
        withheld = [k for k in MONEY_PARTS if k in figures["money"] and k not in parts]
    out["withheld"] = sorted(set(figures.get("withheld", [])) | set(withheld))
    return out


def _pending_timesheet_states(db: Session, tenant_id: str, counted: frozenset[str]) -> frozenset[str]:
    """Where a submitted sheet waits for its decision: the states reached
    from submission that are neither counted nor final (a rejection is
    final), whatever the workspace calls them."""
    machine = get_builtin_machine(db, tenant_id, "timesheet_header")
    after = states_reached_from(machine, state_for_role(machine, "timesheet_header", "submitted"))
    return frozenset(state for state in after - counted if not is_terminal_state(machine, state))


def execution(db: Session, project_id: str, tenant_id: str, as_of: date) -> dict:
    """Hours planned against recorded per task, rolled up the tree; hours on
    no task; where the milestones stand on `as_of`; the issue log's counts;
    and the money. Hours are recorded once their timesheet is approved (by
    role); hours on a sheet submitted or returned and not yet decided are
    pending, beside them; a rejected sheet's hours are neither. The money is
    whole here: the API leaves out what the reader may not see (`visible`)."""
    tasks = list(db.scalars(select(ProjectTask).where(
        ProjectTask.tenant_id == tenant_id, ProjectTask.project_id == project_id,
    ).order_by(ProjectTask.sort_order.asc().nulls_last(), ProjectTask.task_code, ProjectTask.created_at)))
    counted = counted_states(db, tenant_id, "timesheet_header")
    pending_states = _pending_timesheet_states(db, tenant_id, counted)
    recorded: dict[str | None, Decimal] = defaultdict(lambda: ZERO)
    pending: dict[str | None, Decimal] = defaultdict(lambda: ZERO)
    for task_id, state, hours in db.execute(
        select(TimesheetEntry.task_id, TimesheetHeader.status, func.coalesce(func.sum(TimesheetEntry.hours), 0))
        .join(TimesheetHeader, TimesheetHeader.id == TimesheetEntry.header_id)
        .where(TimesheetEntry.tenant_id == tenant_id, TimesheetEntry.project_id == project_id,
               TimesheetEntry.deleted_at.is_(None), TimesheetHeader.deleted_at.is_(None),
               TimesheetHeader.status.in_(sorted(counted | pending_states)), TimesheetEntry.work_date <= as_of)
        .group_by(TimesheetEntry.task_id, TimesheetHeader.status)
    ):
        (recorded if state in counted else pending)[task_id] += Decimal(str(hours))
    parents = {t.id: t.parent_task_id for t in tasks}
    with_children = {t.parent_task_id for t in tasks if t.parent_task_id}
    planned_total: dict[str, Decimal] = defaultdict(lambda: ZERO)
    recorded_total: dict[str, Decimal] = defaultdict(lambda: ZERO)
    pending_total: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for task in tasks:
        own_plan = Decimal(str(task.planned_hours)) if task.planned_hours is not None and task.id not in with_children \
            else ZERO
        node = task.id
        while node is not None:
            planned_total[node] += own_plan
            recorded_total[node] += recorded.get(task.id, ZERO)
            pending_total[node] += pending.get(task.id, ZERO)
            node = parents.get(node)
    rows = [{
        "task_id": t.id, "task_code": t.task_code, "name": t.name, "parent_task_id": t.parent_task_id,
        "summary": t.id in with_children, "status": t.status, "assignee_employee_id": t.assignee_employee_id,
        "planned_start": t.planned_start, "planned_end": t.planned_end,
        "actual_start": t.actual_start, "actual_end": t.actual_end,
        "planned_hours": float(planned_total[t.id]) if t.id in with_children
        else (float(t.planned_hours) if t.planned_hours is not None else None),
        "recorded_hours": float(recorded_total[t.id]),
        "pending_hours": float(pending_total[t.id]),
    } for t in tasks]
    milestones = []
    standing: dict[str, int] = defaultdict(int)
    for m in db.scalars(select(ProjectMilestone).where(
        ProjectMilestone.tenant_id == tenant_id, ProjectMilestone.project_id == project_id,
    ).order_by(ProjectMilestone.due_date, ProjectMilestone.created_at)):
        reached_on = m.reached_on if m.reached_on is not None and m.reached_on <= as_of else None
        if m.status == "cancelled":
            where = "cancelled"
        elif reached_on is not None:
            where = "reached_on_time" if reached_on <= m.due_date else "reached_late"
        else:
            where = "overdue" if m.due_date < as_of else "upcoming"
        standing[where] += 1
        milestones.append({"milestone_id": m.id, "name": m.name, "due_date": m.due_date, "reached_on": reached_on,
                           "standing": where, "invoice_id": m.invoice_id})
    return {
        "project_id": project_id, "as_of": as_of,
        "hours": {"planned": float(sum((planned_total[t.id] for t in tasks if not t.parent_task_id), ZERO)),
                  "recorded": float(sum(recorded.values(), ZERO)),
                  "recorded_on_no_task": float(recorded.get(None, ZERO)),
                  "pending": float(sum(pending.values(), ZERO)),
                  "pending_on_no_task": float(pending.get(None, ZERO))},
        "tasks": rows, "milestones": milestones, "milestone_standing": dict(standing),
        "issues": issues(db, tenant_id, project_id),
        "money": money(db, db.get(Project, project_id), as_of),
    }


# --- baselines -----------------------------------------------------------------


@event.listens_for(Session, "before_flush")
def _kept_baselines(session: Session, flush_context, instances) -> None:
    """A baseline is the plan as it stood: it never changes and is never
    removed. Re-baselining is the next number."""
    for baseline in session.deleted:
        if isinstance(baseline, ProjectBaseline):
            refuse(status.HTTP_409_CONFLICT, "a baseline is kept — capture a new one instead")
    for baseline in session.dirty:
        if isinstance(baseline, ProjectBaseline) and any(
            attr.key != "updated_at" and attr.history.has_changes() for attr in inspect(baseline).attrs
        ):
            refuse(status.HTTP_409_CONFLICT, "a baseline never changes — capture a new one instead")


def _iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def snapshot(db: Session, tenant_id: str, project_id: str) -> dict:
    """Every task's place in the tree, planned dates and hours, and every
    milestone's due date, as they stand now."""
    tasks = [{
        "task_id": t.id, "task_code": t.task_code, "name": t.name, "parent_task_id": t.parent_task_id,
        "planned_start": _iso(t.planned_start), "planned_end": _iso(t.planned_end),
        "planned_hours": float(t.planned_hours) if t.planned_hours is not None else None, "status": t.status,
    } for t in db.scalars(select(ProjectTask).where(
        ProjectTask.tenant_id == tenant_id, ProjectTask.project_id == project_id,
    ).order_by(ProjectTask.sort_order.asc().nulls_last(), ProjectTask.task_code, ProjectTask.created_at))]
    milestones = [{
        "milestone_id": m.id, "name": m.name, "due_date": _iso(m.due_date), "status": m.status,
    } for m in db.scalars(select(ProjectMilestone).where(
        ProjectMilestone.tenant_id == tenant_id, ProjectMilestone.project_id == project_id,
    ).order_by(ProjectMilestone.due_date, ProjectMilestone.created_at))]
    return {"tasks": tasks, "milestones": milestones}


def next_baseline_no(db: Session, tenant_id: str, project_id: str) -> int:
    return (db.scalar(select(func.max(ProjectBaseline.baseline_no)).where(
        ProjectBaseline.tenant_id == tenant_id, ProjectBaseline.project_id == project_id)) or 0) + 1


def _days(after: str | date | None, before: str | date | None) -> int | None:
    """Days `after` lies past `before` (negative: earlier); None if either is unset."""
    if after is None or before is None:
        return None
    a = date.fromisoformat(after) if isinstance(after, str) else after
    b = date.fromisoformat(before) if isinstance(before, str) else before
    return (a - b).days


def _latest(values) -> str | None:
    dated = [v for v in values if v]
    return max(dated) if dated else None


def variance(db: Session, baseline: ProjectBaseline) -> dict:
    """How far the plan has moved from the baseline, task by task and
    milestone by milestone: start and end moved by how many days, hours
    changed, finished against the baselined end, added since, removed
    since. Days are calendar days; whether a move matters is the agent's."""
    then = baseline.snapshot or {}
    now = snapshot(db, baseline.tenant_id, baseline.project_id)
    current_tasks = {t.id: t for t in db.scalars(select(ProjectTask).where(
        ProjectTask.tenant_id == baseline.tenant_id, ProjectTask.project_id == baseline.project_id))}
    base_tasks = {row["task_id"]: row for row in then.get("tasks", [])}
    tasks = []
    for row in now["tasks"]:
        base = base_tasks.get(row["task_id"])
        task = current_tasks[row["task_id"]]
        if base is None:
            tasks.append({"task_id": row["task_id"], "task_code": row["task_code"], "name": row["name"],
                          "change": "added", "planned_start": row["planned_start"], "planned_end": row["planned_end"],
                          "planned_hours": row["planned_hours"]})
            continue
        hours_then, hours_now = base["planned_hours"], row["planned_hours"]
        tasks.append({
            "task_id": row["task_id"], "task_code": row["task_code"], "name": row["name"], "change": "kept",
            "baseline_start": base["planned_start"], "planned_start": row["planned_start"],
            "start_moved_days": _days(row["planned_start"], base["planned_start"]),
            "baseline_end": base["planned_end"], "planned_end": row["planned_end"],
            "end_moved_days": _days(row["planned_end"], base["planned_end"]),
            "baseline_hours": hours_then, "planned_hours": hours_now,
            "hours_changed": (hours_now - hours_then) if hours_now is not None and hours_then is not None else None,
            "actual_end": _iso(task.actual_end),
            "finished_against_baseline_days": _days(task.actual_end, base["planned_end"]),
        })
    for task_id, base in base_tasks.items():
        if task_id not in current_tasks:
            tasks.append({"task_id": task_id, "task_code": base["task_code"], "name": base["name"],
                          "change": "removed", "baseline_start": base["planned_start"],
                          "baseline_end": base["planned_end"], "baseline_hours": base["planned_hours"]})
    current_milestones = {m["milestone_id"]: m for m in now["milestones"]}
    reached = dict(db.execute(select(ProjectMilestone.id, ProjectMilestone.reached_on).where(
        ProjectMilestone.tenant_id == baseline.tenant_id, ProjectMilestone.project_id == baseline.project_id)).all())
    base_milestones = {m["milestone_id"]: m for m in then.get("milestones", [])}
    milestones = []
    for milestone_id, row in current_milestones.items():
        base = base_milestones.get(milestone_id)
        entry = {"milestone_id": milestone_id, "name": row["name"], "due_date": row["due_date"],
                 "status": row["status"], "reached_on": _iso(reached.get(milestone_id))}
        if base is None:
            entry["change"] = "added"
        else:
            entry.update(change="kept", baseline_due_date=base["due_date"],
                         due_moved_days=_days(row["due_date"], base["due_date"]),
                         reached_against_baseline_days=_days(reached.get(milestone_id), base["due_date"]))
        milestones.append(entry)
    for milestone_id, base in base_milestones.items():
        if milestone_id not in current_milestones:
            milestones.append({"milestone_id": milestone_id, "name": base["name"], "change": "removed",
                               "baseline_due_date": base["due_date"]})
    kept = [t for t in tasks if t["change"] == "kept"]
    base_end = _latest(row["planned_end"] for row in then.get("tasks", []))
    plan_end = _latest(row["planned_end"] for row in now["tasks"])
    summary = {
        "tasks_ending_later": sum(1 for t in kept if (t["end_moved_days"] or 0) > 0),
        "tasks_ending_earlier": sum(1 for t in kept if (t["end_moved_days"] or 0) < 0),
        "tasks_added": sum(1 for t in tasks if t["change"] == "added"),
        "tasks_removed": sum(1 for t in tasks if t["change"] == "removed"),
        "milestones_due_later": sum(1 for m in milestones if (m.get("due_moved_days") or 0) > 0),
        "baseline_planned_hours": sum((row["planned_hours"] or 0) for row in then.get("tasks", [])
                                      if not any(o["parent_task_id"] == row["task_id"] for o in then.get("tasks", []))),
        "planned_hours": sum((row["planned_hours"] or 0) for row in now["tasks"]
                             if not any(o["parent_task_id"] == row["task_id"] for o in now["tasks"])),
        # the latest planned end of any task: the plan's finish, then and now
        "baseline_finish": base_end, "planned_finish": plan_end,
        "finish_moved_days": _days(plan_end, base_end),
    }
    return {"baseline_id": baseline.id, "baseline_no": baseline.baseline_no, "project_id": baseline.project_id,
            "captured_at": baseline.captured_at, "summary": summary, "tasks": tasks, "milestones": milestones}

"""Read-only evidence for the two Northwind routing examples.

The agent chooses a recipient. The console reports the actual assignment and
the exact rule version cited on that task, including superseded versions.
"""

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.business_rules import rule_scope_code, rules_query
from app.api.deps import Actor
from app.api.sales import sales_summaries
from app.api.visibility import scoped
from app.core.business_date import business_today
from app.models import BusinessRule, Employee, SalesQuotation, Todo

RULE_CODE = rule_scope_code("approval_flow", "builtin", "sales_quotation", "trial")
NUMBERS = ("NW-ROUTE-1", "NW-ROUTE-2")


class TrialRule(BaseModel):
    version: int
    body: str


class TrialTask(BaseModel):
    id: str
    status: str
    employee_id: str
    recipient: str | None = None
    rule: TrialRule | None = None


class TrialQuote(BaseModel):
    id: str
    number: str
    currency: str
    amount: float | None = None
    status: str
    tasks: list[TrialTask]


class RoutingTrial(BaseModel):
    code: str
    current: TrialRule
    quotes: list[TrialQuote]


def routing_trial(db: Session, actor: Actor) -> RoutingTrial | None:
    """Called only for a standalone sample admin. Never infer a missing task."""
    scope = (
        BusinessRule.code == RULE_CODE, BusinessRule.kind == "approval_flow",
        BusinessRule.object_type == "sales_quotation", BusinessRule.name == "trial",
    )
    rule = db.scalar(rules_query(db, actor, in_force_on=business_today()).where(*scope))
    if rule is None or rule.status == "repealed":
        return None
    result = RoutingTrial(code=RULE_CODE, current=TrialRule(version=rule.version, body=rule.body), quotes=[])
    rows = db.scalars(scoped(db, select(SalesQuotation).where(
        SalesQuotation.tenant_id == actor.tenant_id, SalesQuotation.deleted_at.is_(None),
        SalesQuotation.quote_number.in_(NUMBERS), SalesQuotation.revision_no == 1,
    ).order_by(SalesQuotation.quote_number), SalesQuotation)).all()
    if not rows:
        return result
    quotes = {}
    for row, summary in zip(rows, sales_summaries(db, actor.tenant_id, rows), strict=True):
        quotes[row.id] = TrialQuote(
            id=row.id, number=row.quote_number, currency=row.currency, status=row.status,
            amount=summary["adjusted_total"], tasks=[],
        )
    result.quotes = list(quotes.values())
    rules = {
        r.version: TrialRule(version=r.version, body=r.body)
        for r in db.scalars(rules_query(db, actor).where(*scope, BusinessRule.published_at.is_not(None)))
    }
    tasks = select(Todo, Employee.name).outerjoin(Employee, (
        (Todo.employee_id == Employee.id) & (Employee.tenant_id == actor.tenant_id)
    )).where(
        Todo.tenant_id == actor.tenant_id, Todo.entity_type == "sales_quotation",
        Todo.entity_id.in_(quotes), Todo.todo_type == "approval",
    ).order_by(Todo.created_at)
    for task, name in db.execute(scoped(db, tasks, Todo)):
        meta = task.metadata_jsonb or {}
        version = meta.get("rule_version")
        cited = rules.get(version) if meta.get("rule_code") == RULE_CODE and type(version) is int else None
        quotes[task.entity_id].tasks.append(TrialTask(
            id=task.id, status=task.status, employee_id=task.employee_id, recipient=name, rule=cited,
        ))
    return result

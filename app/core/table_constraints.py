"""Every CHECK the shipped schema carries, declared where the models can see it.

Eighty-one exist in the shipped DDL. Before this module the models declared
twenty-two, and a constraint the model does not declare does not exist on
SQLite, which is what the test suite builds. So the suite ran against a
database materially more permissive than the one the product runs on, and
stayed green over values Postgres refuses.

They are split in two because they answer different questions. A VOCABULARY is
a closed list of values a column may hold — thirty of those, and where every
piece of drift found so far has been. An INVARIANT is any other rule the schema
enforces: non-negative money, ordered dates, "a rate needs a basis". Fifty-one
of those, and declaring them turned up nothing, which is itself worth knowing.

That is not hypothetical. `todos.status` allowed `cancelled` in
`schemas.TodoStatus`, `cancel_todos_for` wrote it, and the baseline migration's
CHECK never listed it. Cancelling a todo was a 500 for the life of the product,
and because deleting a document cancels its todos in the same transaction,
**deleting any document with an open todo was a 500 too** — in production, with
879 tests passing over it.

Declaring them here rather than on each class is deliberate:

- one place to read the answer to "what may this column hold", instead of
  hunting through eighteen model classes and a DDL dump;
- `tests/test_table_constraints.py` compares this registry against
  `sql/schema.sql` in both directions, so a constraint added to the database
  without being added here fails the build, and vice versa;
- the same tuples can back the API's `Literal`s, which is the other half of the
  drift: three copies of the todo status list existed and one disagreed.

**Not everything with quoted values belongs here.** Five CHECKs in the schema
are conditional rules that happen to mention literals —
`invoices_direction_counterparty_ck`, `policies_published_attribution_ck` and
friends. A rule like "a restricted policy must name a capability" is logic, not
a vocabulary, and flattening it into a value list would lose it.
"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, MetaData

# (table, column) -> the values that column may hold.
#
# Sorted as the DDL sorts them so a diff against `sql/schema.sql` reads
# cleanly. The list is the constraint; the order is not.
COLUMN_VOCABULARIES: dict[tuple[str, str], tuple[str, ...]] = {
    ("approval_records", "action"): (
        "approved", "commented", "rejected", "returned", "submitted",
    ),
    ("document_parties", "entity_type"): ("contract", "opportunity", "project"),
    ("approval_records", "entity_type"): (
        "approval_target", "budget", "budget_change", "business_object", "campaign", "contract", "employee_leave",
        "event", "expense_claim",
        "invoice", "lead", "opportunity", "payment", "picklist",
        "purchase_order", "purchase_request", "sales_order", "sales_quotation",
        "shipment", "timesheet_header",
    ),
    ("billing_accounts", "unit_type"): ("currency", "points"),
    ("bills_of_materials", "status"): ("active", "archived", "draft"),
    ("purchase_orders", "order_kind"): ("order", "return"),
    ("sales_order_item_attributions", "attribution_status"): ("attributed", "unattributed"),
    ("sales_orders", "order_kind"): ("order", "return"),
    ("capabilities", "kind"): ("custom", "system"),
    ("customer_contacts", "status"): ("active", "archived"),
    ("customer_identities", "status"): ("active", "archived"),
    ("customer_identity_links", "status"): ("active", "expired", "revoked"),
    ("customer_products", "status"): ("active", "archived"),
    ("customers", "status"): ("active", "archived"),
    ("device_authorizations", "status"): ("approved", "consumed", "denied", "pending"),
    ("employees", "status"): ("active", "inactive"),
    ("fin_account_transactions", "trans_type"): (
        "adjustment", "deposit", "fee", "interest", "opening", "refund",
        "transfer_in", "transfer_out", "withdrawal",
    ),
    ("facilities", "status"): ("active", "archived"),
    ("fin_accounts", "status"): ("active", "archived"),
    ("enterprise_pilot_applications", "status"): (
        "accepted", "contacted", "rejected", "submitted",
    ),
    ("object_type_definitions", "entity_kind"): ("builtin", "business_object"),
    ("object_type_definitions", "status"): ("active", "archived"),
    ("pending_registrations", "status"): (
        "approved", "pending_email", "pending_review", "rejected",
    ),
    ("platform_admins", "status"): ("active", "disabled"),
    ("business_rules", "entity_kind"): ("builtin", "business_object"),
    ("business_rules", "kind"): ("approval_flow", "data_rule", "linkage", "policy"),
    ("business_rules", "origin"): ("catalog", "tenant"),
    ("business_rules", "status"): ("draft", "published", "repealed", "superseded"),
    ("business_rules", "visibility"): ("internal", "public", "restricted"),
    ("product_categories", "status"): ("active", "archived"),
    ("product_skus", "status"): ("active", "archived"),
    ("products", "product_type"): (
        "finished_good", "raw_material", "semi_finished", "service",
    ),
    ("products", "status"): ("active", "archived"),
    ("resource_bookings", "status"): ("cancelled", "confirmed"),
    ("resources", "booking_mode"): ("exclusive", "shared"),
    ("resources", "status"): ("active", "archived", "inactive"),
    ("sales_channels", "status"): ("active", "archived"),
    ("store_facilities", "status"): ("active", "archived"),
    ("stores", "channel"): ("offline", "online"),
    ("stores", "status"): ("active", "archived"),
    ("tenant_skills", "kind"): ("custom", "product"),
    ("tenant_skills", "status"): ("active", "archived"),
    ("tenants", "status"): ("active", "inactive"),
    # `timesheet_entries.work_type` is deliberately absent. It is a
    # tenant-extensible vocabulary — `TYPE_FAMILIES` carries it, a workspace
    # defines its own values through `POST /type-options`, and the write path
    # validates against the tenant's active options. The database also carried
    # a fixed five-value CHECK, left over from before type options existed, so
    # defining a custom work type returned 201 and using it returned 500.
    # `20260813_0054` drops it; `tests/test_table_constraints.py` keeps any
    # extensible family from acquiring one again.
    ("todos", "entity_type"): (
        "approval_target", "budget", "budget_change", "business_object", "campaign", "contract", "employee_leave",
        "event", "expense_claim",
        "invoice", "lead", "opportunity", "payment", "picklist", "project",
        "purchase_order", "purchase_request", "sales_order", "sales_quotation",
        "shipment", "timesheet_header",
    ),
    ("budget_entries", "entry_type"): (
        "carry_forward_in", "carry_forward_out", "decrease", "increase", "original", "transfer_in", "transfer_out",
    ),
    ("budget_lines", "status"): ("active", "closed"),
    ("project_task_dependencies", "dependency_type"): ("FF", "FS", "SF", "SS"),
    ("project_milestones", "status"): ("cancelled", "open", "reached"),
    ("project_reports", "health"): ("amber", "green", "red"),
    ("project_reports", "status"): ("draft", "published"),
    ("invoices", "invoice_kind"): ("credit_note", "debit_note", "invoice"),
    ("ledger_accounts", "account_type"): ("asset", "equity", "expense", "income", "liability"),
    ("ledger_accounts", "status"): ("active", "archived"),
    ("statement_layouts", "statement"): ("balance_sheet", "cash_summary", "income_statement"),
    ("statement_layouts", "status"): ("active", "archived"),
    ("statement_layout_rows", "kind"): ("accounts", "heading", "total"),
    ("customer_statements", "status"): ("confirmed", "disputed", "draft", "sent", "superseded"),
    ("price_rules", "rule_type"): ("amount_off", "fixed_price", "percent_off"),
    ("price_rules", "status"): ("active", "archived"),
    ("customer_statement_items", "entity_type"): ("invoice", "invoice_offset", "payment", "payment_application", "sales_order", "order_invoiced"),
    ("accounting_periods", "status"): ("closed", "open"),
    ("journal_entries", "status"): ("draft", "posted"),
    ("budgets", "direction"): ("income", "spend"),
    ("cost_centers", "status"): ("active", "archived"),
    ("communication_events", "direction"): ("inbound", "outbound"),
    ("contracts", "side"): ("purchase", "sales"),
    ("shipments", "direction"): ("inbound", "outbound"),
    ("todos", "status"): ("cancelled", "completed", "open"),
    ("users", "status"): ("active", "disabled", "invited"),
    ("vendors", "status"): ("active", "archived"),
}

# Three constraints predate the `_chk` convention and are named `_ck` in the
# database. The name is what a Postgres error message prints, so it is matched
# rather than corrected — renaming a live constraint buys nothing and costs a
# migration on every environment.
CONSTRAINT_NAME_OVERRIDES: dict[tuple[str, str], str] = {
    ("billing_accounts", "unit_type"): "billing_accounts_unit_type_ck",
    # `policies` became `business_rules` (20261006_0097); the rename kept the
    # constraint names, which is what an error message prints
    ("business_rules", "status"): "policies_status_ck",
    ("business_rules", "visibility"): "policies_visibility_ck",
}


def constraint_name(table: str, column: str) -> str:
    return CONSTRAINT_NAME_OVERRIDES.get((table, column), f"{table}_{column}_chk")


def check_expression(table: str, column: str) -> str:
    values = ", ".join(f"'{value}'" for value in COLUMN_VOCABULARIES[(table, column)])
    return f"{column} in ({values})"


# Everything else the schema enforces: non-negative money, ordered date
# ranges, "a rate needs a basis", "a published policy names its publisher".
# Not vocabularies, so they carry an expression rather than a value list — but
# invisible to SQLite for exactly the same reason, which is what matters here.
#
# The text is the shipped DDL's, with Postgres casts stripped so both dialects
# accept it. `tests/test_table_constraints.py` checks the set against
# `sql/schema.sql`; it deliberately does not compare expression text, because
# `(0)::numeric` and `0` mean the same thing and pinning the spelling would
# turn every dump-format change into a failure.
TABLE_INVARIANTS: dict[str, tuple[str, str]] = {
    # The bank register's money honesty, enforced where SQLite-backed tests
    # can also witness it (the varchar(10) lesson):
    "fin_account_trans_amount_nonzero_ck": (
        "fin_account_transactions", "amount <> 0"),
    "fin_account_trans_sign_ck": (
        "fin_account_transactions",
        "(trans_type NOT IN ('deposit', 'interest', 'transfer_in') OR amount > 0) "
        "AND (trans_type NOT IN ('withdrawal', 'fee', 'transfer_out') OR amount < 0)"),
    "fin_account_trans_net_ck": (
        "fin_account_transactions",
        "gross_amount IS NULL OR fee_amount IS NULL OR amount = gross_amount - fee_amount"),
    "approval_records_round_no_chk": ("approval_records", "round_no >= 1"),
    "approval_records_sequence_no_chk": ("approval_records", "sequence_no >= 1"),
    "approval_records_source_chk": ("approval_records", "(source in ('web', 'api', 'ai', 'system')) OR (source IS NULL)"),
    "attachments_size_chk": ("attachments", "size_bytes >= 0"),
    "billing_accounts_credit_limit_ck": ("billing_accounts", "credit_limit >= 0"),
    "business_object_links_distinct_objects_chk": ("business_object_links", "source_object_id <> target_object_id"),
    "budget_change_lines_amount_chk": ("budget_change_lines", "amount <> 0"),
    "budget_entries_sign_chk": ("budget_entries", "((entry_type in ('original', 'increase', 'transfer_in', 'carry_forward_in')) AND (amount > 0)) OR ((entry_type in ('decrease', 'transfer_out', 'carry_forward_out')) AND (amount < 0))"),
    "budget_lines_dimension_chk": (
        "budget_lines",
        "((parent_line_id IS NULL) AND (employee_id IS NULL) AND (territory_id IS NULL) AND (customer_id IS NULL) AND (product_category_id IS NULL) AND (store_id IS NULL) AND (sales_channel_id IS NULL)) "
        "OR ((parent_line_id IS NOT NULL) AND ("
        "(case when employee_id is null then 0 else 1 end) "
        "+ (case when territory_id is null then 0 else 1 end) "
        "+ (case when customer_id is null then 0 else 1 end) "
        "+ (case when product_category_id is null then 0 else 1 end) "
        "+ (case when store_id is null then 0 else 1 end) "
        "+ (case when sales_channel_id is null then 0 else 1 end) = 1))",
    ),
    "budget_lines_period_chk": ("budget_lines", "(period_end IS NULL) OR (period_start IS NULL) OR (period_end >= period_start)"),
    "budgets_period_chk": ("budgets", "period_end >= period_start"),
    "project_tasks_not_own_parent_chk": ("project_tasks", "(parent_task_id IS NULL) OR (parent_task_id <> id)"),
    "project_tasks_planned_order_chk": ("project_tasks", "(planned_start IS NULL) OR (planned_end IS NULL) OR (planned_end >= planned_start)"),
    "project_tasks_actual_order_chk": ("project_tasks", "(actual_start IS NULL) OR (actual_end IS NULL) OR (actual_end >= actual_start)"),
    "project_tasks_planned_hours_chk": ("project_tasks", "(planned_hours IS NULL) OR (planned_hours >= 0)"),
    "project_task_dependencies_not_self_chk": ("project_task_dependencies", "predecessor_task_id <> successor_task_id"),
    "project_milestones_reached_chk": ("project_milestones", "((status = 'reached') AND (reached_on IS NOT NULL) AND (confirmed_by IS NOT NULL)) OR ((status <> 'reached') AND (reached_on IS NULL))"),
    "project_issues_resolution_chk": ("project_issues", "(resolved_at IS NULL) OR (resolution IS NOT NULL)"),
    "project_reports_period_order_chk": ("project_reports", "period_end >= period_start"),
    "project_reports_revision_chk": ("project_reports", "revision >= 1"),
    "project_baselines_no_chk": ("project_baselines", "baseline_no >= 1"),
    "project_reports_published_chk": ("project_reports", "((status = 'published') AND (published_at IS NOT NULL) AND (figures IS NOT NULL)) OR ((status = 'draft') AND (published_at IS NULL))"),
    "invoices_note_original_chk": ("invoices", "((invoice_kind = 'invoice') AND (original_invoice_id IS NULL)) OR ((invoice_kind <> 'invoice') AND (original_invoice_id IS NOT NULL))"),
    "ledger_accounts_subledger_chk": ("ledger_accounts", "(subledger in ('customer', 'employee', 'vendor')) OR (subledger IS NULL)"),
    "payment_applications_conversion_chk": ("payment_applications", "((target_amount IS NULL) AND (exchange_rate IS NULL) AND (exchange_rate_id IS NULL)) OR ((target_amount IS NOT NULL) AND (exchange_rate > 0) AND (((target_amount > 0) AND (amount_applied > 0)) OR ((target_amount < 0) AND (amount_applied < 0))))"),
    "exchange_rates_rate_chk": ("exchange_rates", "rate > 0"),
    "exchange_rates_pair_chk": ("exchange_rates", "from_currency <> to_currency"),
    "exchange_rates_source_chk": ("exchange_rates", "length(trim(source)) > 0"),
    "ledger_accounts_cash_asset_chk": ("ledger_accounts", "(is_cash = false) OR (account_type = 'asset')"),
    "ledger_accounts_not_own_parent_chk": ("ledger_accounts", "(parent_id IS NULL) OR (parent_id <> id)"),
    "accounting_settings_fiscal_month_chk": ("accounting_settings", "(fiscal_year_start_month >= 1) AND (fiscal_year_start_month <= 12)"),
    "accounting_periods_order_chk": ("accounting_periods", "period_end >= period_start"),
    "journal_entries_source_pair_chk": ("journal_entries", "((source_type IS NULL) AND (source_id IS NULL) AND (source_event IS NULL)) OR ((source_type IS NOT NULL) AND (source_id IS NOT NULL))"),
    "journal_entries_posted_stamp_chk": ("journal_entries", "(status = 'draft') OR (posted_at IS NOT NULL)"),
    "ledger_waivers_reason_chk": ("ledger_waivers", "length(trim(reason)) > 0"),
    "statement_layouts_confirmed_chk": ("statement_layouts", "length(trim(confirmed_by)) > 0"),
    "statement_layouts_default_active_chk": ("statement_layouts", "(is_default = false) OR (status = 'active')"),
    "statement_layout_rows_sign_chk": ("statement_layout_rows", "(sign = 1) OR (sign = -1)"),
    "customer_statements_period_chk": ("customer_statements", "period_end >= period_start"),
    "price_rules_value_chk": ("price_rules", "((rule_type = 'fixed_price') AND (value >= 0)) OR ((rule_type = 'percent_off') AND (value > 0) AND (value <= 100)) OR ((rule_type = 'amount_off') AND (value > 0))"),
    "price_rules_currency_chk": ("price_rules", "(rule_type = 'percent_off') OR (currency IS NOT NULL)"),
    "price_rules_base_chk": ("price_rules", "((rule_type = 'fixed_price') AND (base_price_type IS NULL)) OR ((rule_type <> 'fixed_price') AND (base_price_type IS NOT NULL))"),
    "price_rules_goods_chk": ("price_rules", "(product_id IS NOT NULL) OR (sku_id IS NOT NULL) OR (product_category_id IS NOT NULL)"),
    "price_rules_quantity_chk": ("price_rules", "(min_quantity IS NULL) OR (min_quantity > 0)"),
    "price_rules_window_chk": ("price_rules", "(effective_from IS NULL) OR (effective_to IS NULL) OR (effective_to > effective_from)"),
    "customer_statements_totals_chk": ("customer_statements", "(charged_total >= 0) AND (credited_total >= 0)"),
    "customer_statements_balance_chk": ("customer_statements", "closing_balance = ((opening_balance + charged_total) - credited_total)"),
    "customer_statements_sent_chk": ("customer_statements", "((sent_at IS NULL) AND (sent_by IS NULL) AND (sent_via IS NULL)) OR ((sent_at IS NOT NULL) AND (length(trim(sent_via)) > 0))"),
    "customer_statements_answer_chk": ("customer_statements", "((answered_at IS NULL) AND (answered_by IS NULL) AND (answer IS NULL)) OR ((answered_at IS NOT NULL) AND (length(trim(answered_by)) > 0) AND (sent_at IS NOT NULL))"),
    "customer_statement_items_side_chk": ("customer_statement_items", "((charge > 0) AND (credit = 0)) OR ((credit > 0) AND (charge = 0))"),
    "statement_layout_rows_shape_chk": ("statement_layout_rows", "((kind = 'accounts') AND (accounts IS NOT NULL) AND (formula IS NULL)) OR ((kind = 'total') AND (formula IS NOT NULL) AND (accounts IS NULL)) OR ((kind = 'heading') AND (accounts IS NULL) AND (formula IS NULL))"),
    "ledger_waivers_revoked_chk": ("ledger_waivers", "((revoked_at IS NULL) AND (revoked_by IS NULL)) OR ((revoked_at IS NOT NULL) AND (revoked_by IS NOT NULL))"),
    "journal_lines_side_chk": ("journal_lines", "((debit > 0) AND (credit = 0)) OR ((credit > 0) AND (debit = 0))"),
    "journal_lines_foreign_chk": ("journal_lines", "((currency IS NULL) AND (foreign_amount IS NULL) AND (exchange_rate IS NULL)) OR ((currency IS NOT NULL) AND (foreign_amount IS NOT NULL) AND (exchange_rate > 0))"),
    "cost_centers_not_own_parent_chk": ("cost_centers", "(parent_id IS NULL) OR (parent_id <> id)"),
    "contracts_side_counterparty_chk": ("contracts", "((side = 'purchase') AND (customer_id IS NULL)) OR ((side = 'sales') AND (vendor_id IS NULL))"),
    "customer_identity_links_confidence_chk": ("customer_identity_links", "(confidence IS NULL) OR ((confidence >= 0) AND (confidence <= 1))"),
    "customer_identity_links_distinct_chk": ("customer_identity_links", "left_identity_id <> right_identity_id"),
    "customer_identity_links_period_chk": ("customer_identity_links", "(effective_to IS NULL) OR (effective_from IS NULL) OR (effective_to >= effective_from)"),
    "customer_identity_links_revoked_chk": ("customer_identity_links", "(status <> 'revoked') OR ((revoked_at IS NOT NULL) AND (revoke_reason IS NOT NULL))"),
    "customers_kind_ck": ("customers", "(customer_kind IS NULL) OR (customer_kind in ('person', 'company'))"),
    "employee_leaves_duration_ck": ("employee_leaves", "duration_days > 0"),
    "employee_leaves_period_ck": ("employee_leaves", "thru_date >= from_date"),
    "enterprise_pilot_applications_weekly_users_chk": ("enterprise_pilot_applications", "(weekly_active_agent_users IS NULL) OR ((weekly_active_agent_users >= 0) AND (weekly_active_agent_users <= 1000000))"),
    "expense_items_amount_chk": ("expense_items", "amount > 0"),
    "expense_items_tax_amount_chk": ("expense_items", "(tax_amount IS NULL) OR (tax_amount >= 0)"),
    "invoices_direction_counterparty_ck": ("invoices", "((direction = 'sales') AND (customer_id IS NOT NULL) AND (vendor_id IS NULL) AND (payee_employee_id IS NULL)) OR ((direction = 'purchase') AND (vendor_id IS NOT NULL) AND (customer_id IS NULL) AND (payee_employee_id IS NULL)) OR ((direction = 'payroll') AND (payee_employee_id IS NOT NULL) AND (customer_id IS NULL) AND (vendor_id IS NULL)) OR ((direction = 'reimbursement') AND (payee_employee_id IS NOT NULL) AND (customer_id IS NULL) AND (vendor_id IS NULL))"),
    "object_type_definitions_version_chk": ("object_type_definitions", "version >= 1"),
    "pay_histories_amount_ck": ("pay_histories", "(amount IS NULL) OR (amount >= 0)"),
    "pay_histories_period_ck": ("pay_histories", "(effective_thru IS NULL) OR (effective_thru >= effective_from)"),
    "pay_histories_rate_basis_ck": ("pay_histories", "(rate IS NULL) OR (basis IS NOT NULL)"),
    "pay_histories_rate_ck": ("pay_histories", "(rate IS NULL) OR (rate >= 0)"),
    "pay_histories_states_something_ck": ("pay_histories", "(amount IS NOT NULL) OR (rate IS NOT NULL) OR (formula IS NOT NULL)"),
    "payment_applications_item_needs_invoice_ck": ("payment_applications", "(invoice_item_id IS NULL) OR (invoice_id IS NOT NULL)"),
    "payments_amount_positive_ck": ("payments", "amount > 0"),
    "policies_effective_period_ck": ("business_rules", "(effective_thru IS NULL) OR (effective_from IS NULL) OR (effective_thru >= effective_from)"),
    "policies_published_attribution_ck": ("business_rules", "(status <> 'published') OR ((published_at IS NOT NULL) AND (published_by IS NOT NULL))"),
    "policies_restricted_needs_capability_ck": ("business_rules", "(visibility <> 'restricted') OR (required_capability IS NOT NULL)"),
    "business_rules_scope_ck": ("business_rules", "(kind = 'policy') OR ((entity_kind IS NOT NULL) AND (object_type IS NOT NULL) AND (name IS NOT NULL))"),
    "business_rules_category_ck": ("business_rules", "(kind <> 'policy') OR (category IS NOT NULL)"),
    "product_prices_period_chk": ("product_prices", "(effective_to IS NULL) OR (effective_from IS NULL) OR (effective_to >= effective_from)"),
    "product_skus_list_price_chk": ("product_skus", "(list_price IS NULL) OR (list_price >= 0)"),
    "products_list_price_chk": ("products", "(list_price IS NULL) OR (list_price >= 0)"),
    "projects_date_chk": ("projects", "(end_date IS NULL) OR (start_date IS NULL) OR (end_date >= start_date)"),
    "purchase_order_items_quantity_chk": ("purchase_order_items", "quantity <> 0"),
    "purchase_orders_total_amount_chk": ("purchase_orders", "(order_kind <> 'return') OR (total_amount IS NULL) OR (total_amount <= 0)"),
    "purchase_request_items_amount_chk": ("purchase_request_items", "(amount IS NULL) OR (amount >= 0)"),
    "purchase_request_items_quantity_chk": ("purchase_request_items", "quantity > 0"),
    "purchase_request_items_unit_price_chk": ("purchase_request_items", "(unit_price IS NULL) OR (unit_price >= 0)"),
    "resource_bookings_period_chk": ("resource_bookings", "end_at > start_at"),
    "resource_bookings_quantity_chk": ("resource_bookings", "quantity >= 1"),
    "resources_capacity_chk": ("resources", "(capacity IS NULL) OR (capacity >= 1)"),
    "resources_max_quantity_chk": ("resources", "(max_quantity IS NULL) OR (max_quantity >= 1)"),
    "sales_order_item_attributions_ratio_chk": ("sales_order_item_attributions", "(share_ratio > 0) AND (share_ratio <= 1)"),
    "sales_order_item_attributions_status_employee_chk": ("sales_order_item_attributions", "((attribution_status = 'attributed') AND (employee_id IS NOT NULL)) OR ((attribution_status = 'unattributed') AND (employee_id IS NULL))"),
    "sales_order_items_list_price_chk": ("sales_order_items", "(list_price_snapshot IS NULL) OR (list_price_snapshot >= 0)"),
    "sales_order_items_quantity_chk": ("sales_order_items", "quantity <> 0"),
    "sales_order_items_tax_rate_chk": ("sales_order_items", "(tax_rate IS NULL) OR ((tax_rate >= 0) AND (tax_rate <= 100))"),
    "sales_order_items_unit_price_chk": ("sales_order_items", "(unit_price IS NULL) OR (unit_price >= 0)"),
    "sales_orders_total_amount_chk": ("sales_orders", "(order_kind <> 'return') OR (total_amount IS NULL) OR (total_amount <= 0)"),
    "sales_quotation_items_amount_chk": ("sales_quotation_items", "(amount IS NULL) OR (amount >= 0)"),
    "sales_quotation_items_list_price_chk": ("sales_quotation_items", "(list_price_snapshot IS NULL) OR (list_price_snapshot >= 0)"),
    "sales_quotation_items_quantity_chk": ("sales_quotation_items", "quantity > 0"),
    "sales_quotation_items_tax_rate_chk": ("sales_quotation_items", "(tax_rate IS NULL) OR ((tax_rate >= 0) AND (tax_rate <= 100))"),
    "sales_quotation_items_unit_price_chk": ("sales_quotation_items", "(unit_price IS NULL) OR (unit_price >= 0)"),
    "sales_quotations_revision_no_chk": ("sales_quotations", "revision_no >= 1"),
    "sales_quotations_total_amount_chk": ("sales_quotations", "(total_amount IS NULL) OR (total_amount >= 0)"),
    "stock_transfer_items_quantity_chk": ("stock_transfer_items", "quantity > 0"),
    "stock_transfer_items_received_qty_chk": ("stock_transfer_items", "(received_quantity IS NULL) OR (received_quantity >= 0)"),
    "stock_transfers_distinct_facilities_chk": ("stock_transfers", "from_facility <> to_facility"),
    "store_daily_reports_daily_target_chk": ("store_daily_reports", "(daily_target_amount IS NULL) OR (daily_target_amount >= 0)"),
    "store_daily_reports_foot_traffic_chk": ("store_daily_reports", "(foot_traffic IS NULL) OR (foot_traffic >= 0)"),
    "store_daily_reports_monthly_target_chk": ("store_daily_reports", "(monthly_target_amount IS NULL) OR (monthly_target_amount >= 0)"),
    "store_daily_reports_revision_no_chk": ("store_daily_reports", "revision_no >= 1"),
    "store_daily_reports_store_or_snapshot_chk": ("store_daily_reports", "(store_id IS NOT NULL) OR (store_name_snapshot IS NOT NULL)"),
    "store_daily_reports_temp_order_chk": ("store_daily_reports", "(temp_max_c IS NULL) OR (temp_min_c IS NULL) OR (temp_max_c >= temp_min_c)"),
    "store_daily_reports_tx_count_chk": ("store_daily_reports", "(transaction_count IS NULL) OR (transaction_count >= 0)"),
    "tenant_skills_version_chk": ("tenant_skills", "version >= 1"),
    "timesheet_entries_hours_chk": ("timesheet_entries", "(hours > 0) AND (hours <= 24)"),
    "timesheet_headers_period_chk": ("timesheet_headers", "period_end >= period_start"),
    "transfer_request_items_fulfilled_qty_chk": ("transfer_request_items", "fulfilled_quantity >= 0"),
    "transfer_request_items_requested_qty_chk": ("transfer_request_items", "requested_quantity > 0"),
    "transfer_requests_distinct_facilities_chk": ("transfer_requests", "from_facility <> to_facility"),
}


def apply_table_constraints(metadata: MetaData) -> int:
    """Attach the registered CHECKs to whichever of these tables `metadata` has.

    Called once per model module, and tolerant of tables it does not own — the
    platform tables live in a separate module and the standalone edition does
    not carry them at all.

    A constraint already declared on the class is left alone, so this can be
    adopted table by table rather than in one sweep. Where both exist the
    class's wins, which is why `tests/test_table_constraints.py` also checks
    that no table declares one of these by hand.
    """
    wanted: list[tuple[str, str, str]] = [
        (table_name, constraint_name(table_name, column), check_expression(table_name, column))
        for (table_name, column) in COLUMN_VOCABULARIES
    ]
    wanted += [
        (table_name, name, expression)
        for name, (table_name, expression) in TABLE_INVARIANTS.items()
    ]

    attached = 0
    for table_name, name, expression in wanted:
        table = metadata.tables.get(table_name)
        if table is None:
            continue
        if any(getattr(existing, "name", None) == name for existing in table.constraints):
            continue
        table.append_constraint(CheckConstraint(expression, name=name))
        attached += 1
    return attached

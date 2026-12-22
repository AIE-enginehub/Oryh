--
-- ORYH database schema — GENERATED FILE, DO NOT EDIT.
--
-- Regenerate with: scripts/dump_schema_snapshot.sh
--
-- Source of truth is alembic/versions/; this is a readable snapshot of where
-- those migrations land, dumped from a database migrated to head. The "why"
-- behind any table lives in its migration's docstring, not here.
--
-- Alembic revision: 20261222_mcp
--

--
-- PostgreSQL database dump
--



SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: oryh; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA oryh;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: accounting_periods; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.accounting_periods (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL,
    status character varying(20) DEFAULT 'open'::character varying NOT NULL,
    closed_at timestamp with time zone,
    closed_by character varying(200),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT accounting_periods_order_chk CHECK ((period_end >= period_start)),
    CONSTRAINT accounting_periods_status_chk CHECK (((status)::text = ANY ((ARRAY['closed'::character varying, 'open'::character varying])::text[])))
);


--
-- Name: accounting_settings; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.accounting_settings (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    functional_currency character varying(3) NOT NULL,
    retained_earnings_account_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    fiscal_year_start_month smallint DEFAULT 1 NOT NULL,
    CONSTRAINT accounting_settings_fiscal_month_chk CHECK (((fiscal_year_start_month >= 1) AND (fiscal_year_start_month <= 12)))
);


--
-- Name: activities; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.activities (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    customer_id uuid,
    lead_id uuid,
    opportunity_id uuid,
    contact_id uuid,
    employee_id uuid NOT NULL,
    activity_type character varying(50) NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    subject character varying(200) NOT NULL,
    content text,
    source_text text,
    outcome character varying(50),
    next_action character varying(500),
    next_action_at timestamp with time zone,
    event_id uuid,
    communication_event_id uuid,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT activities_names_a_party_check CHECK (((customer_id IS NOT NULL) OR (lead_id IS NOT NULL) OR (opportunity_id IS NOT NULL)))
);


--
-- Name: alembic_version; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: api_keys; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.api_keys (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    key_hash text NOT NULL,
    label text,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    user_id uuid,
    role text DEFAULT 'service'::text NOT NULL,
    principal_kind character varying(30) DEFAULT 'tenant_service'::character varying NOT NULL,
    expires_at timestamp with time zone,
    refresh_token_hash character varying(64),
    prior_refresh_token_hash character varying(64),
    refresh_rotated_at timestamp with time zone,
    oauth_resource character varying(500)
);


--
-- Name: approval_records; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.approval_records (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    entity_type text NOT NULL,
    entity_id uuid NOT NULL,
    round_no integer DEFAULT 1 NOT NULL,
    sequence_no integer DEFAULT 1 NOT NULL,
    action text NOT NULL,
    approver_id text,
    approver_role text,
    comment text,
    source text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    acted_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    historical_conflict_closed boolean DEFAULT false NOT NULL,
    CONSTRAINT approval_records_action_chk CHECK ((action = ANY (ARRAY['submitted'::text, 'approved'::text, 'rejected'::text, 'returned'::text, 'commented'::text]))),
    CONSTRAINT approval_records_entity_type_chk CHECK ((entity_type = ANY (ARRAY['budget'::text, 'budget_change'::text, 'campaign'::text, 'contract'::text, 'employee_leave'::text, 'event'::text, 'expense_claim'::text, 'invoice'::text, 'lead'::text, 'opportunity'::text, 'payment'::text, 'picklist'::text, 'purchase_order'::text, 'purchase_request'::text, 'sales_order'::text, 'sales_quotation'::text, 'shipment'::text, 'timesheet_header'::text, 'approval_target'::text, 'business_object'::text]))),
    CONSTRAINT approval_records_round_no_chk CHECK ((round_no >= 1)),
    CONSTRAINT approval_records_sequence_no_chk CHECK ((sequence_no >= 1)),
    CONSTRAINT approval_records_source_chk CHECK (((source = ANY (ARRAY['web'::text, 'api'::text, 'ai'::text, 'system'::text])) OR (source IS NULL)))
);


--
-- Name: attachments; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.attachments (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    filename text NOT NULL,
    content_type text NOT NULL,
    size_bytes integer NOT NULL,
    sha256 text NOT NULL,
    content bytea NOT NULL,
    uploaded_by text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT attachments_size_chk CHECK ((size_bytes >= 0))
);


--
-- Name: audit_logs; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.audit_logs (
    id bigint NOT NULL,
    tenant_id uuid NOT NULL,
    action text NOT NULL,
    entity_type text NOT NULL,
    entity_id uuid NOT NULL,
    actor text,
    detail_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: audit_logs_id_seq; Type: SEQUENCE; Schema: oryh; Owner: -
--

CREATE SEQUENCE oryh.audit_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: audit_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: oryh; Owner: -
--

ALTER SEQUENCE oryh.audit_logs_id_seq OWNED BY oryh.audit_logs.id;


--
-- Name: billing_account_entries; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.billing_account_entries (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    billing_account_id uuid NOT NULL,
    amount numeric(14,2) NOT NULL,
    reason character varying(30) NOT NULL,
    description character varying(500),
    entity_type character varying(50),
    entity_id uuid,
    expires_at timestamp with time zone,
    effective_at timestamp with time zone DEFAULT now() NOT NULL,
    idempotency_key character varying(64),
    created_by character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    idempotency_seq integer
);


--
-- Name: billing_accounts; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.billing_accounts (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    account_code character varying(64) NOT NULL,
    name character varying(200) NOT NULL,
    unit_type character varying(10) NOT NULL,
    unit character varying(30) NOT NULL,
    customer_id uuid,
    vendor_id uuid,
    employee_id uuid,
    owner_name_snapshot character varying(200),
    credit_limit numeric(14,2) DEFAULT 0 NOT NULL,
    balance numeric(14,2) DEFAULT 0 NOT NULL,
    valid_from date,
    valid_until date,
    status text DEFAULT 'active'::text NOT NULL,
    external_account_id character varying(64),
    description text,
    remarks text,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT billing_accounts_credit_limit_ck CHECK ((credit_limit >= (0)::numeric)),
    CONSTRAINT billing_accounts_single_owner_ck CHECK ((((
CASE
    WHEN (customer_id IS NULL) THEN 0
    ELSE 1
END +
CASE
    WHEN (vendor_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (employee_id IS NULL) THEN 0
    ELSE 1
END) = 1)),
    CONSTRAINT billing_accounts_unit_type_ck CHECK (((unit_type)::text = ANY ((ARRAY['currency'::character varying, 'points'::character varying])::text[])))
);


--
-- Name: bills_of_materials; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.bills_of_materials (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    product_id uuid NOT NULL,
    bom_code character varying(64),
    version character varying(50),
    output_quantity numeric(14,4) DEFAULT 1 NOT NULL,
    status character varying(20) DEFAULT 'draft'::character varying NOT NULL,
    remarks text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT bills_of_materials_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying, 'draft'::character varying])::text[])))
);


--
-- Name: bom_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.bom_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    bom_id uuid NOT NULL,
    line_no integer,
    component_product_id uuid NOT NULL,
    quantity numeric(14,4) NOT NULL,
    unit character varying(50),
    scrap_rate numeric(5,2),
    description character varying(500),
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: budget_change_lines; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.budget_change_lines (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    change_id uuid NOT NULL,
    line_no integer,
    budget_line_id uuid NOT NULL,
    period_month date NOT NULL,
    amount numeric(14,2) NOT NULL,
    note text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT budget_change_lines_amount_chk CHECK ((amount <> (0)::numeric))
);


--
-- Name: budget_changes; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.budget_changes (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    change_no character varying(64) NOT NULL,
    budget_id uuid NOT NULL,
    change_type character varying(50) DEFAULT 'original'::character varying NOT NULL,
    employee_id uuid NOT NULL,
    reason text NOT NULL,
    status character varying(50) DEFAULT 'draft'::character varying NOT NULL,
    submitted_at timestamp with time zone,
    posted_at timestamp with time zone,
    posted_by character varying(100),
    source_budget_id uuid,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: budget_entries; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.budget_entries (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    budget_id uuid NOT NULL,
    budget_line_id uuid NOT NULL,
    change_id uuid NOT NULL,
    change_line_id uuid NOT NULL,
    entry_type character varying(20) NOT NULL,
    period_month date NOT NULL,
    amount numeric(14,2) NOT NULL,
    created_by character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT budget_entries_entry_type_chk CHECK (((entry_type)::text = ANY ((ARRAY['carry_forward_in'::character varying, 'carry_forward_out'::character varying, 'decrease'::character varying, 'increase'::character varying, 'original'::character varying, 'transfer_in'::character varying, 'transfer_out'::character varying])::text[]))),
    CONSTRAINT budget_entries_sign_chk CHECK (((((entry_type)::text = ANY ((ARRAY['original'::character varying, 'increase'::character varying, 'transfer_in'::character varying, 'carry_forward_in'::character varying])::text[])) AND (amount > (0)::numeric)) OR (((entry_type)::text = ANY ((ARRAY['decrease'::character varying, 'transfer_out'::character varying, 'carry_forward_out'::character varying])::text[])) AND (amount < (0)::numeric))))
);


--
-- Name: budget_lines; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.budget_lines (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    budget_id uuid NOT NULL,
    line_code character varying(64) NOT NULL,
    name character varying(200) NOT NULL,
    category character varying(50) DEFAULT 'other'::character varying NOT NULL,
    owner_employee_id uuid,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    sort_order integer,
    description text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    parent_line_id uuid,
    employee_id uuid,
    territory_id uuid,
    customer_id uuid,
    product_category_id uuid,
    store_id uuid,
    sales_channel_id uuid,
    period_start date,
    period_end date,
    CONSTRAINT budget_lines_dimension_chk CHECK ((((parent_line_id IS NULL) AND (employee_id IS NULL) AND (territory_id IS NULL) AND (customer_id IS NULL) AND (product_category_id IS NULL) AND (store_id IS NULL) AND (sales_channel_id IS NULL)) OR ((parent_line_id IS NOT NULL) AND ((((((
CASE
    WHEN (employee_id IS NULL) THEN 0
    ELSE 1
END +
CASE
    WHEN (territory_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (customer_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (product_category_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (store_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (sales_channel_id IS NULL) THEN 0
    ELSE 1
END) = 1)))),
    CONSTRAINT budget_lines_period_chk CHECK (((period_end IS NULL) OR (period_start IS NULL) OR (period_end >= period_start))),
    CONSTRAINT budget_lines_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'closed'::character varying])::text[])))
);


--
-- Name: budgets; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.budgets (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    budget_no character varying(64) NOT NULL,
    name character varying(200) NOT NULL,
    direction character varying(10) DEFAULT 'spend'::character varying NOT NULL,
    budget_type character varying(50) DEFAULT 'operating'::character varying NOT NULL,
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL,
    owner_employee_id uuid,
    status character varying(50) DEFAULT 'draft'::character varying NOT NULL,
    activated_at timestamp with time zone,
    closed_at timestamp with time zone,
    description text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    cost_center_id uuid,
    CONSTRAINT budgets_direction_chk CHECK (((direction)::text = ANY ((ARRAY['income'::character varying, 'spend'::character varying])::text[]))),
    CONSTRAINT budgets_period_chk CHECK ((period_end >= period_start))
);


--
-- Name: business_object_links; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.business_object_links (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    source_object_id uuid NOT NULL,
    target_object_id uuid NOT NULL,
    link_type text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT business_object_links_distinct_objects_chk CHECK ((source_object_id <> target_object_id))
);


--
-- Name: business_objects; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.business_objects (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    object_type text NOT NULL,
    title text NOT NULL,
    summary text,
    payload_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    source_text text,
    status text DEFAULT 'open'::text NOT NULL,
    created_by text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by text,
    delete_reason text
);


--
-- Name: business_rules; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.business_rules (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    code character varying(255) NOT NULL,
    version integer DEFAULT 1 NOT NULL,
    category character varying(30),
    title character varying(200) NOT NULL,
    summary text,
    body text NOT NULL,
    rules_json jsonb,
    visibility character varying(20) DEFAULT 'internal'::character varying NOT NULL,
    required_capability character varying(100),
    status character varying(20) DEFAULT 'draft'::character varying NOT NULL,
    effective_from date,
    effective_thru date,
    published_at timestamp with time zone,
    published_by character varying(100),
    supersedes_id uuid,
    attachment_id uuid,
    owner_employee_id uuid,
    created_by character varying(100),
    deleted_at timestamp with time zone,
    deleted_by character varying(100),
    delete_reason text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    kind character varying(20) DEFAULT 'policy'::character varying NOT NULL,
    entity_kind character varying(20),
    object_type character varying(100),
    name character varying(100),
    origin character varying(20) DEFAULT 'tenant'::character varying NOT NULL,
    catalog_hash character varying(64),
    CONSTRAINT business_rules_category_ck CHECK ((((kind)::text <> 'policy'::text) OR (category IS NOT NULL))),
    CONSTRAINT business_rules_entity_kind_chk CHECK (((entity_kind)::text = ANY ((ARRAY['builtin'::character varying, 'business_object'::character varying])::text[]))),
    CONSTRAINT business_rules_kind_ck CHECK (((kind)::text = ANY ((ARRAY['policy'::character varying, 'approval_flow'::character varying, 'data_rule'::character varying, 'linkage'::character varying])::text[]))),
    CONSTRAINT business_rules_origin_chk CHECK (((origin)::text = ANY ((ARRAY['catalog'::character varying, 'tenant'::character varying])::text[]))),
    CONSTRAINT business_rules_scope_ck CHECK ((((kind)::text = 'policy'::text) OR ((entity_kind IS NOT NULL) AND (object_type IS NOT NULL) AND (name IS NOT NULL)))),
    CONSTRAINT policies_effective_period_ck CHECK (((effective_thru IS NULL) OR (effective_from IS NULL) OR (effective_thru >= effective_from))),
    CONSTRAINT policies_published_attribution_ck CHECK ((((status)::text <> 'published'::text) OR ((published_at IS NOT NULL) AND (published_by IS NOT NULL)))),
    CONSTRAINT policies_restricted_needs_capability_ck CHECK ((((visibility)::text <> 'restricted'::text) OR (required_capability IS NOT NULL))),
    CONSTRAINT policies_status_ck CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'published'::character varying, 'superseded'::character varying, 'repealed'::character varying])::text[]))),
    CONSTRAINT policies_visibility_ck CHECK (((visibility)::text = ANY ((ARRAY['internal'::character varying, 'restricted'::character varying, 'public'::character varying])::text[])))
);


--
-- Name: campaign_members; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.campaign_members (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    campaign_id uuid NOT NULL,
    lead_id uuid,
    customer_id uuid,
    contact_id uuid,
    member_status character varying(50) DEFAULT 'targeted'::character varying NOT NULL,
    responded_at timestamp with time zone,
    remarks text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT campaign_members_one_party_check CHECK (((lead_id IS NOT NULL) <> (customer_id IS NOT NULL)))
);


--
-- Name: campaigns; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.campaigns (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    campaign_no character varying(64) NOT NULL,
    name character varying(200) NOT NULL,
    campaign_type character varying(50),
    parent_campaign_id uuid,
    employee_id uuid NOT NULL,
    start_date date,
    end_date date,
    budget numeric(14,2),
    actual_cost numeric(14,2),
    expected_revenue numeric(14,2),
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    status character varying(50) DEFAULT 'planned'::character varying NOT NULL,
    description text,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: capabilities; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.capabilities (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    name text NOT NULL,
    kind text DEFAULT 'custom'::text NOT NULL,
    title text,
    description text,
    scopable boolean DEFAULT false NOT NULL,
    created_by text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT capabilities_kind_chk CHECK ((kind = ANY (ARRAY['system'::text, 'custom'::text])))
);


--
-- Name: communication_events; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.communication_events (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    channel character varying(50) NOT NULL,
    direction character varying(20) NOT NULL,
    subject character varying(500),
    body text,
    from_address character varying(320),
    to_addresses jsonb DEFAULT '[]'::jsonb NOT NULL,
    cc_addresses jsonb DEFAULT '[]'::jsonb NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    message_id character varying(255),
    thread_id character varying(255),
    employee_id uuid,
    customer_id uuid,
    lead_id uuid,
    opportunity_id uuid,
    contact_id uuid,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT communication_events_direction_check CHECK (((direction)::text = ANY ((ARRAY['inbound'::character varying, 'outbound'::character varying])::text[]))),
    CONSTRAINT communication_events_names_a_party_check CHECK (((customer_id IS NOT NULL) OR (lead_id IS NOT NULL) OR (opportunity_id IS NOT NULL) OR (contact_id IS NOT NULL)))
);


--
-- Name: contract_documents; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.contract_documents (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    contract_id uuid NOT NULL,
    attachment_id uuid NOT NULL,
    document_type character varying(50) DEFAULT 'other'::character varying NOT NULL,
    sort_order integer,
    page_no integer,
    caption character varying(200),
    extracted_text text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: contract_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.contract_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    contract_id uuid NOT NULL,
    line_no integer,
    product_id uuid,
    description character varying(500),
    quantity numeric(14,4),
    unit character varying(50),
    unit_price numeric(12,2),
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    delivery_note character varying(500),
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: contract_terms; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.contract_terms (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    contract_id uuid NOT NULL,
    term_type character varying(50) NOT NULL,
    clause_ref character varying(50),
    title character varying(200),
    content text NOT NULL,
    summary text,
    document_id uuid,
    page_no integer,
    sort_order integer,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: contracts; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.contracts (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    contract_no character varying(64) NOT NULL,
    title character varying(200) NOT NULL,
    contract_type character varying(50) NOT NULL,
    vendor_id uuid,
    customer_id uuid,
    counterparty_name_snapshot character varying(200),
    total_amount numeric(14,2),
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    signed_date date,
    effective_from date,
    effective_to date,
    our_signatory character varying(100),
    counterparty_signatory character varying(100),
    employee_id uuid,
    parent_contract_id uuid,
    summary text,
    status character varying(50) DEFAULT 'draft'::character varying NOT NULL,
    signed_at timestamp with time zone,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    opportunity_id uuid,
    upstream_jsonb jsonb,
    side character varying(10) NOT NULL,
    CONSTRAINT contracts_one_counterparty_check CHECK (((vendor_id IS NULL) OR (customer_id IS NULL))),
    CONSTRAINT contracts_side_chk CHECK (((side)::text = ANY ((ARRAY['purchase'::character varying, 'sales'::character varying])::text[]))),
    CONSTRAINT contracts_side_counterparty_chk CHECK (((((side)::text = 'purchase'::text) AND (customer_id IS NULL)) OR (((side)::text = 'sales'::text) AND (vendor_id IS NULL))))
);


--
-- Name: cost_centers; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.cost_centers (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    cost_center_code character varying(64) NOT NULL,
    name character varying(200) NOT NULL,
    parent_id uuid,
    description text,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT cost_centers_not_own_parent_chk CHECK (((parent_id IS NULL) OR (parent_id <> id))),
    CONSTRAINT cost_centers_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: customer_contacts; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.customer_contacts (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    name character varying(100) NOT NULL,
    title character varying(100),
    phone character varying(50),
    wechat character varying(100),
    email character varying(320),
    is_primary boolean DEFAULT false NOT NULL,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    remarks text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT customer_contacts_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: customer_identities; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.customer_identities (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    source character varying(50) NOT NULL,
    external_id character varying(128) NOT NULL,
    identity_kind character varying(50),
    customer_id uuid,
    display_name character varying(200),
    phone character varying(50),
    union_id character varying(128),
    card_no character varying(64),
    registered_at timestamp with time zone,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT customer_identities_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: customer_identity_links; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.customer_identity_links (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    left_identity_id uuid NOT NULL,
    right_identity_id uuid NOT NULL,
    link_type character varying(50) DEFAULT 'same_person'::character varying NOT NULL,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    evidence_type character varying(50) NOT NULL,
    confidence numeric(4,3),
    evidence_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    effective_from timestamp with time zone,
    effective_to timestamp with time zone,
    asserted_by character varying(100),
    revoked_at timestamp with time zone,
    revoked_by character varying(100),
    revoke_reason text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT customer_identity_links_confidence_chk CHECK (((confidence IS NULL) OR ((confidence >= (0)::numeric) AND (confidence <= (1)::numeric)))),
    CONSTRAINT customer_identity_links_distinct_chk CHECK ((left_identity_id <> right_identity_id)),
    CONSTRAINT customer_identity_links_period_chk CHECK (((effective_to IS NULL) OR (effective_from IS NULL) OR (effective_to >= effective_from))),
    CONSTRAINT customer_identity_links_revoked_chk CHECK ((((status)::text <> 'revoked'::text) OR ((revoked_at IS NOT NULL) AND (revoke_reason IS NOT NULL)))),
    CONSTRAINT customer_identity_links_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'expired'::character varying, 'revoked'::character varying])::text[])))
);


--
-- Name: customer_products; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.customer_products (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    product_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    customer_product_code character varying(64),
    customer_product_name character varying(200),
    agreed_price numeric(12,2),
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    min_order_quantity numeric(12,2),
    order_increment numeric(12,2),
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT customer_products_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: customer_relations; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.customer_relations (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    related_customer_id uuid NOT NULL,
    relation_type character varying(50) NOT NULL,
    effective_from date,
    effective_to date,
    remarks text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT customer_relations_period_ck CHECK (((effective_to IS NULL) OR (effective_from IS NULL) OR (effective_to >= effective_from))),
    CONSTRAINT customer_relations_two_parties_ck CHECK ((customer_id <> related_customer_id))
);


--
-- Name: customer_statement_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.customer_statement_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    statement_id uuid NOT NULL,
    line_no integer NOT NULL,
    occurred_on date NOT NULL,
    entity_type character varying(30) NOT NULL,
    entity_id uuid NOT NULL,
    reference character varying(100),
    description text,
    due_date date,
    charge numeric(14,2) DEFAULT 0 NOT NULL,
    credit numeric(14,2) DEFAULT 0 NOT NULL,
    balance_after numeric(14,2) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT customer_statement_items_entity_type_chk CHECK (((entity_type)::text = ANY ((ARRAY['invoice'::character varying, 'invoice_offset'::character varying, 'payment'::character varying, 'payment_application'::character varying, 'sales_order'::character varying, 'order_invoiced'::character varying])::text[]))),
    CONSTRAINT customer_statement_items_side_chk CHECK ((((charge > (0)::numeric) AND (credit = (0)::numeric)) OR ((credit > (0)::numeric) AND (charge = (0)::numeric))))
);


--
-- Name: customer_statements; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.customer_statements (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    statement_no character varying(64) NOT NULL,
    customer_id uuid NOT NULL,
    currency character varying(3) NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL,
    opening_balance numeric(14,2) NOT NULL,
    charged_total numeric(14,2) NOT NULL,
    credited_total numeric(14,2) NOT NULL,
    closing_balance numeric(14,2) NOT NULL,
    status character varying(20) DEFAULT 'draft'::character varying NOT NULL,
    generated_at timestamp with time zone DEFAULT now() NOT NULL,
    generated_by character varying(200),
    sent_at timestamp with time zone,
    sent_by character varying(200),
    sent_via character varying(500),
    answered_at timestamp with time zone,
    answered_by character varying(200),
    answer text,
    evidence_attachment_id uuid,
    supersedes_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    includes_orders boolean DEFAULT false NOT NULL,
    CONSTRAINT customer_statements_answer_chk CHECK ((((answered_at IS NULL) AND (answered_by IS NULL) AND (answer IS NULL)) OR ((answered_at IS NOT NULL) AND (length(TRIM(BOTH FROM answered_by)) > 0) AND (sent_at IS NOT NULL)))),
    CONSTRAINT customer_statements_balance_chk CHECK ((closing_balance = ((opening_balance + charged_total) - credited_total))),
    CONSTRAINT customer_statements_period_chk CHECK ((period_end >= period_start)),
    CONSTRAINT customer_statements_sent_chk CHECK ((((sent_at IS NULL) AND (sent_by IS NULL) AND (sent_via IS NULL)) OR ((sent_at IS NOT NULL) AND (length(TRIM(BOTH FROM sent_via)) > 0)))),
    CONSTRAINT customer_statements_status_chk CHECK (((status)::text = ANY ((ARRAY['confirmed'::character varying, 'disputed'::character varying, 'draft'::character varying, 'sent'::character varying, 'superseded'::character varying])::text[]))),
    CONSTRAINT customer_statements_totals_chk CHECK (((charged_total >= (0)::numeric) AND (credited_total >= (0)::numeric)))
);


--
-- Name: customers; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.customers (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    customer_code text,
    name text NOT NULL,
    tax_id text,
    contact text,
    email text,
    phone text,
    address text,
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    customer_kind text,
    customer_type text,
    geo_id uuid,
    territory_id uuid,
    owner_employee_id uuid,
    payment_terms character varying(500),
    CONSTRAINT customers_kind_ck CHECK (((customer_kind IS NULL) OR (customer_kind = ANY (ARRAY['person'::text, 'company'::text])))),
    CONSTRAINT customers_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'archived'::text])))
);


--
-- Name: device_authorizations; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.device_authorizations (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    device_code_hash text NOT NULL,
    user_code text NOT NULL,
    client_name text,
    status text DEFAULT 'pending'::text NOT NULL,
    tenant_id uuid,
    user_id uuid,
    api_key_id uuid,
    api_key_plaintext text,
    expires_at timestamp with time zone NOT NULL,
    approved_at timestamp with time zone,
    consumed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    refresh_token_plaintext character varying(200),
    oauth_resource character varying(500),
    CONSTRAINT device_authorizations_status_chk CHECK ((status = ANY (ARRAY['pending'::text, 'approved'::text, 'denied'::text, 'consumed'::text])))
);


--
-- Name: document_parties; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.document_parties (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    entity_type character varying(30) NOT NULL,
    entity_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    party_role character varying(50) NOT NULL,
    contact_id uuid,
    terms_jsonb jsonb,
    remarks text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT document_parties_entity_type_ck CHECK (((entity_type)::text = ANY ((ARRAY['opportunity'::character varying, 'contract'::character varying, 'project'::character varying])::text[]))),
    CONSTRAINT document_parties_not_contracting_ck CHECK (((party_role)::text <> 'contracting'::text))
);


--
-- Name: employee_leaves; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.employee_leaves (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    leave_type text NOT NULL,
    from_date date NOT NULL,
    thru_date date NOT NULL,
    duration_days numeric(6,2) NOT NULL,
    reason text,
    status text DEFAULT 'draft'::text NOT NULL,
    submitted_at timestamp with time zone,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by text,
    delete_reason text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone,
    CONSTRAINT employee_leaves_duration_ck CHECK ((duration_days > (0)::numeric)),
    CONSTRAINT employee_leaves_period_ck CHECK ((thru_date >= from_date))
);


--
-- Name: employees; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.employees (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    employee_code text,
    name text NOT NULL,
    email text,
    timezone text,
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    hire_date date,
    cost_center_id uuid,
    CONSTRAINT employees_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'inactive'::text])))
);


--
-- Name: enterprise_pilot_applications; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.enterprise_pilot_applications (
    id uuid NOT NULL,
    company_name character varying(200) NOT NULL,
    email character varying(320) NOT NULL,
    email_domain character varying(255) NOT NULL,
    company_size character varying(20) NOT NULL,
    agents_jsonb jsonb DEFAULT '[]'::jsonb NOT NULL,
    other_agents character varying(500),
    agent_management character varying(30) NOT NULL,
    weekly_active_agent_users integer,
    workflows_jsonb jsonb DEFAULT '[]'::jsonb NOT NULL,
    other_workflow character varying(500),
    agent_write_readiness character varying(50) NOT NULL,
    executive_sponsor_role character varying(200),
    pilot_timing character varying(30) NOT NULL,
    notes character varying(2000),
    privacy_policy_version character varying(20) NOT NULL,
    privacy_accepted_at timestamp with time zone NOT NULL,
    acknowledgement_sent_at timestamp with time zone,
    status character varying(20) DEFAULT 'submitted'::character varying NOT NULL,
    reviewed_at timestamp with time zone,
    reviewed_by uuid,
    review_note character varying(1000),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT enterprise_pilot_applications_status_chk CHECK (((status)::text = ANY ((ARRAY['submitted'::character varying, 'contacted'::character varying, 'accepted'::character varying, 'rejected'::character varying])::text[]))),
    CONSTRAINT enterprise_pilot_applications_weekly_users_chk CHECK (((weekly_active_agent_users IS NULL) OR ((weekly_active_agent_users >= 0) AND (weekly_active_agent_users <= 1000000))))
);


--
-- Name: event_participants; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.event_participants (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    event_id uuid NOT NULL,
    employee_id uuid,
    contact_id uuid,
    response character varying(50),
    remarks text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT event_participants_one_person_check CHECK (((employee_id IS NOT NULL) <> (contact_id IS NOT NULL)))
);


--
-- Name: events; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.events (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    event_no character varying(64) NOT NULL,
    subject character varying(200) NOT NULL,
    event_type character varying(50),
    employee_id uuid NOT NULL,
    customer_id uuid,
    lead_id uuid,
    opportunity_id uuid,
    starts_at timestamp with time zone NOT NULL,
    ends_at timestamp with time zone,
    location character varying(300),
    status character varying(50) DEFAULT 'planned'::character varying NOT NULL,
    description text,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: exchange_rates; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.exchange_rates (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    from_currency character varying(3) NOT NULL,
    to_currency character varying(3) NOT NULL,
    rate numeric(18,8) NOT NULL,
    rate_date date NOT NULL,
    rate_type character varying(50) NOT NULL,
    source character varying(200) NOT NULL,
    created_by character varying(200),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT exchange_rates_pair_chk CHECK (((from_currency)::text <> (to_currency)::text)),
    CONSTRAINT exchange_rates_rate_chk CHECK ((rate > (0)::numeric)),
    CONSTRAINT exchange_rates_source_chk CHECK ((length(TRIM(BOTH FROM source)) > 0))
);


--
-- Name: expense_claims; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.expense_claims (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    title text NOT NULL,
    claim_date date,
    currency text DEFAULT 'CNY'::text NOT NULL,
    status text DEFAULT 'draft'::text NOT NULL,
    submitted_at timestamp with time zone,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by text,
    delete_reason text,
    applied_amount numeric(12,2) DEFAULT 0 NOT NULL,
    cost_center_id uuid
);


--
-- Name: expense_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.expense_items (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    claim_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    expense_date date NOT NULL,
    category text DEFAULT 'other'::text NOT NULL,
    amount numeric(12,2) NOT NULL,
    tax_amount numeric(12,2),
    vendor_id uuid,
    merchant text,
    invoice_number text,
    invoice_type text,
    project_id uuid,
    project_name_snapshot text,
    client text,
    attachment_id uuid,
    extracted_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    budget_line_id uuid,
    CONSTRAINT expense_items_amount_chk CHECK ((amount > (0)::numeric)),
    CONSTRAINT expense_items_tax_amount_chk CHECK (((tax_amount IS NULL) OR (tax_amount >= (0)::numeric)))
);


--
-- Name: external_document_links; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.external_document_links (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    source character varying(50) NOT NULL,
    external_kind character varying(50) NOT NULL,
    external_no character varying(128) NOT NULL,
    entity_type character varying(100) NOT NULL,
    entity_id uuid NOT NULL,
    created_by character varying(100),
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: external_product_maps; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.external_product_maps (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    source character varying(50) NOT NULL,
    external_product_id character varying(128) NOT NULL,
    external_sku_id character varying(128) DEFAULT ''::character varying NOT NULL,
    external_name character varying(200),
    product_id uuid NOT NULL,
    sku_id uuid,
    quantity numeric(14,4) DEFAULT 1 NOT NULL,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    effective_from date,
    effective_to date,
    external_name_norm character varying(200),
    CONSTRAINT external_product_maps_names_the_listing_check CHECK ((((external_product_id)::text <> ''::text) OR (external_name IS NOT NULL)))
);


--
-- Name: facilities; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.facilities (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    facility_code character varying(64),
    name character varying(100) NOT NULL,
    facility_type character varying(50) NOT NULL,
    address character varying(500),
    remarks text,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT facilities_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: fin_account_transactions; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.fin_account_transactions (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    fin_account_id uuid NOT NULL,
    trans_type character varying(20) NOT NULL,
    amount numeric(14,2) NOT NULL,
    gross_amount numeric(14,2),
    fee_amount numeric(14,2),
    trans_date date,
    counterparty character varying(200),
    description text,
    reference_no character varying(128),
    payment_id uuid,
    entity_type character varying(50),
    entity_id uuid,
    created_by character varying(100),
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    payment_reference_no character varying(100),
    CONSTRAINT fin_account_trans_amount_nonzero_ck CHECK ((amount <> (0)::numeric)),
    CONSTRAINT fin_account_trans_net_ck CHECK (((gross_amount IS NULL) OR (fee_amount IS NULL) OR (amount = (gross_amount - fee_amount)))),
    CONSTRAINT fin_account_trans_sign_ck CHECK (((((trans_type)::text <> ALL ((ARRAY['deposit'::character varying, 'interest'::character varying, 'transfer_in'::character varying])::text[])) OR (amount > (0)::numeric)) AND (((trans_type)::text <> ALL ((ARRAY['withdrawal'::character varying, 'fee'::character varying, 'transfer_out'::character varying])::text[])) OR (amount < (0)::numeric)))),
    CONSTRAINT fin_account_transactions_trans_type_chk CHECK (((trans_type)::text = ANY ((ARRAY['adjustment'::character varying, 'deposit'::character varying, 'fee'::character varying, 'interest'::character varying, 'opening'::character varying, 'refund'::character varying, 'transfer_in'::character varying, 'transfer_out'::character varying, 'withdrawal'::character varying])::text[])))
);


--
-- Name: fin_accounts; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.fin_accounts (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    name character varying(200) NOT NULL,
    institution character varying(200),
    account_number character varying(64),
    account_type character varying(50) DEFAULT 'bank'::character varying NOT NULL,
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    current_balance numeric(14,2) DEFAULT 0 NOT NULL,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT fin_accounts_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: flow_runs; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.flow_runs (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    subscription_id uuid,
    entity_type character varying(100) NOT NULL,
    trigger character varying(20) DEFAULT 'cadence'::character varying NOT NULL,
    status character varying(20) DEFAULT 'running'::character varying NOT NULL,
    started_at timestamp with time zone NOT NULL,
    finished_at timestamp with time zone,
    queue_size integer,
    items_advanced integer,
    error text,
    detail_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    recorded_by character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone
);


--
-- Name: flow_subscriptions; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.flow_subscriptions (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    entity_type character varying(100) NOT NULL,
    driver_skill character varying(150) NOT NULL,
    queue_filter_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    cadence_seconds integer DEFAULT 300 NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    api_key_id uuid,
    created_by character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone,
    unmoved_runs integer DEFAULT 0 NOT NULL,
    parked_at timestamp with time zone,
    parked_reason text
);


--
-- Name: geos; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.geos (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    geo_code character varying(64) NOT NULL,
    name character varying(200) NOT NULL,
    geo_type character varying(50) NOT NULL,
    parent_geo_id uuid,
    abbreviation character varying(50),
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: idempotency_records; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.idempotency_records (
    id uuid NOT NULL,
    scope_hash character varying(64) NOT NULL,
    key character varying(200) NOT NULL,
    fingerprint character varying(64) NOT NULL,
    method character varying(8) NOT NULL,
    path character varying(500) NOT NULL,
    status_code integer,
    response_headers text,
    response_body text,
    completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: inventory_item_details; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.inventory_item_details (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    inventory_item_id uuid NOT NULL,
    quantity_on_hand_diff numeric(14,4) NOT NULL,
    available_to_promise_diff numeric(14,4) NOT NULL,
    reason character varying(30) NOT NULL,
    description character varying(500),
    entity_type character varying(50),
    entity_id uuid,
    unit_cost numeric(12,2),
    effective_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    sales_order_id uuid,
    purchase_order_id uuid,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL
);


--
-- Name: inventory_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.inventory_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    product_id uuid NOT NULL,
    sku_id uuid,
    facility character varying(100) DEFAULT ''::character varying NOT NULL,
    lot_id character varying(64) DEFAULT ''::character varying NOT NULL,
    bin_number character varying(64),
    expire_date date,
    received_at timestamp with time zone,
    quantity_on_hand numeric(14,4) DEFAULT 0 NOT NULL,
    available_to_promise numeric(14,4) DEFAULT 0 NOT NULL,
    unit_cost numeric(12,2),
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    facility_id uuid
);


--
-- Name: invoice_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.invoice_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    invoice_id uuid NOT NULL,
    line_no integer,
    invoice_item_type character varying(30) DEFAULT 'goods'::character varying NOT NULL,
    product_id uuid,
    sku_id uuid,
    product_name_snapshot character varying(200),
    spec character varying(200),
    quantity numeric(12,2),
    unit character varying(50),
    unit_price numeric(12,2),
    amount numeric(12,2),
    tax_rate numeric(5,2),
    tax_amount numeric(12,2),
    sales_order_item_id uuid,
    purchase_order_item_id uuid,
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    pay_history_id uuid,
    expense_item_id uuid,
    budget_line_id uuid,
    billing_account_entry_id uuid,
    original_invoice_item_id uuid
);


--
-- Name: invoice_offsets; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.invoice_offsets (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    credit_note_id uuid NOT NULL,
    invoice_id uuid NOT NULL,
    amount numeric(14,2) NOT NULL,
    note text,
    created_by character varying(200),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT invoice_offsets_amount_chk CHECK ((amount <> (0)::numeric)),
    CONSTRAINT invoice_offsets_distinct_chk CHECK ((credit_note_id <> invoice_id))
);


--
-- Name: invoices; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.invoices (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    invoice_no character varying(64) NOT NULL,
    direction character varying(20) NOT NULL,
    invoice_type character varying(30),
    employee_id uuid NOT NULL,
    customer_id uuid,
    vendor_id uuid,
    counterparty_name_snapshot character varying(200),
    title character varying(200) NOT NULL,
    invoice_date date,
    due_date date,
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    total_amount numeric(12,2),
    tax_amount numeric(12,2),
    applied_amount numeric(12,2) DEFAULT 0 NOT NULL,
    tax_invoice_code character varying(32),
    tax_invoice_number character varying(64),
    extracted_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    attachment_id uuid,
    sales_order_id uuid,
    purchase_order_id uuid,
    project_id uuid,
    status text DEFAULT 'draft'::text NOT NULL,
    submitted_at timestamp with time zone,
    issued_at timestamp with time zone,
    remarks text,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by character varying(100),
    delete_reason text,
    billing_account_id uuid,
    payee_employee_id uuid,
    period_start date,
    period_end date,
    expense_claim_id uuid,
    contract_id uuid,
    cost_center_id uuid,
    invoice_kind character varying(20) DEFAULT 'invoice'::character varying NOT NULL,
    original_invoice_id uuid,
    CONSTRAINT invoices_direction_counterparty_ck CHECK (((((direction)::text = 'sales'::text) AND (customer_id IS NOT NULL) AND (vendor_id IS NULL) AND (payee_employee_id IS NULL)) OR (((direction)::text = 'purchase'::text) AND (vendor_id IS NOT NULL) AND (customer_id IS NULL) AND (payee_employee_id IS NULL)) OR (((direction)::text = 'payroll'::text) AND (payee_employee_id IS NOT NULL) AND (customer_id IS NULL) AND (vendor_id IS NULL)) OR (((direction)::text = 'reimbursement'::text) AND (payee_employee_id IS NOT NULL) AND (customer_id IS NULL) AND (vendor_id IS NULL)))),
    CONSTRAINT invoices_invoice_kind_chk CHECK (((invoice_kind)::text = ANY ((ARRAY['credit_note'::character varying, 'debit_note'::character varying, 'invoice'::character varying])::text[]))),
    CONSTRAINT invoices_note_original_chk CHECK (((((invoice_kind)::text = 'invoice'::text) AND (original_invoice_id IS NULL)) OR (((invoice_kind)::text <> 'invoice'::text) AND (original_invoice_id IS NOT NULL))))
);


--
-- Name: journal_entries; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.journal_entries (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    entry_no character varying(64) NOT NULL,
    posting_date date NOT NULL,
    status character varying(20) DEFAULT 'draft'::character varying NOT NULL,
    description text NOT NULL,
    source_type character varying(40),
    source_id uuid,
    source_event character varying(60),
    reverses_entry_id uuid,
    reversed_at timestamp with time zone,
    posted_at timestamp with time zone,
    posted_by character varying(200),
    created_by character varying(200),
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT journal_entries_posted_stamp_chk CHECK ((((status)::text = 'draft'::text) OR (posted_at IS NOT NULL))),
    CONSTRAINT journal_entries_source_pair_chk CHECK ((((source_type IS NULL) AND (source_id IS NULL) AND (source_event IS NULL)) OR ((source_type IS NOT NULL) AND (source_id IS NOT NULL)))),
    CONSTRAINT journal_entries_status_chk CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'posted'::character varying])::text[])))
);


--
-- Name: journal_lines; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.journal_lines (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    entry_id uuid NOT NULL,
    line_no integer NOT NULL,
    ledger_account_id uuid NOT NULL,
    debit numeric(14,2) DEFAULT 0 NOT NULL,
    credit numeric(14,2) DEFAULT 0 NOT NULL,
    currency character varying(3),
    foreign_amount numeric(14,2),
    exchange_rate numeric(18,8),
    customer_id uuid,
    vendor_id uuid,
    employee_id uuid,
    cost_center_id uuid,
    project_id uuid,
    description text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    exchange_rate_id uuid,
    CONSTRAINT journal_lines_foreign_chk CHECK ((((currency IS NULL) AND (foreign_amount IS NULL) AND (exchange_rate IS NULL)) OR ((currency IS NOT NULL) AND (foreign_amount IS NOT NULL) AND (exchange_rate > (0)::numeric)))),
    CONSTRAINT journal_lines_side_chk CHECK ((((debit > (0)::numeric) AND (credit = (0)::numeric)) OR ((credit > (0)::numeric) AND (debit = (0)::numeric))))
);


--
-- Name: leads; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.leads (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    lead_no character varying(64) NOT NULL,
    company_name character varying(200),
    contact_name character varying(100),
    phone character varying(50),
    wechat character varying(100),
    email character varying(320),
    source character varying(100),
    employee_id uuid NOT NULL,
    status character varying(50) DEFAULT 'new'::character varying NOT NULL,
    converted_customer_id uuid,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    campaign_id uuid,
    geo_id uuid,
    referrer_customer_id uuid,
    referrer_contact_id uuid,
    CONSTRAINT leads_names_somebody_check CHECK (((company_name IS NOT NULL) OR (contact_name IS NOT NULL)))
);


--
-- Name: ledger_accounts; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.ledger_accounts (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    account_code character varying(32) NOT NULL,
    name character varying(200) NOT NULL,
    account_type character varying(20) NOT NULL,
    parent_id uuid,
    subledger character varying(20),
    currency character varying(3),
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    description text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_cash boolean DEFAULT false NOT NULL,
    CONSTRAINT ledger_accounts_account_type_chk CHECK (((account_type)::text = ANY ((ARRAY['asset'::character varying, 'equity'::character varying, 'expense'::character varying, 'income'::character varying, 'liability'::character varying])::text[]))),
    CONSTRAINT ledger_accounts_cash_asset_chk CHECK (((is_cash = false) OR ((account_type)::text = 'asset'::text))),
    CONSTRAINT ledger_accounts_not_own_parent_chk CHECK (((parent_id IS NULL) OR (parent_id <> id))),
    CONSTRAINT ledger_accounts_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[]))),
    CONSTRAINT ledger_accounts_subledger_chk CHECK ((((subledger)::text = ANY ((ARRAY['customer'::character varying, 'employee'::character varying, 'vendor'::character varying])::text[])) OR (subledger IS NULL)))
);


--
-- Name: ledger_waivers; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.ledger_waivers (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    source_type character varying(40) NOT NULL,
    source_id uuid NOT NULL,
    source_event character varying(60),
    reason text NOT NULL,
    decided_by character varying(200) NOT NULL,
    waived_by character varying(200) NOT NULL,
    revoked_at timestamp with time zone,
    revoked_by character varying(200),
    revoke_reason text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ledger_waivers_reason_chk CHECK ((length(TRIM(BOTH FROM reason)) > 0)),
    CONSTRAINT ledger_waivers_revoked_chk CHECK ((((revoked_at IS NULL) AND (revoked_by IS NULL)) OR ((revoked_at IS NOT NULL) AND (revoked_by IS NOT NULL))))
);


--
-- Name: oauth_authorization_codes; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.oauth_authorization_codes (
    id uuid NOT NULL,
    code_hash character varying(64) NOT NULL,
    client_id character varying(500) NOT NULL,
    redirect_uri character varying(1000) NOT NULL,
    code_challenge text NOT NULL,
    resource character varying(500),
    scope character varying(500),
    tenant_id uuid NOT NULL,
    user_id uuid NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    stage character varying(10) DEFAULT 'code'::character varying NOT NULL,
    session_id uuid
);


--
-- Name: oauth_public_clients; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.oauth_public_clients (
    id uuid NOT NULL,
    redirect_uris jsonb NOT NULL,
    client_name character varying(200) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: object_type_definitions; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.object_type_definitions (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    object_type text NOT NULL,
    title text,
    description text,
    json_schema jsonb DEFAULT '{}'::jsonb NOT NULL,
    version integer DEFAULT 1 NOT NULL,
    status text DEFAULT 'active'::text NOT NULL,
    created_by text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    entity_kind text DEFAULT 'business_object'::text NOT NULL,
    state_machine jsonb,
    CONSTRAINT object_type_definitions_entity_kind_chk CHECK ((entity_kind = ANY (ARRAY['business_object'::text, 'builtin'::text]))),
    CONSTRAINT object_type_definitions_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'archived'::text]))),
    CONSTRAINT object_type_definitions_version_chk CHECK ((version >= 1))
);


--
-- Name: opportunities; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.opportunities (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    opportunity_no character varying(64) NOT NULL,
    title character varying(200) NOT NULL,
    customer_id uuid,
    customer_name_snapshot character varying(200),
    lead_id uuid,
    employee_id uuid NOT NULL,
    expected_amount numeric(14,2),
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    expected_close_date date,
    status character varying(50) DEFAULT 'open'::character varying NOT NULL,
    closed_at timestamp with time zone,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    campaign_id uuid,
    probability integer,
    lost_reason character varying(50),
    competitor character varying(200),
    source character varying(100)
);


--
-- Name: opportunity_contacts; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.opportunity_contacts (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    opportunity_id uuid NOT NULL,
    contact_id uuid NOT NULL,
    role character varying(50),
    is_primary boolean DEFAULT false NOT NULL,
    remarks text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: opportunity_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.opportunity_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    opportunity_id uuid NOT NULL,
    line_no integer,
    product_id uuid,
    sku_id uuid,
    product_name_snapshot character varying(200),
    spec character varying(200),
    quantity numeric(12,2) NOT NULL,
    unit character varying(50),
    unit_price numeric(12,2),
    amount numeric(12,2),
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT opportunity_items_names_a_product_check CHECK (((product_id IS NOT NULL) OR (product_name_snapshot IS NOT NULL)))
);


--
-- Name: pay_histories; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.pay_histories (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    effective_from date NOT NULL,
    effective_thru date,
    amount numeric(14,2),
    period_type character varying(20) DEFAULT 'month'::character varying NOT NULL,
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    notes text,
    created_by character varying(100),
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    component character varying(30) DEFAULT 'base_salary'::character varying NOT NULL,
    rate numeric(9,6),
    basis character varying(200),
    formula text,
    CONSTRAINT pay_histories_amount_ck CHECK (((amount IS NULL) OR (amount >= (0)::numeric))),
    CONSTRAINT pay_histories_period_ck CHECK (((effective_thru IS NULL) OR (effective_thru >= effective_from))),
    CONSTRAINT pay_histories_rate_basis_ck CHECK (((rate IS NULL) OR (basis IS NOT NULL))),
    CONSTRAINT pay_histories_rate_ck CHECK (((rate IS NULL) OR (rate >= (0)::numeric))),
    CONSTRAINT pay_histories_states_something_ck CHECK (((amount IS NOT NULL) OR (rate IS NOT NULL) OR (formula IS NOT NULL)))
);


--
-- Name: payment_applications; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.payment_applications (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    payment_id uuid NOT NULL,
    invoice_id uuid,
    invoice_item_id uuid,
    expense_claim_id uuid,
    to_payment_id uuid,
    amount_applied numeric(12,2) NOT NULL,
    note character varying(500),
    idempotency_key character varying(64),
    applied_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    billing_account_id uuid,
    idempotency_seq integer,
    target_amount numeric(12,2),
    exchange_rate numeric(18,8),
    exchange_rate_id uuid,
    sales_order_id uuid,
    CONSTRAINT payment_applications_conversion_chk CHECK ((((target_amount IS NULL) AND (exchange_rate IS NULL) AND (exchange_rate_id IS NULL)) OR ((target_amount IS NOT NULL) AND (exchange_rate > (0)::numeric) AND (((target_amount > (0)::numeric) AND (amount_applied > (0)::numeric)) OR ((target_amount < (0)::numeric) AND (amount_applied < (0)::numeric)))))),
    CONSTRAINT payment_applications_item_needs_invoice_ck CHECK (((invoice_item_id IS NULL) OR (invoice_id IS NOT NULL))),
    CONSTRAINT payment_applications_single_target_ck CHECK ((((((
CASE
    WHEN (invoice_id IS NULL) THEN 0
    ELSE 1
END +
CASE
    WHEN (expense_claim_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (billing_account_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (to_payment_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (sales_order_id IS NULL) THEN 0
    ELSE 1
END) = 1))
);


--
-- Name: payments; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.payments (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    payment_no character varying(64) NOT NULL,
    direction character varying(10) NOT NULL,
    payment_method character varying(30),
    employee_id uuid,
    customer_id uuid,
    vendor_id uuid,
    payee_employee_id uuid,
    counterparty_name_snapshot character varying(200),
    payment_date date,
    amount numeric(12,2) NOT NULL,
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    applied_amount numeric(12,2) DEFAULT 0 NOT NULL,
    bank_account character varying(200),
    counterparty_account character varying(200),
    reference_no character varying(100),
    attachment_id uuid,
    status text DEFAULT 'draft'::text NOT NULL,
    submitted_at timestamp with time zone,
    paid_at timestamp with time zone,
    remarks text,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    contract_id uuid,
    CONSTRAINT payments_amount_positive_ck CHECK ((amount > (0)::numeric)),
    CONSTRAINT payments_single_counterparty_ck CHECK ((((
CASE
    WHEN (customer_id IS NULL) THEN 0
    ELSE 1
END +
CASE
    WHEN (vendor_id IS NULL) THEN 0
    ELSE 1
END) +
CASE
    WHEN (payee_employee_id IS NULL) THEN 0
    ELSE 1
END) <= 1))
);


--
-- Name: pending_registrations; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.pending_registrations (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    company_name text NOT NULL,
    email text NOT NULL,
    email_domain text,
    password_hash text,
    token_hash text,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    status character varying(20) DEFAULT 'pending_email'::character varying NOT NULL,
    verification_sent_at timestamp with time zone DEFAULT now() NOT NULL,
    verified_at timestamp with time zone,
    reviewed_at timestamp with time zone,
    reviewed_by uuid,
    rejection_reason character varying(500),
    tenant_id uuid,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT pending_registrations_status_chk CHECK (((status)::text = ANY ((ARRAY['pending_email'::character varying, 'pending_review'::character varying, 'approved'::character varying, 'rejected'::character varying])::text[])))
);


--
-- Name: picklist_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.picklist_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    picklist_id uuid NOT NULL,
    line_no integer,
    product_id uuid NOT NULL,
    sku_id uuid,
    inventory_item_id uuid NOT NULL,
    quantity numeric(12,2) NOT NULL,
    picked_quantity numeric(12,2),
    description character varying(500),
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: picklists; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.picklists (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    picklist_no character varying(64) NOT NULL,
    sales_order_id uuid,
    facility_id uuid,
    status character varying(50) DEFAULT 'draft'::character varying NOT NULL,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: platform_admins; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.platform_admins (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    email text NOT NULL,
    name text,
    password_hash text NOT NULL,
    status text DEFAULT 'active'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT platform_admins_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'disabled'::text])))
);


--
-- Name: platform_sessions; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.platform_sessions (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    platform_admin_id uuid NOT NULL,
    token_hash text NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: platform_settings; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.platform_settings (
    key text NOT NULL,
    value_jsonb jsonb NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_by uuid
);


--
-- Name: price_rules; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.price_rules (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    name character varying(200) NOT NULL,
    rule_type character varying(20) NOT NULL,
    value numeric(12,2) NOT NULL,
    currency character varying(3),
    base_price_type character varying(50),
    product_id uuid,
    sku_id uuid,
    product_category_id uuid,
    customer_id uuid,
    customer_type character varying(50),
    sales_channel_id uuid,
    store_id uuid,
    min_quantity numeric(14,4),
    effective_from date,
    effective_to date,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    note text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT price_rules_base_chk CHECK (((((rule_type)::text = 'fixed_price'::text) AND (base_price_type IS NULL)) OR (((rule_type)::text <> 'fixed_price'::text) AND (base_price_type IS NOT NULL)))),
    CONSTRAINT price_rules_currency_chk CHECK ((((rule_type)::text = 'percent_off'::text) OR (currency IS NOT NULL))),
    CONSTRAINT price_rules_goods_chk CHECK (((product_id IS NOT NULL) OR (sku_id IS NOT NULL) OR (product_category_id IS NOT NULL))),
    CONSTRAINT price_rules_quantity_chk CHECK (((min_quantity IS NULL) OR (min_quantity > (0)::numeric))),
    CONSTRAINT price_rules_rule_type_chk CHECK (((rule_type)::text = ANY ((ARRAY['amount_off'::character varying, 'fixed_price'::character varying, 'percent_off'::character varying])::text[]))),
    CONSTRAINT price_rules_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[]))),
    CONSTRAINT price_rules_value_chk CHECK (((((rule_type)::text = 'fixed_price'::text) AND (value >= (0)::numeric)) OR (((rule_type)::text = 'percent_off'::text) AND (value > (0)::numeric) AND (value <= (100)::numeric)) OR (((rule_type)::text = 'amount_off'::text) AND (value > (0)::numeric)))),
    CONSTRAINT price_rules_window_chk CHECK (((effective_from IS NULL) OR (effective_to IS NULL) OR (effective_to > effective_from)))
);


--
-- Name: product_categories; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.product_categories (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    category_code character varying(64),
    name character varying(100) NOT NULL,
    parent_id uuid,
    description character varying(500),
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT product_categories_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: product_classifications; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.product_classifications (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    product_id uuid NOT NULL,
    axis character varying(50) NOT NULL,
    value character varying(100) NOT NULL,
    category_id uuid,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: product_images; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.product_images (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    product_id uuid NOT NULL,
    attachment_id uuid NOT NULL,
    is_primary boolean DEFAULT false NOT NULL,
    sort_order integer,
    caption character varying(200),
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    image_type character varying(50) DEFAULT 'other'::character varying NOT NULL,
    sku_id uuid,
    color_code character varying(64)
);


--
-- Name: product_prices; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.product_prices (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    product_id uuid NOT NULL,
    sku_id uuid,
    price_type text NOT NULL,
    price numeric(12,2) NOT NULL,
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    tax_in_price boolean DEFAULT true NOT NULL,
    tax_percentage numeric(5,2),
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    effective_from date,
    effective_to date,
    CONSTRAINT product_prices_period_chk CHECK (((effective_to IS NULL) OR (effective_from IS NULL) OR (effective_to >= effective_from)))
);


--
-- Name: product_skus; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.product_skus (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    product_id uuid NOT NULL,
    sku_code text,
    variant_attrs jsonb DEFAULT '{}'::jsonb NOT NULL,
    list_price numeric(12,2),
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT product_skus_list_price_chk CHECK (((list_price IS NULL) OR (list_price >= (0)::numeric))),
    CONSTRAINT product_skus_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'archived'::text])))
);


--
-- Name: products; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.products (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    product_code text,
    name text NOT NULL,
    spec text,
    unit text,
    list_price numeric(12,2),
    currency text DEFAULT 'CNY'::text NOT NULL,
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    category_id uuid,
    product_type character varying(20) DEFAULT 'finished_good'::character varying NOT NULL,
    brand character varying(100),
    series character varying(100),
    season character varying(50),
    CONSTRAINT products_list_price_chk CHECK (((list_price IS NULL) OR (list_price >= (0)::numeric))),
    CONSTRAINT products_product_type_chk CHECK (((product_type)::text = ANY ((ARRAY['finished_good'::character varying, 'raw_material'::character varying, 'semi_finished'::character varying, 'service'::character varying])::text[]))),
    CONSTRAINT products_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'archived'::text])))
);


--
-- Name: project_baselines; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.project_baselines (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    baseline_no integer NOT NULL,
    name character varying(200) NOT NULL,
    note text,
    snapshot jsonb NOT NULL,
    captured_by character varying(200) NOT NULL,
    captured_at timestamp with time zone DEFAULT now() NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT project_baselines_no_chk CHECK ((baseline_no >= 1))
);


--
-- Name: project_issues; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.project_issues (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    task_id uuid,
    issue_no character varying(64) NOT NULL,
    issue_type character varying(30) DEFAULT 'issue'::character varying NOT NULL,
    title character varying(200) NOT NULL,
    description text,
    severity character varying(30),
    raised_by_employee_id uuid,
    owner_employee_id uuid,
    raised_at timestamp with time zone DEFAULT now() NOT NULL,
    resolved_at timestamp with time zone,
    resolution text,
    status character varying(30) DEFAULT 'open'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT project_issues_resolution_chk CHECK (((resolved_at IS NULL) OR (resolution IS NOT NULL)))
);


--
-- Name: project_milestones; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.project_milestones (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    name character varying(200) NOT NULL,
    due_date date NOT NULL,
    reached_on date,
    confirmed_by character varying(200),
    evidence_attachment_id uuid,
    contract_term_id uuid,
    invoice_id uuid,
    status character varying(20) DEFAULT 'open'::character varying NOT NULL,
    description text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT project_milestones_reached_chk CHECK (((((status)::text = 'reached'::text) AND (reached_on IS NOT NULL) AND (confirmed_by IS NOT NULL)) OR (((status)::text <> 'reached'::text) AND (reached_on IS NULL)))),
    CONSTRAINT project_milestones_status_chk CHECK (((status)::text = ANY ((ARRAY['cancelled'::character varying, 'open'::character varying, 'reached'::character varying])::text[])))
);


--
-- Name: project_reports; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.project_reports (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL,
    revision integer DEFAULT 1 NOT NULL,
    health character varying(10) NOT NULL,
    summary text NOT NULL,
    done text,
    next_steps text,
    blockers text,
    figures jsonb,
    status character varying(20) DEFAULT 'draft'::character varying NOT NULL,
    published_by character varying(200),
    published_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT project_reports_health_chk CHECK (((health)::text = ANY ((ARRAY['amber'::character varying, 'green'::character varying, 'red'::character varying])::text[]))),
    CONSTRAINT project_reports_period_order_chk CHECK ((period_end >= period_start)),
    CONSTRAINT project_reports_published_chk CHECK (((((status)::text = 'published'::text) AND (published_at IS NOT NULL) AND (figures IS NOT NULL)) OR (((status)::text = 'draft'::text) AND (published_at IS NULL)))),
    CONSTRAINT project_reports_revision_chk CHECK ((revision >= 1)),
    CONSTRAINT project_reports_status_chk CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'published'::character varying])::text[])))
);


--
-- Name: project_task_dependencies; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.project_task_dependencies (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    predecessor_task_id uuid NOT NULL,
    successor_task_id uuid NOT NULL,
    dependency_type character varying(10) DEFAULT 'FS'::character varying NOT NULL,
    lag_days integer DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT project_task_dependencies_dependency_type_chk CHECK (((dependency_type)::text = ANY ((ARRAY['FF'::character varying, 'FS'::character varying, 'SF'::character varying, 'SS'::character varying])::text[]))),
    CONSTRAINT project_task_dependencies_not_self_chk CHECK ((predecessor_task_id <> successor_task_id))
);


--
-- Name: project_tasks; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.project_tasks (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    parent_task_id uuid,
    task_code character varying(64),
    name character varying(200) NOT NULL,
    assignee_employee_id uuid,
    planned_start date,
    planned_end date,
    actual_start date,
    actual_end date,
    planned_hours numeric(8,2),
    status character varying(30) DEFAULT 'not_started'::character varying NOT NULL,
    sort_order integer,
    description text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT project_tasks_actual_order_chk CHECK (((actual_start IS NULL) OR (actual_end IS NULL) OR (actual_end >= actual_start))),
    CONSTRAINT project_tasks_not_own_parent_chk CHECK (((parent_task_id IS NULL) OR (parent_task_id <> id))),
    CONSTRAINT project_tasks_planned_hours_chk CHECK (((planned_hours IS NULL) OR (planned_hours >= (0)::numeric))),
    CONSTRAINT project_tasks_planned_order_chk CHECK (((planned_start IS NULL) OR (planned_end IS NULL) OR (planned_end >= planned_start)))
);


--
-- Name: projects; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.projects (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    project_code text,
    project_name text NOT NULL,
    client text,
    status text DEFAULT 'active'::text NOT NULL,
    start_date date,
    end_date date,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    customer_id uuid,
    opportunity_id uuid,
    contract_id uuid,
    owner_employee_id uuid,
    CONSTRAINT projects_date_chk CHECK (((end_date IS NULL) OR (start_date IS NULL) OR (end_date >= start_date)))
);


--
-- Name: purchase_order_adjustments; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.purchase_order_adjustments (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    po_id uuid NOT NULL,
    po_item_id uuid,
    adjustment_type text NOT NULL,
    description character varying(500),
    amount numeric(12,2) NOT NULL,
    source_percentage numeric(5,2),
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone
);


--
-- Name: purchase_order_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.purchase_order_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    po_id uuid NOT NULL,
    line_no integer,
    product_id uuid,
    sku_id uuid,
    product_name_snapshot character varying(200),
    spec character varying(200),
    quantity numeric(14,4) NOT NULL,
    unit character varying(50),
    unit_price numeric(12,2),
    amount numeric(12,2),
    tax_rate numeric(5,2),
    promised_date date,
    purchase_request_item_id uuid,
    received_quantity numeric(14,4) DEFAULT 0 NOT NULL,
    attachment_id uuid,
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    budget_line_id uuid,
    CONSTRAINT purchase_order_items_quantity_chk CHECK ((quantity <> (0)::numeric))
);


--
-- Name: purchase_orders; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.purchase_orders (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    po_number character varying(64) NOT NULL,
    vendor_id uuid NOT NULL,
    vendor_name_snapshot character varying(200),
    employee_id uuid,
    title character varying(200),
    contract_no character varying(64),
    order_date date,
    promised_date date,
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    payment_terms text,
    delivery_terms text,
    total_amount numeric(12,2),
    status text DEFAULT 'draft'::text NOT NULL,
    remarks text,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    billing_account_id uuid,
    order_kind character varying(20) DEFAULT 'order'::character varying NOT NULL,
    original_order_id uuid,
    contract_id uuid,
    cost_center_id uuid,
    project_id uuid,
    CONSTRAINT purchase_orders_order_kind_chk CHECK (((order_kind)::text = ANY ((ARRAY['order'::character varying, 'return'::character varying])::text[]))),
    CONSTRAINT purchase_orders_original_only_on_returns_check CHECK ((((order_kind)::text = 'return'::text) OR (original_order_id IS NULL))),
    CONSTRAINT purchase_orders_total_amount_chk CHECK ((((order_kind)::text <> 'return'::text) OR (total_amount IS NULL) OR (total_amount <= (0)::numeric)))
);


--
-- Name: purchase_request_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.purchase_request_items (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    request_id uuid NOT NULL,
    product_id uuid,
    sku_id uuid,
    product_name_snapshot text,
    spec text,
    quantity numeric(12,2) NOT NULL,
    unit text,
    unit_price numeric(12,2),
    amount numeric(12,2),
    attachment_id uuid,
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    sales_order_item_id uuid,
    budget_line_id uuid,
    CONSTRAINT purchase_request_items_amount_chk CHECK (((amount IS NULL) OR (amount >= (0)::numeric))),
    CONSTRAINT purchase_request_items_quantity_chk CHECK ((quantity > (0)::numeric)),
    CONSTRAINT purchase_request_items_unit_price_chk CHECK (((unit_price IS NULL) OR (unit_price >= (0)::numeric)))
);


--
-- Name: purchase_requests; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.purchase_requests (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    title text NOT NULL,
    request_date date,
    needed_by date,
    vendor_id uuid,
    vendor_name_snapshot text,
    currency text DEFAULT 'CNY'::text NOT NULL,
    status text DEFAULT 'draft'::text NOT NULL,
    submitted_at timestamp with time zone,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by text,
    delete_reason text,
    cost_center_id uuid,
    project_id uuid
);


--
-- Name: resource_bookings; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.resource_bookings (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    resource_id uuid NOT NULL,
    booked_by_employee_id uuid NOT NULL,
    booking_type text,
    title text NOT NULL,
    start_at timestamp with time zone NOT NULL,
    end_at timestamp with time zone NOT NULL,
    quantity integer DEFAULT 1 NOT NULL,
    status text DEFAULT 'confirmed'::text NOT NULL,
    source_text text,
    notes text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    cancelled_at timestamp with time zone,
    cancelled_by text,
    cancel_reason text,
    CONSTRAINT resource_bookings_period_chk CHECK ((end_at > start_at)),
    CONSTRAINT resource_bookings_quantity_chk CHECK ((quantity >= 1)),
    CONSTRAINT resource_bookings_status_chk CHECK ((status = ANY (ARRAY['confirmed'::text, 'cancelled'::text])))
);


--
-- Name: resources; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.resources (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    resource_type text NOT NULL,
    name text NOT NULL,
    code text,
    location text,
    capacity integer,
    booking_mode text DEFAULT 'exclusive'::text NOT NULL,
    max_quantity integer,
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT resources_booking_mode_chk CHECK ((booking_mode = ANY (ARRAY['exclusive'::text, 'shared'::text]))),
    CONSTRAINT resources_capacity_chk CHECK (((capacity IS NULL) OR (capacity >= 1))),
    CONSTRAINT resources_max_quantity_chk CHECK (((max_quantity IS NULL) OR (max_quantity >= 1))),
    CONSTRAINT resources_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'inactive'::text, 'archived'::text])))
);


--
-- Name: roles; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.roles (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    name text NOT NULL,
    title text,
    description text,
    permissions_jsonb jsonb DEFAULT '[]'::jsonb NOT NULL,
    is_system boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    catalog_permissions_jsonb jsonb
);


--
-- Name: sales_channels; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.sales_channels (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    channel_code character varying(50) NOT NULL,
    name character varying(100) NOT NULL,
    channel_kind character varying(50) NOT NULL,
    remarks text,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT sales_channels_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: sales_order_adjustments; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.sales_order_adjustments (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    order_id uuid NOT NULL,
    order_item_id uuid,
    adjustment_type text NOT NULL,
    description character varying(500),
    amount numeric(12,2) NOT NULL,
    source_percentage numeric(5,2),
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    billing_account_entry_id uuid
);


--
-- Name: sales_order_item_attributions; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.sales_order_item_attributions (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    order_item_id uuid NOT NULL,
    employee_id uuid,
    attribution_status character varying(20) DEFAULT 'attributed'::character varying NOT NULL,
    share_ratio numeric(7,6) NOT NULL,
    share_amount numeric(12,2),
    eligible_for_ranking boolean DEFAULT true NOT NULL,
    role character varying(50),
    notes text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT sales_order_item_attributions_attribution_status_chk CHECK (((attribution_status)::text = ANY ((ARRAY['attributed'::character varying, 'unattributed'::character varying])::text[]))),
    CONSTRAINT sales_order_item_attributions_ratio_chk CHECK (((share_ratio > (0)::numeric) AND (share_ratio <= (1)::numeric))),
    CONSTRAINT sales_order_item_attributions_status_employee_chk CHECK (((((attribution_status)::text = 'attributed'::text) AND (employee_id IS NOT NULL)) OR (((attribution_status)::text = 'unattributed'::text) AND (employee_id IS NULL))))
);


--
-- Name: sales_order_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.sales_order_items (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    order_id uuid NOT NULL,
    line_no integer,
    product_id uuid,
    sku_id uuid,
    product_name_snapshot text,
    spec text,
    quantity numeric(14,4) NOT NULL,
    unit text,
    list_price_snapshot numeric(12,2),
    unit_price numeric(12,2),
    amount numeric(12,2),
    tax_rate numeric(5,2),
    is_gift boolean DEFAULT false NOT NULL,
    promised_date date,
    attachment_id uuid,
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    original_order_item_id uuid,
    price_rule_id uuid,
    CONSTRAINT sales_order_items_list_price_chk CHECK (((list_price_snapshot IS NULL) OR (list_price_snapshot >= (0)::numeric))),
    CONSTRAINT sales_order_items_quantity_chk CHECK ((quantity <> (0)::numeric)),
    CONSTRAINT sales_order_items_tax_rate_chk CHECK (((tax_rate IS NULL) OR ((tax_rate >= (0)::numeric) AND (tax_rate <= (100)::numeric)))),
    CONSTRAINT sales_order_items_unit_price_chk CHECK (((unit_price IS NULL) OR (unit_price >= (0)::numeric)))
);


--
-- Name: sales_orders; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.sales_orders (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    order_no text NOT NULL,
    quotation_id uuid,
    source_quote_number text,
    employee_id uuid,
    customer_id uuid,
    customer_name_snapshot text,
    contact_name text,
    contact_phone text,
    ship_to_address text,
    title text NOT NULL,
    project_id uuid,
    contract_no text,
    order_date date,
    promised_date date,
    currency text DEFAULT 'CNY'::text NOT NULL,
    payment_terms text,
    delivery_terms text,
    total_amount numeric(12,2),
    status text DEFAULT 'draft'::text NOT NULL,
    submitted_at timestamp with time zone,
    shipped_at timestamp with time zone,
    signed_at timestamp with time zone,
    logistics_company text,
    logistics_tracking_no text,
    remarks text,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by text,
    delete_reason text,
    billing_account_id uuid,
    order_kind character varying(20) DEFAULT 'order'::character varying NOT NULL,
    original_order_id uuid,
    store_id uuid,
    contract_id uuid,
    supersedes_order_id uuid,
    opportunity_id uuid,
    applied_amount numeric(12,2) DEFAULT 0 NOT NULL,
    customer_identity_id uuid,
    CONSTRAINT sales_orders_order_kind_chk CHECK (((order_kind)::text = ANY ((ARRAY['order'::character varying, 'return'::character varying])::text[]))),
    CONSTRAINT sales_orders_original_only_on_returns_check CHECK ((((order_kind)::text = 'return'::text) OR (original_order_id IS NULL))),
    CONSTRAINT sales_orders_supersedes_only_on_orders_check CHECK ((((order_kind)::text = 'order'::text) OR (supersedes_order_id IS NULL))),
    CONSTRAINT sales_orders_total_amount_chk CHECK ((((order_kind)::text <> 'return'::text) OR (total_amount IS NULL) OR (total_amount <= (0)::numeric)))
);


--
-- Name: sales_quotation_adjustments; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.sales_quotation_adjustments (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    quotation_id uuid NOT NULL,
    quotation_item_id uuid,
    adjustment_type text NOT NULL,
    description character varying(500),
    amount numeric(12,2) NOT NULL,
    source_percentage numeric(5,2),
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone
);


--
-- Name: sales_quotation_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.sales_quotation_items (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    quotation_id uuid NOT NULL,
    line_no integer,
    product_id uuid,
    sku_id uuid,
    product_name_snapshot text,
    spec text,
    quantity numeric(12,2) NOT NULL,
    unit text,
    list_price_snapshot numeric(12,2),
    unit_price numeric(12,2),
    amount numeric(12,2),
    tax_rate numeric(5,2),
    is_gift boolean DEFAULT false NOT NULL,
    lead_time text,
    attachment_id uuid,
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    price_rule_id uuid,
    CONSTRAINT sales_quotation_items_amount_chk CHECK (((amount IS NULL) OR (amount >= (0)::numeric))),
    CONSTRAINT sales_quotation_items_list_price_chk CHECK (((list_price_snapshot IS NULL) OR (list_price_snapshot >= (0)::numeric))),
    CONSTRAINT sales_quotation_items_quantity_chk CHECK ((quantity > (0)::numeric)),
    CONSTRAINT sales_quotation_items_tax_rate_chk CHECK (((tax_rate IS NULL) OR ((tax_rate >= (0)::numeric) AND (tax_rate <= (100)::numeric)))),
    CONSTRAINT sales_quotation_items_unit_price_chk CHECK (((unit_price IS NULL) OR (unit_price >= (0)::numeric)))
);


--
-- Name: sales_quotations; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.sales_quotations (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    quote_number text NOT NULL,
    revision_no integer DEFAULT 1 NOT NULL,
    revision_of_id uuid,
    employee_id uuid NOT NULL,
    customer_id uuid,
    customer_name_snapshot text,
    contact_name text,
    contact_phone text,
    contact_email text,
    title text NOT NULL,
    project_id uuid,
    quote_date date,
    valid_until date,
    currency text DEFAULT 'CNY'::text NOT NULL,
    payment_terms text,
    delivery_terms text,
    total_amount numeric(12,2),
    status text DEFAULT 'draft'::text NOT NULL,
    submitted_at timestamp with time zone,
    sent_at timestamp with time zone,
    closed_at timestamp with time zone,
    outcome_note text,
    remarks text,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by text,
    delete_reason text,
    opportunity_id uuid,
    CONSTRAINT sales_quotations_revision_no_chk CHECK ((revision_no >= 1)),
    CONSTRAINT sales_quotations_total_amount_chk CHECK (((total_amount IS NULL) OR (total_amount >= (0)::numeric)))
);


--
-- Name: shipment_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.shipment_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    shipment_id uuid NOT NULL,
    line_no integer,
    product_id uuid NOT NULL,
    sku_id uuid,
    quantity numeric(14,4) NOT NULL,
    inventory_item_id uuid,
    description character varying(500),
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: shipments; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.shipments (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    shipment_no character varying(64) NOT NULL,
    direction character varying(20) NOT NULL,
    title character varying(200),
    sales_order_id uuid,
    purchase_order_id uuid,
    facility character varying(100),
    address character varying(500),
    carrier character varying(100),
    tracking_no character varying(100),
    expected_date date,
    status character varying(30) DEFAULT 'draft'::character varying NOT NULL,
    shipped_at timestamp with time zone,
    received_at timestamp with time zone,
    stock_posted_at timestamp with time zone,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    picklist_id uuid,
    CONSTRAINT shipments_direction_chk CHECK (((direction)::text = ANY ((ARRAY['inbound'::character varying, 'outbound'::character varying])::text[]))),
    CONSTRAINT shipments_one_order_side_check CHECK (((sales_order_id IS NULL) OR (purchase_order_id IS NULL)))
);


--
-- Name: statement_layout_rows; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.statement_layout_rows (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    layout_id uuid NOT NULL,
    row_no integer NOT NULL,
    code character varying(40) NOT NULL,
    label character varying(200) NOT NULL,
    kind character varying(20) NOT NULL,
    accounts jsonb,
    sign smallint DEFAULT 1 NOT NULL,
    formula jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT statement_layout_rows_kind_chk CHECK (((kind)::text = ANY ((ARRAY['accounts'::character varying, 'heading'::character varying, 'total'::character varying])::text[]))),
    CONSTRAINT statement_layout_rows_shape_chk CHECK (((((kind)::text = 'accounts'::text) AND (accounts IS NOT NULL) AND (formula IS NULL)) OR (((kind)::text = 'total'::text) AND (formula IS NOT NULL) AND (accounts IS NULL)) OR (((kind)::text = 'heading'::text) AND (accounts IS NULL) AND (formula IS NULL)))),
    CONSTRAINT statement_layout_rows_sign_chk CHECK (((sign = 1) OR (sign = '-1'::integer)))
);


--
-- Name: statement_layouts; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.statement_layouts (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    statement character varying(20) NOT NULL,
    name character varying(200) NOT NULL,
    is_default boolean DEFAULT false NOT NULL,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    confirmed_by character varying(200) NOT NULL,
    created_by character varying(200),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT statement_layouts_confirmed_chk CHECK ((length(TRIM(BOTH FROM confirmed_by)) > 0)),
    CONSTRAINT statement_layouts_default_active_chk CHECK (((is_default = false) OR ((status)::text = 'active'::text))),
    CONSTRAINT statement_layouts_statement_chk CHECK (((statement)::text = ANY ((ARRAY['balance_sheet'::character varying, 'cash_summary'::character varying, 'income_statement'::character varying])::text[]))),
    CONSTRAINT statement_layouts_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: stock_transfer_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.stock_transfer_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    transfer_id uuid NOT NULL,
    line_no integer,
    product_id uuid NOT NULL,
    sku_id uuid,
    lot_id character varying(64) DEFAULT ''::character varying NOT NULL,
    transfer_request_item_id uuid,
    quantity numeric(14,4) NOT NULL,
    received_quantity numeric(14,4),
    unit_cost numeric(12,2),
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT stock_transfer_items_quantity_chk CHECK ((quantity > (0)::numeric)),
    CONSTRAINT stock_transfer_items_received_qty_chk CHECK (((received_quantity IS NULL) OR (received_quantity >= (0)::numeric)))
);


--
-- Name: stock_transfers; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.stock_transfers (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    transfer_no character varying(64) NOT NULL,
    transfer_request_id uuid,
    from_facility character varying(100) NOT NULL,
    from_facility_id uuid,
    to_facility character varying(100) NOT NULL,
    to_facility_id uuid,
    employee_id uuid,
    title character varying(200),
    transfer_date date,
    shipped_at timestamp with time zone,
    received_at timestamp with time zone,
    carrier character varying(100),
    tracking_no character varying(100),
    status character varying(30) DEFAULT 'draft'::character varying NOT NULL,
    outbound_posted_at timestamp with time zone,
    inbound_posted_at timestamp with time zone,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    outbound_reversed_at timestamp with time zone,
    CONSTRAINT stock_transfers_distinct_facilities_chk CHECK (((from_facility)::text <> (to_facility)::text)),
    CONSTRAINT stock_transfers_reversal_chk CHECK (((outbound_reversed_at IS NULL) OR ((outbound_posted_at IS NOT NULL) AND (inbound_posted_at IS NULL))))
);


--
-- Name: store_daily_reports; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.store_daily_reports (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    store_id uuid NOT NULL,
    business_date date NOT NULL,
    collected_date date,
    collected_at timestamp with time zone,
    employee_id uuid,
    foot_traffic integer,
    entering_traffic integer,
    transaction_count integer,
    weather_condition character varying(50),
    temp_min_c numeric(5,2),
    temp_max_c numeric(5,2),
    weather_notes character varying(200),
    daily_target_amount numeric(14,2),
    monthly_target_amount numeric(14,2),
    mtd_target_amount numeric(14,2),
    reported_sales_amount numeric(14,2),
    reported_units_sold numeric(14,4),
    reported_return_amount numeric(14,2),
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    customer_profile_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    source character varying(50),
    remarks text,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    store_name_snapshot character varying(200),
    revision_no integer DEFAULT 1 NOT NULL,
    is_latest boolean DEFAULT true NOT NULL,
    source_ref character varying(200),
    CONSTRAINT store_daily_reports_daily_target_chk CHECK (((daily_target_amount IS NULL) OR (daily_target_amount >= (0)::numeric))),
    CONSTRAINT store_daily_reports_foot_traffic_chk CHECK (((foot_traffic IS NULL) OR (foot_traffic >= 0))),
    CONSTRAINT store_daily_reports_monthly_target_chk CHECK (((monthly_target_amount IS NULL) OR (monthly_target_amount >= (0)::numeric))),
    CONSTRAINT store_daily_reports_revision_no_chk CHECK ((revision_no >= 1)),
    CONSTRAINT store_daily_reports_temp_order_chk CHECK (((temp_max_c IS NULL) OR (temp_min_c IS NULL) OR (temp_max_c >= temp_min_c))),
    CONSTRAINT store_daily_reports_tx_count_chk CHECK (((transaction_count IS NULL) OR (transaction_count >= 0)))
);


--
-- Name: store_facilities; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.store_facilities (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    store_id uuid NOT NULL,
    facility_id uuid NOT NULL,
    priority integer,
    remarks character varying(500),
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT store_facilities_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: store_group_members; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.store_group_members (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    store_id uuid NOT NULL,
    group_axis character varying(50) DEFAULT 'channel_group'::character varying NOT NULL,
    group_name character varying(100) NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: stores; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.stores (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    store_code character varying(64),
    name character varying(100) NOT NULL,
    channel character varying(10) NOT NULL,
    address character varying(500),
    remarks text,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    sales_channel_id uuid,
    territory_id uuid,
    channel_group character varying(100),
    store_tier character varying(50),
    CONSTRAINT stores_channel_chk CHECK (((channel)::text = ANY ((ARRAY['offline'::character varying, 'online'::character varying])::text[]))),
    CONSTRAINT stores_status_chk CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'archived'::character varying])::text[])))
);


--
-- Name: supplier_products; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.supplier_products (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    product_id uuid NOT NULL,
    vendor_id uuid NOT NULL,
    supplier_product_code character varying(64),
    supplier_product_name character varying(200),
    last_price numeric(12,2),
    currency character varying(3) DEFAULT 'CNY'::character varying NOT NULL,
    lead_time_days integer,
    min_order_quantity numeric(12,2),
    order_increment numeric(12,2),
    preference integer,
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: tenant_skill_assignments; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.tenant_skill_assignments (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    skill_id uuid NOT NULL,
    subject_type character varying(20) NOT NULL,
    subject_id character varying(100) NOT NULL,
    created_by character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: tenant_skills; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.tenant_skills (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    name text NOT NULL,
    title text,
    description text,
    files_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    version integer DEFAULT 1 NOT NULL,
    status text DEFAULT 'active'::text NOT NULL,
    created_by text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    kind text DEFAULT 'custom'::text NOT NULL,
    required_capability text,
    catalog_required_capability text,
    distribution_mode character varying(20) DEFAULT 'capability'::character varying NOT NULL,
    calibration text,
    catalog_distribution_mode character varying(20),
    CONSTRAINT tenant_skills_kind_chk CHECK ((kind = ANY (ARRAY['product'::text, 'custom'::text]))),
    CONSTRAINT tenant_skills_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'archived'::text]))),
    CONSTRAINT tenant_skills_version_chk CHECK ((version >= 1))
);


--
-- Name: tenants; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.tenants (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name text NOT NULL,
    status text DEFAULT 'active'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    email_domain text,
    slug character varying(24),
    flow_runner_enabled boolean DEFAULT true NOT NULL,
    CONSTRAINT tenants_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'inactive'::text])))
);


--
-- Name: territories; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.territories (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    territory_code character varying(64) NOT NULL,
    name character varying(200) NOT NULL,
    parent_territory_id uuid,
    manager_employee_id uuid,
    description text,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: territory_geos; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.territory_geos (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    territory_id uuid NOT NULL,
    geo_id uuid NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: territory_members; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.territory_members (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    territory_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    role character varying(50),
    valid_from date,
    valid_until date,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: timesheet_entries; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.timesheet_entries (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    header_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    work_date date NOT NULL,
    project_id uuid,
    project_name_snapshot text,
    client text,
    task text,
    hours numeric(5,2) NOT NULL,
    work_type text DEFAULT 'regular'::text NOT NULL,
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    task_id uuid,
    CONSTRAINT timesheet_entries_hours_chk CHECK (((hours > (0)::numeric) AND (hours <= (24)::numeric)))
);


--
-- Name: timesheet_headers; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.timesheet_headers (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL,
    status text DEFAULT 'draft'::text NOT NULL,
    submitted_at timestamp with time zone,
    source_report_text text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by text,
    delete_reason text,
    CONSTRAINT timesheet_headers_period_chk CHECK ((period_end >= period_start))
);


--
-- Name: todos; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.todos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    entity_type text NOT NULL,
    entity_id uuid NOT NULL,
    title text NOT NULL,
    description text,
    status text DEFAULT 'open'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    completed_at timestamp with time zone,
    completed_by text,
    todo_type text,
    created_by text,
    due_at timestamp with time zone,
    CONSTRAINT todos_entity_type_chk CHECK ((entity_type = ANY (ARRAY['budget'::text, 'budget_change'::text, 'campaign'::text, 'contract'::text, 'employee_leave'::text, 'event'::text, 'expense_claim'::text, 'invoice'::text, 'lead'::text, 'opportunity'::text, 'payment'::text, 'picklist'::text, 'purchase_order'::text, 'purchase_request'::text, 'sales_order'::text, 'sales_quotation'::text, 'shipment'::text, 'timesheet_header'::text, 'approval_target'::text, 'business_object'::text, 'project'::text]))),
    CONSTRAINT todos_status_chk CHECK ((status = ANY (ARRAY['open'::text, 'completed'::text, 'cancelled'::text])))
);


--
-- Name: transfer_request_items; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.transfer_request_items (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    request_id uuid NOT NULL,
    line_no integer,
    product_id uuid NOT NULL,
    sku_id uuid,
    requested_quantity numeric(14,4) NOT NULL,
    notes text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT transfer_request_items_requested_qty_chk CHECK ((requested_quantity > (0)::numeric))
);


--
-- Name: transfer_requests; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.transfer_requests (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    request_no character varying(64) NOT NULL,
    from_facility character varying(100) NOT NULL,
    from_facility_id uuid,
    to_facility character varying(100) NOT NULL,
    to_facility_id uuid,
    employee_id uuid,
    title character varying(200),
    request_date date,
    expected_date date,
    status character varying(30) DEFAULT 'draft'::character varying NOT NULL,
    remarks text,
    custom_fields_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT transfer_requests_distinct_facilities_chk CHECK (((from_facility)::text <> (to_facility)::text))
);


--
-- Name: type_options; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.type_options (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    family character varying(50) NOT NULL,
    name character varying(50) NOT NULL,
    kind character varying(20) DEFAULT 'custom'::character varying NOT NULL,
    title character varying(200),
    description text,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    created_by character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    sign integer
);


--
-- Name: user_sessions; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.user_sessions (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    token_hash text NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.users (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    email text NOT NULL,
    name text,
    password_hash text,
    oidc_subject text,
    role text DEFAULT 'member'::text NOT NULL,
    employee_id uuid,
    status text DEFAULT 'active'::text NOT NULL,
    email_verified_at timestamp with time zone,
    invite_token_hash text,
    invite_expires_at timestamp with time zone,
    invited_by uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT users_status_chk CHECK ((status = ANY (ARRAY['invited'::text, 'active'::text, 'disabled'::text])))
);


--
-- Name: vendors; Type: TABLE; Schema: oryh; Owner: -
--

CREATE TABLE oryh.vendors (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    vendor_code text,
    name text NOT NULL,
    tax_id text,
    contact text,
    email text,
    phone text,
    status text DEFAULT 'active'::text NOT NULL,
    metadata_jsonb jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT vendors_status_chk CHECK ((status = ANY (ARRAY['active'::text, 'archived'::text])))
);


--
-- Name: audit_logs id; Type: DEFAULT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.audit_logs ALTER COLUMN id SET DEFAULT nextval('oryh.audit_logs_id_seq'::regclass);


--
-- Name: accounting_periods accounting_periods_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.accounting_periods
    ADD CONSTRAINT accounting_periods_pkey PRIMARY KEY (id);


--
-- Name: accounting_periods accounting_periods_start_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.accounting_periods
    ADD CONSTRAINT accounting_periods_start_uk UNIQUE (tenant_id, period_start);


--
-- Name: accounting_settings accounting_settings_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.accounting_settings
    ADD CONSTRAINT accounting_settings_pkey PRIMARY KEY (id);


--
-- Name: accounting_settings accounting_settings_tenant_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.accounting_settings
    ADD CONSTRAINT accounting_settings_tenant_uk UNIQUE (tenant_id);


--
-- Name: activities activities_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.activities
    ADD CONSTRAINT activities_pkey PRIMARY KEY (id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: api_keys api_keys_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.api_keys
    ADD CONSTRAINT api_keys_pkey PRIMARY KEY (id);


--
-- Name: approval_records approval_records_action_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.approval_records
    ADD CONSTRAINT approval_records_action_uk UNIQUE (tenant_id, entity_type, entity_id, round_no, sequence_no, action);


--
-- Name: approval_records approval_records_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.approval_records
    ADD CONSTRAINT approval_records_pkey PRIMARY KEY (id);


--
-- Name: business_objects approval_targets_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_objects
    ADD CONSTRAINT approval_targets_pkey PRIMARY KEY (id);


--
-- Name: attachments attachments_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.attachments
    ADD CONSTRAINT attachments_pkey PRIMARY KEY (id);


--
-- Name: attachments attachments_tenant_sha256_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.attachments
    ADD CONSTRAINT attachments_tenant_sha256_uk UNIQUE (tenant_id, sha256);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);


--
-- Name: billing_account_entries billing_account_entries_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.billing_account_entries
    ADD CONSTRAINT billing_account_entries_pkey PRIMARY KEY (id);


--
-- Name: billing_accounts billing_accounts_code_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.billing_accounts
    ADD CONSTRAINT billing_accounts_code_uk UNIQUE (tenant_id, account_code);


--
-- Name: billing_accounts billing_accounts_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.billing_accounts
    ADD CONSTRAINT billing_accounts_pkey PRIMARY KEY (id);


--
-- Name: bills_of_materials bills_of_materials_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.bills_of_materials
    ADD CONSTRAINT bills_of_materials_pkey PRIMARY KEY (id);


--
-- Name: bom_items bom_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.bom_items
    ADD CONSTRAINT bom_items_pkey PRIMARY KEY (id);


--
-- Name: budget_change_lines budget_change_lines_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_change_lines
    ADD CONSTRAINT budget_change_lines_pkey PRIMARY KEY (id);


--
-- Name: budget_changes budget_changes_change_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_changes
    ADD CONSTRAINT budget_changes_change_no_uk UNIQUE (tenant_id, change_no);


--
-- Name: budget_changes budget_changes_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_changes
    ADD CONSTRAINT budget_changes_pkey PRIMARY KEY (id);


--
-- Name: budget_entries budget_entries_change_line_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_entries
    ADD CONSTRAINT budget_entries_change_line_uk UNIQUE (tenant_id, change_line_id);


--
-- Name: budget_entries budget_entries_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_entries
    ADD CONSTRAINT budget_entries_pkey PRIMARY KEY (id);


--
-- Name: budget_lines budget_lines_code_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_code_uk UNIQUE (tenant_id, budget_id, line_code);


--
-- Name: budget_lines budget_lines_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_pkey PRIMARY KEY (id);


--
-- Name: budgets budgets_budget_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budgets
    ADD CONSTRAINT budgets_budget_no_uk UNIQUE (tenant_id, budget_no);


--
-- Name: budgets budgets_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budgets
    ADD CONSTRAINT budgets_pkey PRIMARY KEY (id);


--
-- Name: business_object_links business_object_links_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_object_links
    ADD CONSTRAINT business_object_links_pkey PRIMARY KEY (id);


--
-- Name: business_object_links business_object_links_unique_link; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_object_links
    ADD CONSTRAINT business_object_links_unique_link UNIQUE (tenant_id, source_object_id, target_object_id, link_type);


--
-- Name: campaign_members campaign_members_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaign_members
    ADD CONSTRAINT campaign_members_pkey PRIMARY KEY (id);


--
-- Name: campaigns campaigns_campaign_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaigns
    ADD CONSTRAINT campaigns_campaign_no_uk UNIQUE (tenant_id, campaign_no);


--
-- Name: campaigns campaigns_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaigns
    ADD CONSTRAINT campaigns_pkey PRIMARY KEY (id);


--
-- Name: capabilities capabilities_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.capabilities
    ADD CONSTRAINT capabilities_pkey PRIMARY KEY (id);


--
-- Name: capabilities capabilities_tenant_name_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.capabilities
    ADD CONSTRAINT capabilities_tenant_name_uk UNIQUE (tenant_id, name);


--
-- Name: communication_events communication_events_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.communication_events
    ADD CONSTRAINT communication_events_pkey PRIMARY KEY (id);


--
-- Name: contract_documents contract_documents_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_documents
    ADD CONSTRAINT contract_documents_pkey PRIMARY KEY (id);


--
-- Name: contract_documents contract_documents_tenant_contract_attachment_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_documents
    ADD CONSTRAINT contract_documents_tenant_contract_attachment_uk UNIQUE (tenant_id, contract_id, attachment_id);


--
-- Name: contract_items contract_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_items
    ADD CONSTRAINT contract_items_pkey PRIMARY KEY (id);


--
-- Name: contract_terms contract_terms_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_terms
    ADD CONSTRAINT contract_terms_pkey PRIMARY KEY (id);


--
-- Name: contracts contracts_contract_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contracts
    ADD CONSTRAINT contracts_contract_no_uk UNIQUE (tenant_id, contract_no);


--
-- Name: contracts contracts_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contracts
    ADD CONSTRAINT contracts_pkey PRIMARY KEY (id);


--
-- Name: cost_centers cost_centers_code_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.cost_centers
    ADD CONSTRAINT cost_centers_code_uk UNIQUE (tenant_id, cost_center_code);


--
-- Name: cost_centers cost_centers_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.cost_centers
    ADD CONSTRAINT cost_centers_pkey PRIMARY KEY (id);


--
-- Name: customer_contacts customer_contacts_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_contacts
    ADD CONSTRAINT customer_contacts_pkey PRIMARY KEY (id);


--
-- Name: customer_identities customer_identities_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identities
    ADD CONSTRAINT customer_identities_pkey PRIMARY KEY (id);


--
-- Name: customer_identities customer_identities_source_ext_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identities
    ADD CONSTRAINT customer_identities_source_ext_uk UNIQUE (tenant_id, source, external_id);


--
-- Name: customer_identities customer_identities_tenant_id_id_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identities
    ADD CONSTRAINT customer_identities_tenant_id_id_uk UNIQUE (tenant_id, id);


--
-- Name: customer_identity_links customer_identity_links_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identity_links
    ADD CONSTRAINT customer_identity_links_pkey PRIMARY KEY (id);


--
-- Name: customer_products customer_products_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_products
    ADD CONSTRAINT customer_products_pkey PRIMARY KEY (id);


--
-- Name: customer_products customer_products_tenant_product_customer_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_products
    ADD CONSTRAINT customer_products_tenant_product_customer_uk UNIQUE (tenant_id, product_id, customer_id);


--
-- Name: customer_relations customer_relations_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_relations
    ADD CONSTRAINT customer_relations_pkey PRIMARY KEY (id);


--
-- Name: customer_statement_items customer_statement_items_line_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_statement_items
    ADD CONSTRAINT customer_statement_items_line_no_uk UNIQUE (statement_id, line_no);


--
-- Name: customer_statement_items customer_statement_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_statement_items
    ADD CONSTRAINT customer_statement_items_pkey PRIMARY KEY (id);


--
-- Name: customer_statements customer_statements_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_statements
    ADD CONSTRAINT customer_statements_pkey PRIMARY KEY (id);


--
-- Name: customer_statements customer_statements_statement_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_statements
    ADD CONSTRAINT customer_statements_statement_no_uk UNIQUE (tenant_id, statement_no);


--
-- Name: customers customers_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customers
    ADD CONSTRAINT customers_pkey PRIMARY KEY (id);


--
-- Name: device_authorizations device_authorizations_device_code_hash_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.device_authorizations
    ADD CONSTRAINT device_authorizations_device_code_hash_key UNIQUE (device_code_hash);


--
-- Name: device_authorizations device_authorizations_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.device_authorizations
    ADD CONSTRAINT device_authorizations_pkey PRIMARY KEY (id);


--
-- Name: document_parties document_parties_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.document_parties
    ADD CONSTRAINT document_parties_pkey PRIMARY KEY (id);


--
-- Name: document_parties document_parties_role_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.document_parties
    ADD CONSTRAINT document_parties_role_uk UNIQUE (entity_type, entity_id, customer_id, party_role);


--
-- Name: employee_leaves employee_leaves_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.employee_leaves
    ADD CONSTRAINT employee_leaves_pkey PRIMARY KEY (id);


--
-- Name: employees employees_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.employees
    ADD CONSTRAINT employees_pkey PRIMARY KEY (id);


--
-- Name: enterprise_pilot_applications enterprise_pilot_applications_email_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.enterprise_pilot_applications
    ADD CONSTRAINT enterprise_pilot_applications_email_uk UNIQUE (email);


--
-- Name: enterprise_pilot_applications enterprise_pilot_applications_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.enterprise_pilot_applications
    ADD CONSTRAINT enterprise_pilot_applications_pkey PRIMARY KEY (id);


--
-- Name: event_participants event_participants_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.event_participants
    ADD CONSTRAINT event_participants_pkey PRIMARY KEY (id);


--
-- Name: events events_event_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.events
    ADD CONSTRAINT events_event_no_uk UNIQUE (tenant_id, event_no);


--
-- Name: events events_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.events
    ADD CONSTRAINT events_pkey PRIMARY KEY (id);


--
-- Name: exchange_rates exchange_rates_fact_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.exchange_rates
    ADD CONSTRAINT exchange_rates_fact_uk UNIQUE (tenant_id, from_currency, to_currency, rate_date, rate_type);


--
-- Name: exchange_rates exchange_rates_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.exchange_rates
    ADD CONSTRAINT exchange_rates_pkey PRIMARY KEY (id);


--
-- Name: expense_claims expense_claims_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_claims
    ADD CONSTRAINT expense_claims_pkey PRIMARY KEY (id);


--
-- Name: expense_items expense_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_items
    ADD CONSTRAINT expense_items_pkey PRIMARY KEY (id);


--
-- Name: external_document_links external_document_links_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.external_document_links
    ADD CONSTRAINT external_document_links_pkey PRIMARY KEY (id);


--
-- Name: external_document_links external_document_links_unique_link; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.external_document_links
    ADD CONSTRAINT external_document_links_unique_link UNIQUE (tenant_id, source, external_kind, external_no, entity_type, entity_id);


--
-- Name: external_product_maps external_product_maps_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.external_product_maps
    ADD CONSTRAINT external_product_maps_pkey PRIMARY KEY (id);


--
-- Name: facilities facilities_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.facilities
    ADD CONSTRAINT facilities_pkey PRIMARY KEY (id);


--
-- Name: fin_account_transactions fin_account_transactions_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.fin_account_transactions
    ADD CONSTRAINT fin_account_transactions_pkey PRIMARY KEY (id);


--
-- Name: fin_accounts fin_accounts_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.fin_accounts
    ADD CONSTRAINT fin_accounts_pkey PRIMARY KEY (id);


--
-- Name: fin_accounts fin_accounts_tenant_name_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.fin_accounts
    ADD CONSTRAINT fin_accounts_tenant_name_uk UNIQUE (tenant_id, name);


--
-- Name: flow_runs flow_runs_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.flow_runs
    ADD CONSTRAINT flow_runs_pkey PRIMARY KEY (id);


--
-- Name: flow_subscriptions flow_subscriptions_entity_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.flow_subscriptions
    ADD CONSTRAINT flow_subscriptions_entity_uk UNIQUE (tenant_id, entity_type);


--
-- Name: flow_subscriptions flow_subscriptions_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.flow_subscriptions
    ADD CONSTRAINT flow_subscriptions_pkey PRIMARY KEY (id);


--
-- Name: geos geos_geo_code_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.geos
    ADD CONSTRAINT geos_geo_code_uk UNIQUE (tenant_id, geo_code);


--
-- Name: geos geos_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.geos
    ADD CONSTRAINT geos_pkey PRIMARY KEY (id);


--
-- Name: idempotency_records idempotency_records_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.idempotency_records
    ADD CONSTRAINT idempotency_records_pkey PRIMARY KEY (id);


--
-- Name: inventory_item_details inventory_item_details_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.inventory_item_details
    ADD CONSTRAINT inventory_item_details_pkey PRIMARY KEY (id);


--
-- Name: inventory_items inventory_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.inventory_items
    ADD CONSTRAINT inventory_items_pkey PRIMARY KEY (id);


--
-- Name: invoice_items invoice_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_pkey PRIMARY KEY (id);


--
-- Name: invoice_offsets invoice_offsets_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_offsets
    ADD CONSTRAINT invoice_offsets_pkey PRIMARY KEY (id);


--
-- Name: invoices invoices_invoice_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_invoice_no_uk UNIQUE (tenant_id, invoice_no);


--
-- Name: invoices invoices_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_pkey PRIMARY KEY (id);


--
-- Name: journal_entries journal_entries_entry_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_entries
    ADD CONSTRAINT journal_entries_entry_no_uk UNIQUE (tenant_id, entry_no);


--
-- Name: journal_entries journal_entries_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_entries
    ADD CONSTRAINT journal_entries_pkey PRIMARY KEY (id);


--
-- Name: journal_lines journal_lines_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_pkey PRIMARY KEY (id);


--
-- Name: leads leads_lead_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.leads
    ADD CONSTRAINT leads_lead_no_uk UNIQUE (tenant_id, lead_no);


--
-- Name: leads leads_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.leads
    ADD CONSTRAINT leads_pkey PRIMARY KEY (id);


--
-- Name: ledger_accounts ledger_accounts_code_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.ledger_accounts
    ADD CONSTRAINT ledger_accounts_code_uk UNIQUE (tenant_id, account_code);


--
-- Name: ledger_accounts ledger_accounts_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.ledger_accounts
    ADD CONSTRAINT ledger_accounts_pkey PRIMARY KEY (id);


--
-- Name: ledger_waivers ledger_waivers_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.ledger_waivers
    ADD CONSTRAINT ledger_waivers_pkey PRIMARY KEY (id);


--
-- Name: oauth_authorization_codes oauth_authorization_codes_code_hash_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.oauth_authorization_codes
    ADD CONSTRAINT oauth_authorization_codes_code_hash_key UNIQUE (code_hash);


--
-- Name: oauth_authorization_codes oauth_authorization_codes_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.oauth_authorization_codes
    ADD CONSTRAINT oauth_authorization_codes_pkey PRIMARY KEY (id);


--
-- Name: oauth_public_clients oauth_public_clients_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.oauth_public_clients
    ADD CONSTRAINT oauth_public_clients_pkey PRIMARY KEY (id);


--
-- Name: object_type_definitions object_type_definitions_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.object_type_definitions
    ADD CONSTRAINT object_type_definitions_pkey PRIMARY KEY (id);


--
-- Name: object_type_definitions object_type_definitions_tenant_kind_type_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.object_type_definitions
    ADD CONSTRAINT object_type_definitions_tenant_kind_type_uk UNIQUE (tenant_id, entity_kind, object_type);


--
-- Name: opportunities opportunities_opportunity_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunities
    ADD CONSTRAINT opportunities_opportunity_no_uk UNIQUE (tenant_id, opportunity_no);


--
-- Name: opportunities opportunities_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunities
    ADD CONSTRAINT opportunities_pkey PRIMARY KEY (id);


--
-- Name: opportunity_contacts opportunity_contacts_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunity_contacts
    ADD CONSTRAINT opportunity_contacts_pkey PRIMARY KEY (id);


--
-- Name: opportunity_contacts opportunity_contacts_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunity_contacts
    ADD CONSTRAINT opportunity_contacts_uk UNIQUE (tenant_id, opportunity_id, contact_id);


--
-- Name: opportunity_items opportunity_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunity_items
    ADD CONSTRAINT opportunity_items_pkey PRIMARY KEY (id);


--
-- Name: pay_histories pay_histories_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.pay_histories
    ADD CONSTRAINT pay_histories_pkey PRIMARY KEY (id);


--
-- Name: payment_applications payment_applications_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_pkey PRIMARY KEY (id);


--
-- Name: payments payments_payment_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payments
    ADD CONSTRAINT payments_payment_no_uk UNIQUE (tenant_id, payment_no);


--
-- Name: payments payments_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payments
    ADD CONSTRAINT payments_pkey PRIMARY KEY (id);


--
-- Name: pending_registrations pending_registrations_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.pending_registrations
    ADD CONSTRAINT pending_registrations_pkey PRIMARY KEY (id);


--
-- Name: pending_registrations pending_registrations_token_hash_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.pending_registrations
    ADD CONSTRAINT pending_registrations_token_hash_key UNIQUE (token_hash);


--
-- Name: picklist_items picklist_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklist_items
    ADD CONSTRAINT picklist_items_pkey PRIMARY KEY (id);


--
-- Name: picklists picklists_picklist_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklists
    ADD CONSTRAINT picklists_picklist_no_uk UNIQUE (tenant_id, picklist_no);


--
-- Name: picklists picklists_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklists
    ADD CONSTRAINT picklists_pkey PRIMARY KEY (id);


--
-- Name: platform_admins platform_admins_email_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.platform_admins
    ADD CONSTRAINT platform_admins_email_key UNIQUE (email);


--
-- Name: platform_admins platform_admins_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.platform_admins
    ADD CONSTRAINT platform_admins_pkey PRIMARY KEY (id);


--
-- Name: platform_sessions platform_sessions_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.platform_sessions
    ADD CONSTRAINT platform_sessions_pkey PRIMARY KEY (id);


--
-- Name: platform_sessions platform_sessions_token_hash_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.platform_sessions
    ADD CONSTRAINT platform_sessions_token_hash_key UNIQUE (token_hash);


--
-- Name: platform_settings platform_settings_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.platform_settings
    ADD CONSTRAINT platform_settings_pkey PRIMARY KEY (key);


--
-- Name: business_rules policies_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_rules
    ADD CONSTRAINT policies_pkey PRIMARY KEY (id);


--
-- Name: business_rules policies_version_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_rules
    ADD CONSTRAINT policies_version_uk UNIQUE (tenant_id, code, version);


--
-- Name: price_rules price_rules_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.price_rules
    ADD CONSTRAINT price_rules_pkey PRIMARY KEY (id);


--
-- Name: product_categories product_categories_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_categories
    ADD CONSTRAINT product_categories_pkey PRIMARY KEY (id);


--
-- Name: product_classifications product_classifications_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_classifications
    ADD CONSTRAINT product_classifications_pkey PRIMARY KEY (id);


--
-- Name: product_classifications product_classifications_product_axis_val_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_classifications
    ADD CONSTRAINT product_classifications_product_axis_val_uk UNIQUE (tenant_id, product_id, axis, value);


--
-- Name: product_images product_images_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_images
    ADD CONSTRAINT product_images_pkey PRIMARY KEY (id);


--
-- Name: product_images product_images_tenant_product_attachment_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_images
    ADD CONSTRAINT product_images_tenant_product_attachment_uk UNIQUE (tenant_id, product_id, attachment_id);


--
-- Name: product_prices product_prices_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_prices
    ADD CONSTRAINT product_prices_pkey PRIMARY KEY (id);


--
-- Name: product_skus product_skus_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_skus
    ADD CONSTRAINT product_skus_pkey PRIMARY KEY (id);


--
-- Name: products products_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.products
    ADD CONSTRAINT products_pkey PRIMARY KEY (id);


--
-- Name: project_baselines project_baselines_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_baselines
    ADD CONSTRAINT project_baselines_no_uk UNIQUE (tenant_id, project_id, baseline_no);


--
-- Name: project_baselines project_baselines_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_baselines
    ADD CONSTRAINT project_baselines_pkey PRIMARY KEY (id);


--
-- Name: project_issues project_issues_issue_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_issues
    ADD CONSTRAINT project_issues_issue_no_uk UNIQUE (tenant_id, issue_no);


--
-- Name: project_issues project_issues_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_issues
    ADD CONSTRAINT project_issues_pkey PRIMARY KEY (id);


--
-- Name: project_milestones project_milestones_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_milestones
    ADD CONSTRAINT project_milestones_pkey PRIMARY KEY (id);


--
-- Name: project_reports project_reports_period_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_reports
    ADD CONSTRAINT project_reports_period_uk UNIQUE (tenant_id, project_id, period_start, revision);


--
-- Name: project_reports project_reports_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_reports
    ADD CONSTRAINT project_reports_pkey PRIMARY KEY (id);


--
-- Name: project_task_dependencies project_task_dependencies_pair_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_task_dependencies
    ADD CONSTRAINT project_task_dependencies_pair_uk UNIQUE (tenant_id, predecessor_task_id, successor_task_id);


--
-- Name: project_task_dependencies project_task_dependencies_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_task_dependencies
    ADD CONSTRAINT project_task_dependencies_pkey PRIMARY KEY (id);


--
-- Name: project_tasks project_tasks_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_tasks
    ADD CONSTRAINT project_tasks_pkey PRIMARY KEY (id);


--
-- Name: projects projects_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.projects
    ADD CONSTRAINT projects_pkey PRIMARY KEY (id);


--
-- Name: purchase_order_adjustments purchase_order_adjustments_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_adjustments
    ADD CONSTRAINT purchase_order_adjustments_pkey PRIMARY KEY (id);


--
-- Name: purchase_order_items purchase_order_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_items
    ADD CONSTRAINT purchase_order_items_pkey PRIMARY KEY (id);


--
-- Name: purchase_orders purchase_orders_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_pkey PRIMARY KEY (id);


--
-- Name: purchase_orders purchase_orders_po_number_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_po_number_uk UNIQUE (tenant_id, po_number);


--
-- Name: purchase_request_items purchase_request_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_request_items
    ADD CONSTRAINT purchase_request_items_pkey PRIMARY KEY (id);


--
-- Name: purchase_requests purchase_requests_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_requests
    ADD CONSTRAINT purchase_requests_pkey PRIMARY KEY (id);


--
-- Name: resource_bookings resource_bookings_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.resource_bookings
    ADD CONSTRAINT resource_bookings_pkey PRIMARY KEY (id);


--
-- Name: resources resources_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.resources
    ADD CONSTRAINT resources_pkey PRIMARY KEY (id);


--
-- Name: roles roles_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.roles
    ADD CONSTRAINT roles_pkey PRIMARY KEY (id);


--
-- Name: roles roles_tenant_name_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.roles
    ADD CONSTRAINT roles_tenant_name_uk UNIQUE (tenant_id, name);


--
-- Name: sales_channels sales_channels_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_channels
    ADD CONSTRAINT sales_channels_pkey PRIMARY KEY (id);


--
-- Name: sales_channels sales_channels_tenant_code_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_channels
    ADD CONSTRAINT sales_channels_tenant_code_uk UNIQUE (tenant_id, channel_code);


--
-- Name: sales_order_adjustments sales_order_adjustments_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_adjustments
    ADD CONSTRAINT sales_order_adjustments_pkey PRIMARY KEY (id);


--
-- Name: sales_order_item_attributions sales_order_item_attributions_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_item_attributions
    ADD CONSTRAINT sales_order_item_attributions_pkey PRIMARY KEY (id);


--
-- Name: sales_order_items sales_order_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_items
    ADD CONSTRAINT sales_order_items_pkey PRIMARY KEY (id);


--
-- Name: sales_order_items sales_order_items_tenant_id_id_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_items
    ADD CONSTRAINT sales_order_items_tenant_id_id_uk UNIQUE (tenant_id, id);


--
-- Name: sales_orders sales_orders_order_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_order_no_uk UNIQUE (tenant_id, order_no);


--
-- Name: sales_orders sales_orders_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_pkey PRIMARY KEY (id);


--
-- Name: sales_quotation_adjustments sales_quotation_adjustments_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_adjustments
    ADD CONSTRAINT sales_quotation_adjustments_pkey PRIMARY KEY (id);


--
-- Name: sales_quotation_items sales_quotation_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_items
    ADD CONSTRAINT sales_quotation_items_pkey PRIMARY KEY (id);


--
-- Name: sales_quotations sales_quotations_number_rev_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotations
    ADD CONSTRAINT sales_quotations_number_rev_uk UNIQUE (tenant_id, quote_number, revision_no);


--
-- Name: sales_quotations sales_quotations_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotations
    ADD CONSTRAINT sales_quotations_pkey PRIMARY KEY (id);


--
-- Name: shipment_items shipment_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipment_items
    ADD CONSTRAINT shipment_items_pkey PRIMARY KEY (id);


--
-- Name: shipments shipments_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipments
    ADD CONSTRAINT shipments_pkey PRIMARY KEY (id);


--
-- Name: shipments shipments_shipment_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipments
    ADD CONSTRAINT shipments_shipment_no_uk UNIQUE (tenant_id, shipment_no);


--
-- Name: statement_layout_rows statement_layout_rows_code_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.statement_layout_rows
    ADD CONSTRAINT statement_layout_rows_code_uk UNIQUE (layout_id, code);


--
-- Name: statement_layout_rows statement_layout_rows_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.statement_layout_rows
    ADD CONSTRAINT statement_layout_rows_pkey PRIMARY KEY (id);


--
-- Name: statement_layout_rows statement_layout_rows_row_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.statement_layout_rows
    ADD CONSTRAINT statement_layout_rows_row_no_uk UNIQUE (layout_id, row_no);


--
-- Name: statement_layouts statement_layouts_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.statement_layouts
    ADD CONSTRAINT statement_layouts_pkey PRIMARY KEY (id);


--
-- Name: stock_transfer_items stock_transfer_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfer_items
    ADD CONSTRAINT stock_transfer_items_pkey PRIMARY KEY (id);


--
-- Name: stock_transfers stock_transfers_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfers
    ADD CONSTRAINT stock_transfers_pkey PRIMARY KEY (id);


--
-- Name: stock_transfers stock_transfers_tenant_id_id_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfers
    ADD CONSTRAINT stock_transfers_tenant_id_id_uk UNIQUE (tenant_id, id);


--
-- Name: stock_transfers stock_transfers_transfer_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfers
    ADD CONSTRAINT stock_transfers_transfer_no_uk UNIQUE (tenant_id, transfer_no);


--
-- Name: store_daily_reports store_daily_reports_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_daily_reports
    ADD CONSTRAINT store_daily_reports_pkey PRIMARY KEY (id);


--
-- Name: store_facilities store_facilities_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_facilities
    ADD CONSTRAINT store_facilities_pkey PRIMARY KEY (id);


--
-- Name: store_facilities store_facilities_tenant_store_facility_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_facilities
    ADD CONSTRAINT store_facilities_tenant_store_facility_uk UNIQUE (tenant_id, store_id, facility_id);


--
-- Name: store_group_members store_group_members_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_group_members
    ADD CONSTRAINT store_group_members_pkey PRIMARY KEY (id);


--
-- Name: store_group_members store_group_members_store_axis_name_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_group_members
    ADD CONSTRAINT store_group_members_store_axis_name_uk UNIQUE (tenant_id, store_id, group_axis, group_name);


--
-- Name: stores stores_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stores
    ADD CONSTRAINT stores_pkey PRIMARY KEY (id);


--
-- Name: supplier_products supplier_products_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.supplier_products
    ADD CONSTRAINT supplier_products_pkey PRIMARY KEY (id);


--
-- Name: supplier_products supplier_products_tenant_product_vendor_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.supplier_products
    ADD CONSTRAINT supplier_products_tenant_product_vendor_uk UNIQUE (tenant_id, product_id, vendor_id);


--
-- Name: tenant_skill_assignments tenant_skill_assignments_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.tenant_skill_assignments
    ADD CONSTRAINT tenant_skill_assignments_pkey PRIMARY KEY (id);


--
-- Name: tenant_skill_assignments tenant_skill_assignments_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.tenant_skill_assignments
    ADD CONSTRAINT tenant_skill_assignments_uk UNIQUE (tenant_id, skill_id, subject_type, subject_id);


--
-- Name: tenant_skills tenant_skills_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.tenant_skills
    ADD CONSTRAINT tenant_skills_pkey PRIMARY KEY (id);


--
-- Name: tenant_skills tenant_skills_tenant_name_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.tenant_skills
    ADD CONSTRAINT tenant_skills_tenant_name_uk UNIQUE (tenant_id, name);


--
-- Name: tenants tenants_email_domain_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.tenants
    ADD CONSTRAINT tenants_email_domain_key UNIQUE (email_domain);


--
-- Name: tenants tenants_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.tenants
    ADD CONSTRAINT tenants_pkey PRIMARY KEY (id);


--
-- Name: territories territories_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territories
    ADD CONSTRAINT territories_pkey PRIMARY KEY (id);


--
-- Name: territories territories_territory_code_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territories
    ADD CONSTRAINT territories_territory_code_uk UNIQUE (tenant_id, territory_code);


--
-- Name: territory_geos territory_geos_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territory_geos
    ADD CONSTRAINT territory_geos_pkey PRIMARY KEY (id);


--
-- Name: territory_geos territory_geos_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territory_geos
    ADD CONSTRAINT territory_geos_uk UNIQUE (tenant_id, territory_id, geo_id);


--
-- Name: territory_members territory_members_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territory_members
    ADD CONSTRAINT territory_members_pkey PRIMARY KEY (id);


--
-- Name: territory_members territory_members_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territory_members
    ADD CONSTRAINT territory_members_uk UNIQUE (tenant_id, territory_id, employee_id);


--
-- Name: timesheet_entries timesheet_entries_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.timesheet_entries
    ADD CONSTRAINT timesheet_entries_pkey PRIMARY KEY (id);


--
-- Name: timesheet_headers timesheet_headers_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.timesheet_headers
    ADD CONSTRAINT timesheet_headers_pkey PRIMARY KEY (id);


--
-- Name: todos todos_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.todos
    ADD CONSTRAINT todos_pkey PRIMARY KEY (id);


--
-- Name: transfer_request_items transfer_request_items_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_request_items
    ADD CONSTRAINT transfer_request_items_pkey PRIMARY KEY (id);


--
-- Name: transfer_requests transfer_requests_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_requests
    ADD CONSTRAINT transfer_requests_pkey PRIMARY KEY (id);


--
-- Name: transfer_requests transfer_requests_request_no_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_requests
    ADD CONSTRAINT transfer_requests_request_no_uk UNIQUE (tenant_id, request_no);


--
-- Name: transfer_requests transfer_requests_tenant_id_id_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_requests
    ADD CONSTRAINT transfer_requests_tenant_id_id_uk UNIQUE (tenant_id, id);


--
-- Name: type_options type_options_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.type_options
    ADD CONSTRAINT type_options_pkey PRIMARY KEY (id);


--
-- Name: type_options type_options_tenant_family_name_uk; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.type_options
    ADD CONSTRAINT type_options_tenant_family_name_uk UNIQUE (tenant_id, family, name);


--
-- Name: idempotency_records uq_idempotency_records_scope_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.idempotency_records
    ADD CONSTRAINT uq_idempotency_records_scope_key UNIQUE (scope_hash, key);


--
-- Name: user_sessions user_sessions_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.user_sessions
    ADD CONSTRAINT user_sessions_pkey PRIMARY KEY (id);


--
-- Name: user_sessions user_sessions_token_hash_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.user_sessions
    ADD CONSTRAINT user_sessions_token_hash_key UNIQUE (token_hash);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_employee_id_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.users
    ADD CONSTRAINT users_employee_id_key UNIQUE (employee_id);


--
-- Name: users users_invite_token_hash_key; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.users
    ADD CONSTRAINT users_invite_token_hash_key UNIQUE (invite_token_hash);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: vendors vendors_pkey; Type: CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.vendors
    ADD CONSTRAINT vendors_pkey PRIMARY KEY (id);


--
-- Name: accounting_periods_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX accounting_periods_tenant_id_idx ON oryh.accounting_periods USING btree (tenant_id);


--
-- Name: accounting_settings_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX accounting_settings_tenant_id_idx ON oryh.accounting_settings USING btree (tenant_id);


--
-- Name: activities_communication_event_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX activities_communication_event_id_idx ON oryh.activities USING btree (communication_event_id);


--
-- Name: activities_contact_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX activities_contact_id_idx ON oryh.activities USING btree (contact_id);


--
-- Name: activities_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX activities_customer_id_idx ON oryh.activities USING btree (customer_id);


--
-- Name: activities_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX activities_employee_id_idx ON oryh.activities USING btree (employee_id);


--
-- Name: activities_event_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX activities_event_id_idx ON oryh.activities USING btree (event_id);


--
-- Name: activities_lead_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX activities_lead_id_idx ON oryh.activities USING btree (lead_id);


--
-- Name: activities_opportunity_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX activities_opportunity_id_idx ON oryh.activities USING btree (opportunity_id);


--
-- Name: activities_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX activities_tenant_id_idx ON oryh.activities USING btree (tenant_id);


--
-- Name: api_keys_key_hash_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX api_keys_key_hash_uk ON oryh.api_keys USING btree (key_hash);


--
-- Name: api_keys_refresh_token_hash_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX api_keys_refresh_token_hash_idx ON oryh.api_keys USING btree (refresh_token_hash);


--
-- Name: api_keys_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX api_keys_tenant_idx ON oryh.api_keys USING btree (tenant_id);


--
-- Name: api_keys_user_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX api_keys_user_idx ON oryh.api_keys USING btree (user_id);


--
-- Name: approval_records_one_decision_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX approval_records_one_decision_uk ON oryh.approval_records USING btree (tenant_id, entity_type, entity_id, round_no, sequence_no) WHERE ((historical_conflict_closed IS FALSE) AND (action = ANY (ARRAY['approved'::text, 'rejected'::text, 'returned'::text])));


--
-- Name: attachments_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX attachments_tenant_idx ON oryh.attachments USING btree (tenant_id);


--
-- Name: audit_logs_tenant_entity_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX audit_logs_tenant_entity_idx ON oryh.audit_logs USING btree (tenant_id, entity_type, entity_id, id DESC);


--
-- Name: audit_logs_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX audit_logs_tenant_idx ON oryh.audit_logs USING btree (tenant_id, id DESC);


--
-- Name: billing_account_entries_account_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_account_entries_account_idx ON oryh.billing_account_entries USING btree (billing_account_id);


--
-- Name: billing_account_entries_entity_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_account_entries_entity_idx ON oryh.billing_account_entries USING btree (entity_id);


--
-- Name: billing_account_entries_expiry_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_account_entries_expiry_idx ON oryh.billing_account_entries USING btree (tenant_id, billing_account_id, expires_at);


--
-- Name: billing_account_entries_idempotency_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX billing_account_entries_idempotency_uk ON oryh.billing_account_entries USING btree (tenant_id, billing_account_id, idempotency_key, idempotency_seq) WHERE (idempotency_key IS NOT NULL);


--
-- Name: billing_account_entries_reason_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_account_entries_reason_idx ON oryh.billing_account_entries USING btree (reason);


--
-- Name: billing_account_entries_source_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_account_entries_source_idx ON oryh.billing_account_entries USING btree (tenant_id, entity_type, entity_id);


--
-- Name: billing_account_entries_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_account_entries_tenant_idx ON oryh.billing_account_entries USING btree (tenant_id);


--
-- Name: billing_accounts_customer_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_accounts_customer_idx ON oryh.billing_accounts USING btree (customer_id);


--
-- Name: billing_accounts_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_accounts_employee_idx ON oryh.billing_accounts USING btree (employee_id);


--
-- Name: billing_accounts_external_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_accounts_external_idx ON oryh.billing_accounts USING btree (external_account_id);


--
-- Name: billing_accounts_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_accounts_tenant_idx ON oryh.billing_accounts USING btree (tenant_id);


--
-- Name: billing_accounts_unit_type_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_accounts_unit_type_idx ON oryh.billing_accounts USING btree (tenant_id, unit_type);


--
-- Name: billing_accounts_vendor_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX billing_accounts_vendor_idx ON oryh.billing_accounts USING btree (vendor_id);


--
-- Name: bills_of_materials_active_product_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX bills_of_materials_active_product_uq ON oryh.bills_of_materials USING btree (tenant_id, product_id) WHERE ((status)::text = 'active'::text);


--
-- Name: bills_of_materials_product_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX bills_of_materials_product_id_idx ON oryh.bills_of_materials USING btree (product_id);


--
-- Name: bills_of_materials_tenant_code_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX bills_of_materials_tenant_code_uq ON oryh.bills_of_materials USING btree (tenant_id, bom_code) WHERE (bom_code IS NOT NULL);


--
-- Name: bills_of_materials_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX bills_of_materials_tenant_idx ON oryh.bills_of_materials USING btree (tenant_id);


--
-- Name: bom_items_bom_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX bom_items_bom_id_idx ON oryh.bom_items USING btree (bom_id);


--
-- Name: bom_items_component_product_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX bom_items_component_product_id_idx ON oryh.bom_items USING btree (component_product_id);


--
-- Name: bom_items_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX bom_items_tenant_idx ON oryh.bom_items USING btree (tenant_id);


--
-- Name: budget_change_lines_budget_line_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_change_lines_budget_line_id_idx ON oryh.budget_change_lines USING btree (budget_line_id);


--
-- Name: budget_change_lines_change_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_change_lines_change_id_idx ON oryh.budget_change_lines USING btree (change_id);


--
-- Name: budget_change_lines_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_change_lines_tenant_id_idx ON oryh.budget_change_lines USING btree (tenant_id);


--
-- Name: budget_changes_budget_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_changes_budget_id_idx ON oryh.budget_changes USING btree (budget_id);


--
-- Name: budget_changes_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_changes_employee_id_idx ON oryh.budget_changes USING btree (employee_id);


--
-- Name: budget_changes_source_budget_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_changes_source_budget_id_idx ON oryh.budget_changes USING btree (source_budget_id);


--
-- Name: budget_changes_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_changes_tenant_id_idx ON oryh.budget_changes USING btree (tenant_id);


--
-- Name: budget_entries_budget_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_entries_budget_id_idx ON oryh.budget_entries USING btree (budget_id);


--
-- Name: budget_entries_budget_line_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_entries_budget_line_id_idx ON oryh.budget_entries USING btree (budget_line_id);


--
-- Name: budget_entries_change_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_entries_change_id_idx ON oryh.budget_entries USING btree (change_id);


--
-- Name: budget_entries_line_month_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_entries_line_month_idx ON oryh.budget_entries USING btree (tenant_id, budget_line_id, period_month);


--
-- Name: budget_entries_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_entries_tenant_id_idx ON oryh.budget_entries USING btree (tenant_id);


--
-- Name: budget_lines_budget_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_lines_budget_id_idx ON oryh.budget_lines USING btree (budget_id);


--
-- Name: budget_lines_collector_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX budget_lines_collector_uk ON oryh.budget_lines USING btree (tenant_id, budget_id, category) WHERE (((status)::text = 'active'::text) AND (parent_line_id IS NULL) AND ((category)::text = ANY ((ARRAY['labour'::character varying, 'marketing'::character varying, 'sales'::character varying])::text[])));


--
-- Name: budget_lines_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_lines_customer_id_idx ON oryh.budget_lines USING btree (customer_id);


--
-- Name: budget_lines_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_lines_employee_id_idx ON oryh.budget_lines USING btree (employee_id);


--
-- Name: budget_lines_owner_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_lines_owner_employee_id_idx ON oryh.budget_lines USING btree (owner_employee_id);


--
-- Name: budget_lines_parent_line_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_lines_parent_line_id_idx ON oryh.budget_lines USING btree (parent_line_id);


--
-- Name: budget_lines_product_category_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_lines_product_category_id_idx ON oryh.budget_lines USING btree (product_category_id);


--
-- Name: budget_lines_sub_target_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX budget_lines_sub_target_uk ON oryh.budget_lines USING btree (tenant_id, parent_line_id, COALESCE(employee_id, territory_id, customer_id, product_category_id, store_id, sales_channel_id), COALESCE(period_start, '0001-01-01'::date)) WHERE (((status)::text = 'active'::text) AND (parent_line_id IS NOT NULL));


--
-- Name: budget_lines_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_lines_tenant_id_idx ON oryh.budget_lines USING btree (tenant_id);


--
-- Name: budget_lines_territory_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budget_lines_territory_id_idx ON oryh.budget_lines USING btree (territory_id);


--
-- Name: budgets_cost_center_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budgets_cost_center_id_idx ON oryh.budgets USING btree (cost_center_id);


--
-- Name: budgets_owner_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budgets_owner_employee_id_idx ON oryh.budgets USING btree (owner_employee_id);


--
-- Name: budgets_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX budgets_tenant_id_idx ON oryh.budgets USING btree (tenant_id);


--
-- Name: business_object_links_tenant_source_type_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX business_object_links_tenant_source_type_idx ON oryh.business_object_links USING btree (tenant_id, source_object_id, link_type, created_at DESC);


--
-- Name: business_object_links_tenant_target_type_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX business_object_links_tenant_target_type_idx ON oryh.business_object_links USING btree (tenant_id, target_object_id, link_type, created_at DESC);


--
-- Name: business_objects_payload_gin_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX business_objects_payload_gin_idx ON oryh.business_objects USING gin (payload_jsonb jsonb_path_ops);


--
-- Name: business_objects_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX business_objects_tenant_status_idx ON oryh.business_objects USING btree (tenant_id, status, created_at DESC) WHERE (deleted_at IS NULL);


--
-- Name: business_rules_scope_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX business_rules_scope_idx ON oryh.business_rules USING btree (tenant_id, kind, entity_kind, object_type, status);


--
-- Name: campaign_members_campaign_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX campaign_members_campaign_id_idx ON oryh.campaign_members USING btree (campaign_id);


--
-- Name: campaign_members_contact_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX campaign_members_contact_id_idx ON oryh.campaign_members USING btree (contact_id);


--
-- Name: campaign_members_contact_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX campaign_members_contact_uk ON oryh.campaign_members USING btree (tenant_id, campaign_id, customer_id, contact_id) WHERE (contact_id IS NOT NULL);


--
-- Name: campaign_members_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX campaign_members_customer_id_idx ON oryh.campaign_members USING btree (customer_id);


--
-- Name: campaign_members_customer_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX campaign_members_customer_uk ON oryh.campaign_members USING btree (tenant_id, campaign_id, customer_id) WHERE ((customer_id IS NOT NULL) AND (contact_id IS NULL));


--
-- Name: campaign_members_lead_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX campaign_members_lead_id_idx ON oryh.campaign_members USING btree (lead_id);


--
-- Name: campaign_members_lead_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX campaign_members_lead_uk ON oryh.campaign_members USING btree (tenant_id, campaign_id, lead_id) WHERE (lead_id IS NOT NULL);


--
-- Name: campaign_members_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX campaign_members_tenant_id_idx ON oryh.campaign_members USING btree (tenant_id);


--
-- Name: campaigns_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX campaigns_employee_id_idx ON oryh.campaigns USING btree (employee_id);


--
-- Name: campaigns_parent_campaign_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX campaigns_parent_campaign_id_idx ON oryh.campaigns USING btree (parent_campaign_id);


--
-- Name: campaigns_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX campaigns_tenant_id_idx ON oryh.campaigns USING btree (tenant_id);


--
-- Name: capabilities_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX capabilities_tenant_idx ON oryh.capabilities USING btree (tenant_id);


--
-- Name: communication_events_contact_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX communication_events_contact_id_idx ON oryh.communication_events USING btree (contact_id);


--
-- Name: communication_events_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX communication_events_customer_id_idx ON oryh.communication_events USING btree (customer_id);


--
-- Name: communication_events_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX communication_events_employee_id_idx ON oryh.communication_events USING btree (employee_id);


--
-- Name: communication_events_lead_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX communication_events_lead_id_idx ON oryh.communication_events USING btree (lead_id);


--
-- Name: communication_events_message_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX communication_events_message_uk ON oryh.communication_events USING btree (tenant_id, message_id) WHERE (message_id IS NOT NULL);


--
-- Name: communication_events_opportunity_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX communication_events_opportunity_id_idx ON oryh.communication_events USING btree (opportunity_id);


--
-- Name: communication_events_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX communication_events_tenant_id_idx ON oryh.communication_events USING btree (tenant_id);


--
-- Name: communication_events_thread_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX communication_events_thread_id_idx ON oryh.communication_events USING btree (thread_id);


--
-- Name: contract_documents_attachment_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_documents_attachment_id_idx ON oryh.contract_documents USING btree (attachment_id);


--
-- Name: contract_documents_contract_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_documents_contract_id_idx ON oryh.contract_documents USING btree (contract_id);


--
-- Name: contract_documents_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_documents_tenant_idx ON oryh.contract_documents USING btree (tenant_id);


--
-- Name: contract_items_contract_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_items_contract_id_idx ON oryh.contract_items USING btree (contract_id);


--
-- Name: contract_items_product_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_items_product_id_idx ON oryh.contract_items USING btree (product_id);


--
-- Name: contract_items_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_items_tenant_idx ON oryh.contract_items USING btree (tenant_id);


--
-- Name: contract_terms_contract_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_terms_contract_id_idx ON oryh.contract_terms USING btree (contract_id);


--
-- Name: contract_terms_document_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_terms_document_id_idx ON oryh.contract_terms USING btree (document_id);


--
-- Name: contract_terms_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_terms_tenant_idx ON oryh.contract_terms USING btree (tenant_id);


--
-- Name: contract_terms_term_type_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contract_terms_term_type_idx ON oryh.contract_terms USING btree (term_type);


--
-- Name: contracts_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contracts_customer_id_idx ON oryh.contracts USING btree (customer_id);


--
-- Name: contracts_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contracts_employee_id_idx ON oryh.contracts USING btree (employee_id);


--
-- Name: contracts_parent_contract_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contracts_parent_contract_id_idx ON oryh.contracts USING btree (parent_contract_id);


--
-- Name: contracts_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contracts_tenant_idx ON oryh.contracts USING btree (tenant_id);


--
-- Name: contracts_vendor_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX contracts_vendor_id_idx ON oryh.contracts USING btree (vendor_id);


--
-- Name: cost_centers_parent_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX cost_centers_parent_id_idx ON oryh.cost_centers USING btree (parent_id);


--
-- Name: cost_centers_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX cost_centers_tenant_id_idx ON oryh.cost_centers USING btree (tenant_id);


--
-- Name: customer_contacts_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_contacts_customer_id_idx ON oryh.customer_contacts USING btree (customer_id);


--
-- Name: customer_contacts_phone_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX customer_contacts_phone_uq ON oryh.customer_contacts USING btree (tenant_id, customer_id, phone) WHERE ((phone IS NOT NULL) AND ((status)::text = 'active'::text));


--
-- Name: customer_contacts_primary_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX customer_contacts_primary_uq ON oryh.customer_contacts USING btree (tenant_id, customer_id) WHERE (is_primary AND ((status)::text = 'active'::text));


--
-- Name: customer_contacts_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_contacts_tenant_idx ON oryh.customer_contacts USING btree (tenant_id);


--
-- Name: customer_identities_customer_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_identities_customer_idx ON oryh.customer_identities USING btree (customer_id);


--
-- Name: customer_identities_tenant_card_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_identities_tenant_card_idx ON oryh.customer_identities USING btree (tenant_id, card_no);


--
-- Name: customer_identities_tenant_phone_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_identities_tenant_phone_idx ON oryh.customer_identities USING btree (tenant_id, phone);


--
-- Name: customer_identities_tenant_union_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_identities_tenant_union_idx ON oryh.customer_identities USING btree (tenant_id, union_id);


--
-- Name: customer_identity_links_active_pair_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX customer_identity_links_active_pair_uk ON oryh.customer_identity_links USING btree (tenant_id, LEAST((left_identity_id)::text, (right_identity_id)::text), GREATEST((left_identity_id)::text, (right_identity_id)::text), link_type) WHERE ((status)::text = 'active'::text);


--
-- Name: customer_products_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_products_customer_id_idx ON oryh.customer_products USING btree (customer_id);


--
-- Name: customer_products_product_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_products_product_id_idx ON oryh.customer_products USING btree (product_id);


--
-- Name: customer_products_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_products_tenant_idx ON oryh.customer_products USING btree (tenant_id);


--
-- Name: customer_relations_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_relations_customer_id_idx ON oryh.customer_relations USING btree (customer_id);


--
-- Name: customer_relations_related_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_relations_related_customer_id_idx ON oryh.customer_relations USING btree (related_customer_id);


--
-- Name: customer_relations_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_relations_tenant_id_idx ON oryh.customer_relations USING btree (tenant_id);


--
-- Name: customer_relations_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX customer_relations_uk ON oryh.customer_relations USING btree (customer_id, related_customer_id, relation_type, COALESCE(effective_from, '0001-01-01'::date));


--
-- Name: customer_statement_items_statement_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_statement_items_statement_id_idx ON oryh.customer_statement_items USING btree (statement_id);


--
-- Name: customer_statement_items_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_statement_items_tenant_id_idx ON oryh.customer_statement_items USING btree (tenant_id);


--
-- Name: customer_statements_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_statements_customer_id_idx ON oryh.customer_statements USING btree (customer_id);


--
-- Name: customer_statements_supersedes_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_statements_supersedes_id_idx ON oryh.customer_statements USING btree (supersedes_id);


--
-- Name: customer_statements_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customer_statements_tenant_id_idx ON oryh.customer_statements USING btree (tenant_id);


--
-- Name: customers_geo_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customers_geo_id_idx ON oryh.customers USING btree (geo_id);


--
-- Name: customers_owner_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customers_owner_employee_id_idx ON oryh.customers USING btree (owner_employee_id);


--
-- Name: customers_tax_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customers_tax_id_idx ON oryh.customers USING btree (tenant_id, tax_id);


--
-- Name: customers_tenant_code_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX customers_tenant_code_uq ON oryh.customers USING btree (tenant_id, customer_code) WHERE (customer_code IS NOT NULL);


--
-- Name: customers_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customers_tenant_idx ON oryh.customers USING btree (tenant_id, status, created_at DESC);


--
-- Name: customers_tenant_phone_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customers_tenant_phone_idx ON oryh.customers USING btree (tenant_id, phone);


--
-- Name: customers_territory_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX customers_territory_id_idx ON oryh.customers USING btree (territory_id);


--
-- Name: device_authorizations_user_code_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX device_authorizations_user_code_idx ON oryh.device_authorizations USING btree (user_code);


--
-- Name: document_parties_carrier_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX document_parties_carrier_idx ON oryh.document_parties USING btree (tenant_id, entity_type, entity_id);


--
-- Name: document_parties_contact_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX document_parties_contact_id_idx ON oryh.document_parties USING btree (contact_id);


--
-- Name: document_parties_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX document_parties_customer_id_idx ON oryh.document_parties USING btree (customer_id);


--
-- Name: document_parties_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX document_parties_tenant_id_idx ON oryh.document_parties USING btree (tenant_id);


--
-- Name: employee_leaves_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX employee_leaves_employee_idx ON oryh.employee_leaves USING btree (tenant_id, employee_id, from_date);


--
-- Name: employee_leaves_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX employee_leaves_tenant_idx ON oryh.employee_leaves USING btree (tenant_id);


--
-- Name: employee_leaves_type_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX employee_leaves_type_idx ON oryh.employee_leaves USING btree (tenant_id, leave_type, from_date);


--
-- Name: employees_cost_center_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX employees_cost_center_id_idx ON oryh.employees USING btree (cost_center_id);


--
-- Name: employees_tenant_employee_code_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX employees_tenant_employee_code_uk ON oryh.employees USING btree (tenant_id, employee_code) WHERE (employee_code IS NOT NULL);


--
-- Name: enterprise_pilot_applications_domain_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX enterprise_pilot_applications_domain_idx ON oryh.enterprise_pilot_applications USING btree (email_domain);


--
-- Name: enterprise_pilot_applications_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX enterprise_pilot_applications_status_idx ON oryh.enterprise_pilot_applications USING btree (status);


--
-- Name: event_participants_contact_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX event_participants_contact_id_idx ON oryh.event_participants USING btree (contact_id);


--
-- Name: event_participants_contact_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX event_participants_contact_uk ON oryh.event_participants USING btree (tenant_id, event_id, contact_id) WHERE (contact_id IS NOT NULL);


--
-- Name: event_participants_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX event_participants_employee_id_idx ON oryh.event_participants USING btree (employee_id);


--
-- Name: event_participants_employee_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX event_participants_employee_uk ON oryh.event_participants USING btree (tenant_id, event_id, employee_id) WHERE (employee_id IS NOT NULL);


--
-- Name: event_participants_event_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX event_participants_event_id_idx ON oryh.event_participants USING btree (event_id);


--
-- Name: event_participants_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX event_participants_tenant_id_idx ON oryh.event_participants USING btree (tenant_id);


--
-- Name: events_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX events_customer_id_idx ON oryh.events USING btree (customer_id);


--
-- Name: events_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX events_employee_id_idx ON oryh.events USING btree (employee_id);


--
-- Name: events_lead_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX events_lead_id_idx ON oryh.events USING btree (lead_id);


--
-- Name: events_opportunity_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX events_opportunity_id_idx ON oryh.events USING btree (opportunity_id);


--
-- Name: events_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX events_tenant_id_idx ON oryh.events USING btree (tenant_id);


--
-- Name: exchange_rates_lookup_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX exchange_rates_lookup_idx ON oryh.exchange_rates USING btree (tenant_id, from_currency, to_currency, rate_type, rate_date);


--
-- Name: exchange_rates_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX exchange_rates_tenant_id_idx ON oryh.exchange_rates USING btree (tenant_id);


--
-- Name: expense_claims_cost_center_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX expense_claims_cost_center_id_idx ON oryh.expense_claims USING btree (cost_center_id);


--
-- Name: expense_claims_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX expense_claims_employee_idx ON oryh.expense_claims USING btree (employee_id);


--
-- Name: expense_claims_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX expense_claims_tenant_status_idx ON oryh.expense_claims USING btree (tenant_id, status, created_at DESC);


--
-- Name: expense_items_budget_line_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX expense_items_budget_line_id_idx ON oryh.expense_items USING btree (budget_line_id);


--
-- Name: expense_items_claim_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX expense_items_claim_idx ON oryh.expense_items USING btree (claim_id);


--
-- Name: expense_items_tenant_invoice_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX expense_items_tenant_invoice_idx ON oryh.expense_items USING btree (tenant_id, invoice_number) WHERE (invoice_number IS NOT NULL);


--
-- Name: external_document_links_entity_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX external_document_links_entity_idx ON oryh.external_document_links USING btree (tenant_id, entity_type, entity_id);


--
-- Name: external_document_links_no_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX external_document_links_no_idx ON oryh.external_document_links USING btree (tenant_id, source, external_no);


--
-- Name: external_document_links_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX external_document_links_tenant_idx ON oryh.external_document_links USING btree (tenant_id);


--
-- Name: external_product_maps_external_name_norm_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX external_product_maps_external_name_norm_idx ON oryh.external_product_maps USING btree (external_name_norm);


--
-- Name: external_product_maps_open_name_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX external_product_maps_open_name_uq ON oryh.external_product_maps USING btree (tenant_id, source, external_name_norm, external_sku_id, product_id) WHERE (((status)::text = 'active'::text) AND (effective_to IS NULL) AND ((external_product_id)::text = ''::text));


--
-- Name: external_product_maps_open_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX external_product_maps_open_uq ON oryh.external_product_maps USING btree (tenant_id, source, external_product_id, external_sku_id, product_id) WHERE (((status)::text = 'active'::text) AND (effective_to IS NULL) AND ((external_product_id)::text <> ''::text));


--
-- Name: external_product_maps_product_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX external_product_maps_product_idx ON oryh.external_product_maps USING btree (product_id);


--
-- Name: external_product_maps_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX external_product_maps_tenant_idx ON oryh.external_product_maps USING btree (tenant_id);


--
-- Name: facilities_tenant_code_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX facilities_tenant_code_uq ON oryh.facilities USING btree (tenant_id, facility_code) WHERE (facility_code IS NOT NULL);


--
-- Name: facilities_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX facilities_tenant_idx ON oryh.facilities USING btree (tenant_id);


--
-- Name: facilities_tenant_name_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX facilities_tenant_name_uq ON oryh.facilities USING btree (tenant_id, name) WHERE ((status)::text = 'active'::text);


--
-- Name: fin_account_trans_account_date_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX fin_account_trans_account_date_idx ON oryh.fin_account_transactions USING btree (tenant_id, fin_account_id, trans_date);


--
-- Name: fin_account_trans_reference_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX fin_account_trans_reference_uq ON oryh.fin_account_transactions USING btree (tenant_id, fin_account_id, reference_no) WHERE (reference_no IS NOT NULL);


--
-- Name: fin_account_transactions_fin_account_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX fin_account_transactions_fin_account_id_idx ON oryh.fin_account_transactions USING btree (fin_account_id);


--
-- Name: fin_account_transactions_payment_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX fin_account_transactions_payment_id_idx ON oryh.fin_account_transactions USING btree (payment_id);


--
-- Name: fin_account_transactions_payment_reference_no_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX fin_account_transactions_payment_reference_no_idx ON oryh.fin_account_transactions USING btree (payment_reference_no);


--
-- Name: fin_account_transactions_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX fin_account_transactions_tenant_idx ON oryh.fin_account_transactions USING btree (tenant_id);


--
-- Name: fin_accounts_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX fin_accounts_tenant_idx ON oryh.fin_accounts USING btree (tenant_id);


--
-- Name: flow_runs_open_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX flow_runs_open_idx ON oryh.flow_runs USING btree (tenant_id, entity_type) WHERE ((status)::text = 'running'::text);


--
-- Name: flow_runs_subscription_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX flow_runs_subscription_idx ON oryh.flow_runs USING btree (subscription_id);


--
-- Name: flow_runs_tenant_started_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX flow_runs_tenant_started_idx ON oryh.flow_runs USING btree (tenant_id, started_at DESC);


--
-- Name: flow_subscriptions_parked_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX flow_subscriptions_parked_idx ON oryh.flow_subscriptions USING btree (tenant_id, entity_type) WHERE (parked_at IS NOT NULL);


--
-- Name: flow_subscriptions_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX flow_subscriptions_tenant_idx ON oryh.flow_subscriptions USING btree (tenant_id);


--
-- Name: geos_parent_geo_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX geos_parent_geo_id_idx ON oryh.geos USING btree (parent_geo_id);


--
-- Name: geos_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX geos_tenant_id_idx ON oryh.geos USING btree (tenant_id);


--
-- Name: inventory_item_details_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX inventory_item_details_item_idx ON oryh.inventory_item_details USING btree (inventory_item_id);


--
-- Name: inventory_item_details_source_effect_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX inventory_item_details_source_effect_uq ON oryh.inventory_item_details USING btree (tenant_id, entity_type, entity_id, reason) WHERE ((entity_type)::text = 'shipment_item'::text);


--
-- Name: inventory_item_details_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX inventory_item_details_tenant_idx ON oryh.inventory_item_details USING btree (tenant_id);


--
-- Name: inventory_item_details_transfer_effect_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX inventory_item_details_transfer_effect_uq ON oryh.inventory_item_details USING btree (tenant_id, entity_id, inventory_item_id, ((quantity_on_hand_diff > (0)::numeric))) WHERE ((entity_type)::text = 'stock_transfer_item'::text);


--
-- Name: inventory_items_facility_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX inventory_items_facility_id_idx ON oryh.inventory_items USING btree (facility_id);


--
-- Name: inventory_items_product_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX inventory_items_product_idx ON oryh.inventory_items USING btree (product_id);


--
-- Name: inventory_items_product_tuple_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX inventory_items_product_tuple_uq ON oryh.inventory_items USING btree (tenant_id, product_id, facility, lot_id) WHERE (sku_id IS NULL);


--
-- Name: inventory_items_sku_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX inventory_items_sku_idx ON oryh.inventory_items USING btree (sku_id);


--
-- Name: inventory_items_sku_tuple_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX inventory_items_sku_tuple_uq ON oryh.inventory_items USING btree (tenant_id, sku_id, facility, lot_id) WHERE (sku_id IS NOT NULL);


--
-- Name: inventory_items_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX inventory_items_tenant_idx ON oryh.inventory_items USING btree (tenant_id);


--
-- Name: invoice_items_billing_account_entry_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_items_billing_account_entry_id_idx ON oryh.invoice_items USING btree (billing_account_entry_id);


--
-- Name: invoice_items_budget_line_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_items_budget_line_id_idx ON oryh.invoice_items USING btree (budget_line_id);


--
-- Name: invoice_items_expense_item_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX invoice_items_expense_item_uk ON oryh.invoice_items USING btree (tenant_id, expense_item_id) WHERE ((expense_item_id IS NOT NULL) AND (deleted_at IS NULL));


--
-- Name: invoice_items_invoice_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_items_invoice_idx ON oryh.invoice_items USING btree (invoice_id);


--
-- Name: invoice_items_original_invoice_item_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_items_original_invoice_item_id_idx ON oryh.invoice_items USING btree (original_invoice_item_id);


--
-- Name: invoice_items_pay_history_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_items_pay_history_idx ON oryh.invoice_items USING btree (pay_history_id);


--
-- Name: invoice_items_purchase_order_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_items_purchase_order_item_idx ON oryh.invoice_items USING btree (purchase_order_item_id);


--
-- Name: invoice_items_sales_order_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_items_sales_order_item_idx ON oryh.invoice_items USING btree (sales_order_item_id);


--
-- Name: invoice_items_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_items_tenant_idx ON oryh.invoice_items USING btree (tenant_id);


--
-- Name: invoice_offsets_credit_note_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_offsets_credit_note_id_idx ON oryh.invoice_offsets USING btree (credit_note_id);


--
-- Name: invoice_offsets_invoice_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_offsets_invoice_id_idx ON oryh.invoice_offsets USING btree (invoice_id);


--
-- Name: invoice_offsets_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoice_offsets_tenant_id_idx ON oryh.invoice_offsets USING btree (tenant_id);


--
-- Name: invoices_billing_account_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_billing_account_idx ON oryh.invoices USING btree (billing_account_id);


--
-- Name: invoices_contract_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_contract_id_idx ON oryh.invoices USING btree (contract_id);


--
-- Name: invoices_cost_center_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_cost_center_id_idx ON oryh.invoices USING btree (cost_center_id);


--
-- Name: invoices_customer_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_customer_idx ON oryh.invoices USING btree (customer_id);


--
-- Name: invoices_direction_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_direction_status_idx ON oryh.invoices USING btree (tenant_id, direction, status);


--
-- Name: invoices_due_date_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_due_date_idx ON oryh.invoices USING btree (tenant_id, due_date);


--
-- Name: invoices_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_employee_idx ON oryh.invoices USING btree (employee_id);


--
-- Name: invoices_original_invoice_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_original_invoice_id_idx ON oryh.invoices USING btree (original_invoice_id);


--
-- Name: invoices_payee_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_payee_employee_idx ON oryh.invoices USING btree (payee_employee_id);


--
-- Name: invoices_payroll_period_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX invoices_payroll_period_uk ON oryh.invoices USING btree (tenant_id, payee_employee_id, period_start) WHERE (((direction)::text = 'payroll'::text) AND (deleted_at IS NULL));


--
-- Name: invoices_purchase_order_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_purchase_order_idx ON oryh.invoices USING btree (purchase_order_id);


--
-- Name: invoices_sales_order_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_sales_order_idx ON oryh.invoices USING btree (sales_order_id);


--
-- Name: invoices_tax_invoice_number_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_tax_invoice_number_idx ON oryh.invoices USING btree (tenant_id, tax_invoice_number);


--
-- Name: invoices_tenant_direction_status_created_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_tenant_direction_status_created_idx ON oryh.invoices USING btree (tenant_id, direction, status, created_at DESC);


--
-- Name: invoices_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_tenant_idx ON oryh.invoices USING btree (tenant_id);


--
-- Name: invoices_vendor_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX invoices_vendor_idx ON oryh.invoices USING btree (vendor_id);


--
-- Name: ix_contracts_opportunity_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_contracts_opportunity_id ON oryh.contracts USING btree (opportunity_id);


--
-- Name: ix_idempotency_records_created_at; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_idempotency_records_created_at ON oryh.idempotency_records USING btree (created_at);


--
-- Name: ix_inventory_item_details_purchase_order_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_inventory_item_details_purchase_order_id ON oryh.inventory_item_details USING btree (purchase_order_id);


--
-- Name: ix_inventory_item_details_sales_order_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_inventory_item_details_sales_order_id ON oryh.inventory_item_details USING btree (sales_order_id);


--
-- Name: ix_invoice_items_expense_item_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_invoice_items_expense_item_id ON oryh.invoice_items USING btree (expense_item_id);


--
-- Name: ix_invoices_expense_claim_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_invoices_expense_claim_id ON oryh.invoices USING btree (expense_claim_id);


--
-- Name: ix_leads_referrer_contact_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_leads_referrer_contact_id ON oryh.leads USING btree (referrer_contact_id);


--
-- Name: ix_leads_referrer_customer_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_leads_referrer_customer_id ON oryh.leads USING btree (referrer_customer_id);


--
-- Name: ix_projects_contract_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_projects_contract_id ON oryh.projects USING btree (contract_id);


--
-- Name: ix_projects_customer_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_projects_customer_id ON oryh.projects USING btree (customer_id);


--
-- Name: ix_projects_opportunity_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_projects_opportunity_id ON oryh.projects USING btree (opportunity_id);


--
-- Name: ix_projects_owner_employee_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_projects_owner_employee_id ON oryh.projects USING btree (owner_employee_id);


--
-- Name: ix_purchase_orders_billing_account_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_purchase_orders_billing_account_id ON oryh.purchase_orders USING btree (billing_account_id);


--
-- Name: ix_sales_order_items_price_rule_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_sales_order_items_price_rule_id ON oryh.sales_order_items USING btree (price_rule_id);


--
-- Name: ix_sales_orders_billing_account_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_sales_orders_billing_account_id ON oryh.sales_orders USING btree (billing_account_id);


--
-- Name: ix_sales_quotation_items_price_rule_id; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ix_sales_quotation_items_price_rule_id ON oryh.sales_quotation_items USING btree (price_rule_id);


--
-- Name: journal_entries_posting_date_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_entries_posting_date_idx ON oryh.journal_entries USING btree (posting_date);


--
-- Name: journal_entries_reversal_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX journal_entries_reversal_uk ON oryh.journal_entries USING btree (tenant_id, reverses_entry_id) WHERE ((reverses_entry_id IS NOT NULL) AND (deleted_at IS NULL));


--
-- Name: journal_entries_reverses_entry_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_entries_reverses_entry_id_idx ON oryh.journal_entries USING btree (reverses_entry_id);


--
-- Name: journal_entries_source_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_entries_source_idx ON oryh.journal_entries USING btree (source_type, source_id);


--
-- Name: journal_entries_source_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX journal_entries_source_uk ON oryh.journal_entries USING btree (tenant_id, source_type, source_id, COALESCE(source_event, ''::character varying)) WHERE (((status)::text = 'posted'::text) AND (reversed_at IS NULL) AND (source_type IS NOT NULL));


--
-- Name: journal_entries_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_entries_tenant_id_idx ON oryh.journal_entries USING btree (tenant_id);


--
-- Name: journal_lines_cost_center_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_cost_center_id_idx ON oryh.journal_lines USING btree (cost_center_id);


--
-- Name: journal_lines_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_customer_id_idx ON oryh.journal_lines USING btree (customer_id);


--
-- Name: journal_lines_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_employee_id_idx ON oryh.journal_lines USING btree (employee_id);


--
-- Name: journal_lines_entry_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_entry_id_idx ON oryh.journal_lines USING btree (entry_id);


--
-- Name: journal_lines_exchange_rate_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_exchange_rate_id_idx ON oryh.journal_lines USING btree (exchange_rate_id);


--
-- Name: journal_lines_ledger_account_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_ledger_account_id_idx ON oryh.journal_lines USING btree (ledger_account_id);


--
-- Name: journal_lines_project_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_project_id_idx ON oryh.journal_lines USING btree (project_id);


--
-- Name: journal_lines_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_tenant_id_idx ON oryh.journal_lines USING btree (tenant_id);


--
-- Name: journal_lines_vendor_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX journal_lines_vendor_id_idx ON oryh.journal_lines USING btree (vendor_id);


--
-- Name: leads_campaign_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX leads_campaign_id_idx ON oryh.leads USING btree (campaign_id);


--
-- Name: leads_converted_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX leads_converted_customer_id_idx ON oryh.leads USING btree (converted_customer_id);


--
-- Name: leads_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX leads_employee_id_idx ON oryh.leads USING btree (employee_id);


--
-- Name: leads_geo_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX leads_geo_id_idx ON oryh.leads USING btree (geo_id);


--
-- Name: leads_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX leads_tenant_id_idx ON oryh.leads USING btree (tenant_id);


--
-- Name: leads_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX leads_tenant_status_idx ON oryh.leads USING btree (tenant_id, status, created_at DESC);


--
-- Name: ledger_accounts_parent_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ledger_accounts_parent_id_idx ON oryh.ledger_accounts USING btree (parent_id);


--
-- Name: ledger_accounts_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ledger_accounts_tenant_id_idx ON oryh.ledger_accounts USING btree (tenant_id);


--
-- Name: ledger_waivers_live_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX ledger_waivers_live_uk ON oryh.ledger_waivers USING btree (tenant_id, source_type, source_id, COALESCE(source_event, ''::character varying)) WHERE (revoked_at IS NULL);


--
-- Name: ledger_waivers_source_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ledger_waivers_source_idx ON oryh.ledger_waivers USING btree (source_type, source_id);


--
-- Name: ledger_waivers_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX ledger_waivers_tenant_id_idx ON oryh.ledger_waivers USING btree (tenant_id);


--
-- Name: object_type_definitions_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX object_type_definitions_tenant_idx ON oryh.object_type_definitions USING btree (tenant_id, status);


--
-- Name: opportunities_campaign_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunities_campaign_id_idx ON oryh.opportunities USING btree (campaign_id);


--
-- Name: opportunities_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunities_customer_id_idx ON oryh.opportunities USING btree (customer_id);


--
-- Name: opportunities_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunities_employee_id_idx ON oryh.opportunities USING btree (employee_id);


--
-- Name: opportunities_lead_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunities_lead_id_idx ON oryh.opportunities USING btree (lead_id);


--
-- Name: opportunities_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunities_tenant_id_idx ON oryh.opportunities USING btree (tenant_id);


--
-- Name: opportunities_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunities_tenant_status_idx ON oryh.opportunities USING btree (tenant_id, status, created_at DESC);


--
-- Name: opportunity_contacts_contact_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunity_contacts_contact_id_idx ON oryh.opportunity_contacts USING btree (contact_id);


--
-- Name: opportunity_contacts_opportunity_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunity_contacts_opportunity_id_idx ON oryh.opportunity_contacts USING btree (opportunity_id);


--
-- Name: opportunity_contacts_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunity_contacts_tenant_id_idx ON oryh.opportunity_contacts USING btree (tenant_id);


--
-- Name: opportunity_items_opportunity_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunity_items_opportunity_id_idx ON oryh.opportunity_items USING btree (opportunity_id);


--
-- Name: opportunity_items_product_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunity_items_product_id_idx ON oryh.opportunity_items USING btree (product_id);


--
-- Name: opportunity_items_sku_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunity_items_sku_id_idx ON oryh.opportunity_items USING btree (sku_id);


--
-- Name: opportunity_items_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX opportunity_items_tenant_id_idx ON oryh.opportunity_items USING btree (tenant_id);


--
-- Name: pay_histories_component_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX pay_histories_component_idx ON oryh.pay_histories USING btree (component);


--
-- Name: pay_histories_employee_from_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX pay_histories_employee_from_idx ON oryh.pay_histories USING btree (tenant_id, employee_id, component, effective_from);


--
-- Name: pay_histories_employee_from_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX pay_histories_employee_from_uk ON oryh.pay_histories USING btree (tenant_id, employee_id, component, effective_from);


--
-- Name: pay_histories_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX pay_histories_employee_idx ON oryh.pay_histories USING btree (employee_id);


--
-- Name: pay_histories_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX pay_histories_tenant_idx ON oryh.pay_histories USING btree (tenant_id);


--
-- Name: payment_applications_billing_account_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_billing_account_idx ON oryh.payment_applications USING btree (billing_account_id);


--
-- Name: payment_applications_exchange_rate_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_exchange_rate_id_idx ON oryh.payment_applications USING btree (exchange_rate_id);


--
-- Name: payment_applications_expense_claim_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_expense_claim_idx ON oryh.payment_applications USING btree (expense_claim_id);


--
-- Name: payment_applications_idempotency_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX payment_applications_idempotency_uk ON oryh.payment_applications USING btree (tenant_id, payment_id, idempotency_key, idempotency_seq) WHERE (idempotency_key IS NOT NULL);


--
-- Name: payment_applications_invoice_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_invoice_idx ON oryh.payment_applications USING btree (invoice_id);


--
-- Name: payment_applications_invoice_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_invoice_item_idx ON oryh.payment_applications USING btree (invoice_item_id);


--
-- Name: payment_applications_payment_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_payment_idx ON oryh.payment_applications USING btree (payment_id);


--
-- Name: payment_applications_sales_order_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_sales_order_id_idx ON oryh.payment_applications USING btree (sales_order_id);


--
-- Name: payment_applications_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_tenant_idx ON oryh.payment_applications USING btree (tenant_id);


--
-- Name: payment_applications_to_payment_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payment_applications_to_payment_idx ON oryh.payment_applications USING btree (to_payment_id);


--
-- Name: payments_contract_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_contract_id_idx ON oryh.payments USING btree (contract_id);


--
-- Name: payments_customer_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_customer_idx ON oryh.payments USING btree (customer_id);


--
-- Name: payments_direction_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_direction_status_idx ON oryh.payments USING btree (tenant_id, direction, status);


--
-- Name: payments_payee_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_payee_employee_idx ON oryh.payments USING btree (payee_employee_id);


--
-- Name: payments_payment_date_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_payment_date_idx ON oryh.payments USING btree (tenant_id, payment_date);


--
-- Name: payments_reference_no_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_reference_no_idx ON oryh.payments USING btree (tenant_id, reference_no);


--
-- Name: payments_tenant_direction_status_created_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_tenant_direction_status_created_idx ON oryh.payments USING btree (tenant_id, direction, status, created_at DESC);


--
-- Name: payments_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_tenant_idx ON oryh.payments USING btree (tenant_id);


--
-- Name: payments_vendor_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX payments_vendor_idx ON oryh.payments USING btree (vendor_id);


--
-- Name: pending_registrations_active_domain_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX pending_registrations_active_domain_uk ON oryh.pending_registrations USING btree (email_domain) WHERE ((status)::text = ANY ((ARRAY['pending_email'::character varying, 'pending_review'::character varying])::text[]));


--
-- Name: pending_registrations_active_email_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX pending_registrations_active_email_uk ON oryh.pending_registrations USING btree (email) WHERE ((status)::text = ANY ((ARRAY['pending_email'::character varying, 'pending_review'::character varying])::text[]));


--
-- Name: pending_registrations_domain_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX pending_registrations_domain_idx ON oryh.pending_registrations USING btree (email_domain);


--
-- Name: pending_registrations_email_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX pending_registrations_email_idx ON oryh.pending_registrations USING btree (email);


--
-- Name: picklist_items_inventory_item_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX picklist_items_inventory_item_id_idx ON oryh.picklist_items USING btree (inventory_item_id);


--
-- Name: picklist_items_picklist_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX picklist_items_picklist_id_idx ON oryh.picklist_items USING btree (picklist_id);


--
-- Name: picklist_items_product_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX picklist_items_product_id_idx ON oryh.picklist_items USING btree (product_id);


--
-- Name: picklist_items_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX picklist_items_tenant_idx ON oryh.picklist_items USING btree (tenant_id);


--
-- Name: picklists_facility_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX picklists_facility_id_idx ON oryh.picklists USING btree (facility_id);


--
-- Name: picklists_sales_order_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX picklists_sales_order_id_idx ON oryh.picklists USING btree (sales_order_id);


--
-- Name: picklists_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX picklists_tenant_idx ON oryh.picklists USING btree (tenant_id);


--
-- Name: platform_sessions_admin_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX platform_sessions_admin_idx ON oryh.platform_sessions USING btree (platform_admin_id);


--
-- Name: policies_attachment_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX policies_attachment_idx ON oryh.business_rules USING btree (attachment_id);


--
-- Name: policies_category_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX policies_category_idx ON oryh.business_rules USING btree (tenant_id, category, status);


--
-- Name: policies_code_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX policies_code_idx ON oryh.business_rules USING btree (tenant_id, code, version);


--
-- Name: policies_current_version_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX policies_current_version_uk ON oryh.business_rules USING btree (tenant_id, code) WHERE (((status)::text = 'published'::text) AND (deleted_at IS NULL));


--
-- Name: policies_owner_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX policies_owner_idx ON oryh.business_rules USING btree (owner_employee_id);


--
-- Name: policies_supersedes_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX policies_supersedes_idx ON oryh.business_rules USING btree (supersedes_id);


--
-- Name: policies_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX policies_tenant_idx ON oryh.business_rules USING btree (tenant_id);


--
-- Name: price_rules_customer_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX price_rules_customer_id_idx ON oryh.price_rules USING btree (customer_id);


--
-- Name: price_rules_product_category_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX price_rules_product_category_id_idx ON oryh.price_rules USING btree (product_category_id);


--
-- Name: price_rules_product_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX price_rules_product_id_idx ON oryh.price_rules USING btree (product_id);


--
-- Name: price_rules_sales_channel_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX price_rules_sales_channel_id_idx ON oryh.price_rules USING btree (sales_channel_id);


--
-- Name: price_rules_sku_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX price_rules_sku_id_idx ON oryh.price_rules USING btree (sku_id);


--
-- Name: price_rules_store_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX price_rules_store_id_idx ON oryh.price_rules USING btree (store_id);


--
-- Name: price_rules_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX price_rules_tenant_id_idx ON oryh.price_rules USING btree (tenant_id);


--
-- Name: product_categories_child_name_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX product_categories_child_name_uq ON oryh.product_categories USING btree (tenant_id, parent_id, name) WHERE ((parent_id IS NOT NULL) AND ((status)::text = 'active'::text));


--
-- Name: product_categories_parent_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_categories_parent_id_idx ON oryh.product_categories USING btree (parent_id);


--
-- Name: product_categories_root_name_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX product_categories_root_name_uq ON oryh.product_categories USING btree (tenant_id, name) WHERE ((parent_id IS NULL) AND ((status)::text = 'active'::text));


--
-- Name: product_categories_tenant_code_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX product_categories_tenant_code_uq ON oryh.product_categories USING btree (tenant_id, category_code) WHERE (category_code IS NOT NULL);


--
-- Name: product_categories_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_categories_tenant_idx ON oryh.product_categories USING btree (tenant_id);


--
-- Name: product_classifications_tenant_axis_val_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_classifications_tenant_axis_val_idx ON oryh.product_classifications USING btree (tenant_id, axis, value);


--
-- Name: product_images_attachment_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_images_attachment_id_idx ON oryh.product_images USING btree (attachment_id);


--
-- Name: product_images_color_primary_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX product_images_color_primary_uq ON oryh.product_images USING btree (tenant_id, product_id, color_code) WHERE (is_primary AND (color_code IS NOT NULL) AND (sku_id IS NULL));


--
-- Name: product_images_primary_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX product_images_primary_uq ON oryh.product_images USING btree (tenant_id, product_id) WHERE (is_primary AND (color_code IS NULL) AND (sku_id IS NULL));


--
-- Name: product_images_product_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_images_product_id_idx ON oryh.product_images USING btree (product_id);


--
-- Name: product_images_sku_primary_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX product_images_sku_primary_uq ON oryh.product_images USING btree (tenant_id, sku_id) WHERE (is_primary AND (sku_id IS NOT NULL));


--
-- Name: product_images_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_images_tenant_id_idx ON oryh.product_images USING btree (tenant_id);


--
-- Name: product_prices_active_product_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX product_prices_active_product_uq ON oryh.product_prices USING btree (tenant_id, product_id, price_type, currency) WHERE ((status = 'active'::text) AND (effective_to IS NULL) AND (sku_id IS NULL));


--
-- Name: product_prices_active_sku_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX product_prices_active_sku_uq ON oryh.product_prices USING btree (tenant_id, sku_id, price_type, currency) WHERE ((status = 'active'::text) AND (effective_to IS NULL) AND (sku_id IS NOT NULL));


--
-- Name: product_prices_product_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_prices_product_idx ON oryh.product_prices USING btree (product_id);


--
-- Name: product_prices_sku_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_prices_sku_idx ON oryh.product_prices USING btree (sku_id);


--
-- Name: product_prices_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_prices_tenant_idx ON oryh.product_prices USING btree (tenant_id);


--
-- Name: product_skus_product_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_skus_product_idx ON oryh.product_skus USING btree (product_id, status);


--
-- Name: product_skus_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_skus_tenant_idx ON oryh.product_skus USING btree (tenant_id);


--
-- Name: product_skus_tenant_sku_code_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX product_skus_tenant_sku_code_idx ON oryh.product_skus USING btree (tenant_id, sku_code);


--
-- Name: products_brand_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX products_brand_idx ON oryh.products USING btree (brand);


--
-- Name: products_category_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX products_category_id_idx ON oryh.products USING btree (category_id);


--
-- Name: products_season_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX products_season_idx ON oryh.products USING btree (season);


--
-- Name: products_series_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX products_series_idx ON oryh.products USING btree (series);


--
-- Name: products_tenant_code_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX products_tenant_code_uq ON oryh.products USING btree (tenant_id, product_code) WHERE (product_code IS NOT NULL);


--
-- Name: products_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX products_tenant_idx ON oryh.products USING btree (tenant_id, status, created_at DESC);


--
-- Name: project_baselines_project_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_baselines_project_id_idx ON oryh.project_baselines USING btree (project_id);


--
-- Name: project_baselines_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_baselines_tenant_id_idx ON oryh.project_baselines USING btree (tenant_id);


--
-- Name: project_issues_owner_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_issues_owner_employee_id_idx ON oryh.project_issues USING btree (owner_employee_id);


--
-- Name: project_issues_project_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_issues_project_id_idx ON oryh.project_issues USING btree (project_id);


--
-- Name: project_issues_raised_by_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_issues_raised_by_employee_id_idx ON oryh.project_issues USING btree (raised_by_employee_id);


--
-- Name: project_issues_task_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_issues_task_id_idx ON oryh.project_issues USING btree (task_id);


--
-- Name: project_issues_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_issues_tenant_id_idx ON oryh.project_issues USING btree (tenant_id);


--
-- Name: project_milestones_contract_term_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_milestones_contract_term_id_idx ON oryh.project_milestones USING btree (contract_term_id);


--
-- Name: project_milestones_invoice_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_milestones_invoice_id_idx ON oryh.project_milestones USING btree (invoice_id);


--
-- Name: project_milestones_project_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_milestones_project_id_idx ON oryh.project_milestones USING btree (project_id);


--
-- Name: project_milestones_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_milestones_tenant_id_idx ON oryh.project_milestones USING btree (tenant_id);


--
-- Name: project_reports_project_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_reports_project_id_idx ON oryh.project_reports USING btree (project_id);


--
-- Name: project_reports_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_reports_tenant_id_idx ON oryh.project_reports USING btree (tenant_id);


--
-- Name: project_task_dependencies_predecessor_task_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_task_dependencies_predecessor_task_id_idx ON oryh.project_task_dependencies USING btree (predecessor_task_id);


--
-- Name: project_task_dependencies_successor_task_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_task_dependencies_successor_task_id_idx ON oryh.project_task_dependencies USING btree (successor_task_id);


--
-- Name: project_task_dependencies_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_task_dependencies_tenant_id_idx ON oryh.project_task_dependencies USING btree (tenant_id);


--
-- Name: project_tasks_assignee_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_tasks_assignee_employee_id_idx ON oryh.project_tasks USING btree (assignee_employee_id);


--
-- Name: project_tasks_code_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX project_tasks_code_uk ON oryh.project_tasks USING btree (tenant_id, project_id, task_code) WHERE (task_code IS NOT NULL);


--
-- Name: project_tasks_parent_task_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_tasks_parent_task_id_idx ON oryh.project_tasks USING btree (parent_task_id);


--
-- Name: project_tasks_project_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_tasks_project_id_idx ON oryh.project_tasks USING btree (project_id);


--
-- Name: project_tasks_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX project_tasks_tenant_id_idx ON oryh.project_tasks USING btree (tenant_id);


--
-- Name: projects_tenant_opportunity_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX projects_tenant_opportunity_uk ON oryh.projects USING btree (tenant_id, opportunity_id) WHERE (opportunity_id IS NOT NULL);


--
-- Name: projects_tenant_project_code_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX projects_tenant_project_code_uk ON oryh.projects USING btree (tenant_id, project_code) WHERE (project_code IS NOT NULL);


--
-- Name: purchase_order_adjustments_po_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_order_adjustments_po_idx ON oryh.purchase_order_adjustments USING btree (po_id);


--
-- Name: purchase_order_adjustments_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_order_adjustments_tenant_idx ON oryh.purchase_order_adjustments USING btree (tenant_id);


--
-- Name: purchase_order_items_budget_line_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_order_items_budget_line_id_idx ON oryh.purchase_order_items USING btree (budget_line_id);


--
-- Name: purchase_order_items_po_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_order_items_po_idx ON oryh.purchase_order_items USING btree (po_id);


--
-- Name: purchase_order_items_request_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_order_items_request_item_idx ON oryh.purchase_order_items USING btree (purchase_request_item_id);


--
-- Name: purchase_order_items_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_order_items_tenant_idx ON oryh.purchase_order_items USING btree (tenant_id);


--
-- Name: purchase_orders_contract_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_orders_contract_id_idx ON oryh.purchase_orders USING btree (contract_id);


--
-- Name: purchase_orders_cost_center_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_orders_cost_center_id_idx ON oryh.purchase_orders USING btree (cost_center_id);


--
-- Name: purchase_orders_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_orders_employee_idx ON oryh.purchase_orders USING btree (employee_id);


--
-- Name: purchase_orders_original_order_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_orders_original_order_idx ON oryh.purchase_orders USING btree (original_order_id);


--
-- Name: purchase_orders_project_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_orders_project_id_idx ON oryh.purchase_orders USING btree (project_id);


--
-- Name: purchase_orders_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_orders_tenant_idx ON oryh.purchase_orders USING btree (tenant_id);


--
-- Name: purchase_orders_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_orders_tenant_status_idx ON oryh.purchase_orders USING btree (tenant_id, status, created_at DESC);


--
-- Name: purchase_orders_vendor_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_orders_vendor_idx ON oryh.purchase_orders USING btree (vendor_id);


--
-- Name: purchase_request_items_budget_line_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_request_items_budget_line_id_idx ON oryh.purchase_request_items USING btree (budget_line_id);


--
-- Name: purchase_request_items_request_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_request_items_request_idx ON oryh.purchase_request_items USING btree (request_id);


--
-- Name: purchase_request_items_sales_order_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_request_items_sales_order_item_idx ON oryh.purchase_request_items USING btree (sales_order_item_id);


--
-- Name: purchase_requests_cost_center_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_requests_cost_center_id_idx ON oryh.purchase_requests USING btree (cost_center_id);


--
-- Name: purchase_requests_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_requests_employee_idx ON oryh.purchase_requests USING btree (employee_id);


--
-- Name: purchase_requests_project_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_requests_project_id_idx ON oryh.purchase_requests USING btree (project_id);


--
-- Name: purchase_requests_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX purchase_requests_tenant_status_idx ON oryh.purchase_requests USING btree (tenant_id, status, created_at DESC);


--
-- Name: resource_bookings_tenant_booked_by_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX resource_bookings_tenant_booked_by_idx ON oryh.resource_bookings USING btree (tenant_id, booked_by_employee_id, start_at DESC);


--
-- Name: resource_bookings_tenant_resource_time_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX resource_bookings_tenant_resource_time_idx ON oryh.resource_bookings USING btree (tenant_id, resource_id, start_at, end_at) WHERE (cancelled_at IS NULL);


--
-- Name: resources_tenant_code_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX resources_tenant_code_uk ON oryh.resources USING btree (tenant_id, code) WHERE (code IS NOT NULL);


--
-- Name: resources_tenant_type_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX resources_tenant_type_status_idx ON oryh.resources USING btree (tenant_id, resource_type, status, created_at DESC);


--
-- Name: roles_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX roles_tenant_idx ON oryh.roles USING btree (tenant_id);


--
-- Name: sales_channels_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_channels_tenant_idx ON oryh.sales_channels USING btree (tenant_id);


--
-- Name: sales_channels_tenant_name_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX sales_channels_tenant_name_uq ON oryh.sales_channels USING btree (tenant_id, name) WHERE ((status)::text = 'active'::text);


--
-- Name: sales_order_adjustments_billing_account_entry_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_adjustments_billing_account_entry_id_idx ON oryh.sales_order_adjustments USING btree (billing_account_entry_id);


--
-- Name: sales_order_adjustments_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_adjustments_item_idx ON oryh.sales_order_adjustments USING btree (order_item_id);


--
-- Name: sales_order_adjustments_parent_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_adjustments_parent_idx ON oryh.sales_order_adjustments USING btree (order_id);


--
-- Name: sales_order_adjustments_redemption_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX sales_order_adjustments_redemption_uk ON oryh.sales_order_adjustments USING btree (tenant_id, billing_account_entry_id) WHERE ((deleted_at IS NULL) AND (billing_account_entry_id IS NOT NULL));


--
-- Name: sales_order_adjustments_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_adjustments_tenant_idx ON oryh.sales_order_adjustments USING btree (tenant_id);


--
-- Name: sales_order_item_attributions_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_item_attributions_employee_idx ON oryh.sales_order_item_attributions USING btree (employee_id);


--
-- Name: sales_order_item_attributions_employee_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX sales_order_item_attributions_employee_uk ON oryh.sales_order_item_attributions USING btree (tenant_id, order_item_id, employee_id) WHERE ((deleted_at IS NULL) AND (employee_id IS NOT NULL));


--
-- Name: sales_order_item_attributions_order_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_item_attributions_order_item_idx ON oryh.sales_order_item_attributions USING btree (order_item_id);


--
-- Name: sales_order_item_attributions_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_item_attributions_tenant_idx ON oryh.sales_order_item_attributions USING btree (tenant_id);


--
-- Name: sales_order_item_attributions_unattributed_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX sales_order_item_attributions_unattributed_uk ON oryh.sales_order_item_attributions USING btree (tenant_id, order_item_id) WHERE ((deleted_at IS NULL) AND ((attribution_status)::text = 'unattributed'::text));


--
-- Name: sales_order_items_order_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_items_order_idx ON oryh.sales_order_items USING btree (order_id);


--
-- Name: sales_order_items_original_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_order_items_original_item_idx ON oryh.sales_order_items USING btree (original_order_item_id);


--
-- Name: sales_orders_contract_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_contract_id_idx ON oryh.sales_orders USING btree (contract_id);


--
-- Name: sales_orders_customer_identity_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_customer_identity_idx ON oryh.sales_orders USING btree (customer_identity_id);


--
-- Name: sales_orders_customer_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_customer_idx ON oryh.sales_orders USING btree (customer_id);


--
-- Name: sales_orders_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_employee_idx ON oryh.sales_orders USING btree (employee_id);


--
-- Name: sales_orders_opportunity_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_opportunity_id_idx ON oryh.sales_orders USING btree (opportunity_id);


--
-- Name: sales_orders_original_order_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_original_order_idx ON oryh.sales_orders USING btree (original_order_id);


--
-- Name: sales_orders_quotation_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_quotation_idx ON oryh.sales_orders USING btree (quotation_id);


--
-- Name: sales_orders_store_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_store_id_idx ON oryh.sales_orders USING btree (store_id);


--
-- Name: sales_orders_supersedes_order_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_supersedes_order_idx ON oryh.sales_orders USING btree (supersedes_order_id);


--
-- Name: sales_orders_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_orders_tenant_status_idx ON oryh.sales_orders USING btree (tenant_id, status, created_at DESC);


--
-- Name: sales_quotation_adjustments_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_quotation_adjustments_item_idx ON oryh.sales_quotation_adjustments USING btree (quotation_item_id);


--
-- Name: sales_quotation_adjustments_parent_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_quotation_adjustments_parent_idx ON oryh.sales_quotation_adjustments USING btree (quotation_id);


--
-- Name: sales_quotation_adjustments_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_quotation_adjustments_tenant_idx ON oryh.sales_quotation_adjustments USING btree (tenant_id);


--
-- Name: sales_quotation_items_quotation_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_quotation_items_quotation_idx ON oryh.sales_quotation_items USING btree (quotation_id);


--
-- Name: sales_quotations_customer_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_quotations_customer_idx ON oryh.sales_quotations USING btree (customer_id);


--
-- Name: sales_quotations_employee_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_quotations_employee_idx ON oryh.sales_quotations USING btree (employee_id);


--
-- Name: sales_quotations_opportunity_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_quotations_opportunity_id_idx ON oryh.sales_quotations USING btree (opportunity_id);


--
-- Name: sales_quotations_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX sales_quotations_tenant_status_idx ON oryh.sales_quotations USING btree (tenant_id, status, created_at DESC);


--
-- Name: shipment_items_inventory_item_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipment_items_inventory_item_idx ON oryh.shipment_items USING btree (inventory_item_id);


--
-- Name: shipment_items_product_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipment_items_product_idx ON oryh.shipment_items USING btree (product_id);


--
-- Name: shipment_items_shipment_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipment_items_shipment_idx ON oryh.shipment_items USING btree (shipment_id);


--
-- Name: shipment_items_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipment_items_tenant_idx ON oryh.shipment_items USING btree (tenant_id);


--
-- Name: shipments_picklist_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipments_picklist_id_idx ON oryh.shipments USING btree (picklist_id);


--
-- Name: shipments_purchase_order_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipments_purchase_order_idx ON oryh.shipments USING btree (purchase_order_id);


--
-- Name: shipments_sales_order_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipments_sales_order_idx ON oryh.shipments USING btree (sales_order_id);


--
-- Name: shipments_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipments_tenant_idx ON oryh.shipments USING btree (tenant_id);


--
-- Name: shipments_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX shipments_tenant_status_idx ON oryh.shipments USING btree (tenant_id, status, created_at DESC);


--
-- Name: statement_layout_rows_layout_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX statement_layout_rows_layout_id_idx ON oryh.statement_layout_rows USING btree (layout_id);


--
-- Name: statement_layout_rows_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX statement_layout_rows_tenant_id_idx ON oryh.statement_layout_rows USING btree (tenant_id);


--
-- Name: statement_layouts_default_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX statement_layouts_default_uk ON oryh.statement_layouts USING btree (tenant_id, statement) WHERE is_default;


--
-- Name: statement_layouts_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX statement_layouts_tenant_id_idx ON oryh.statement_layouts USING btree (tenant_id);


--
-- Name: stock_transfer_items_transfer_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX stock_transfer_items_transfer_idx ON oryh.stock_transfer_items USING btree (transfer_id);


--
-- Name: stock_transfers_request_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX stock_transfers_request_idx ON oryh.stock_transfers USING btree (transfer_request_id);


--
-- Name: stock_transfers_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX stock_transfers_tenant_status_idx ON oryh.stock_transfers USING btree (tenant_id, status, created_at DESC);


--
-- Name: store_daily_reports_latest_store_date_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX store_daily_reports_latest_store_date_uk ON oryh.store_daily_reports USING btree (tenant_id, store_id, business_date) WHERE is_latest;


--
-- Name: store_daily_reports_store_date_rev_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX store_daily_reports_store_date_rev_uk ON oryh.store_daily_reports USING btree (tenant_id, store_id, business_date, revision_no);


--
-- Name: store_daily_reports_tenant_date_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX store_daily_reports_tenant_date_idx ON oryh.store_daily_reports USING btree (tenant_id, business_date);


--
-- Name: store_facilities_facility_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX store_facilities_facility_id_idx ON oryh.store_facilities USING btree (facility_id);


--
-- Name: store_facilities_store_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX store_facilities_store_id_idx ON oryh.store_facilities USING btree (store_id);


--
-- Name: store_facilities_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX store_facilities_tenant_idx ON oryh.store_facilities USING btree (tenant_id);


--
-- Name: store_group_members_tenant_axis_name_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX store_group_members_tenant_axis_name_idx ON oryh.store_group_members USING btree (tenant_id, group_axis, group_name);


--
-- Name: stores_sales_channel_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX stores_sales_channel_id_idx ON oryh.stores USING btree (sales_channel_id);


--
-- Name: stores_tenant_code_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX stores_tenant_code_uq ON oryh.stores USING btree (tenant_id, store_code) WHERE (store_code IS NOT NULL);


--
-- Name: stores_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX stores_tenant_idx ON oryh.stores USING btree (tenant_id);


--
-- Name: stores_tenant_name_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX stores_tenant_name_uq ON oryh.stores USING btree (tenant_id, name) WHERE ((status)::text = 'active'::text);


--
-- Name: supplier_products_product_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX supplier_products_product_idx ON oryh.supplier_products USING btree (product_id);


--
-- Name: supplier_products_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX supplier_products_tenant_idx ON oryh.supplier_products USING btree (tenant_id);


--
-- Name: supplier_products_vendor_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX supplier_products_vendor_idx ON oryh.supplier_products USING btree (vendor_id);


--
-- Name: tenant_skill_assignments_skill_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX tenant_skill_assignments_skill_idx ON oryh.tenant_skill_assignments USING btree (skill_id);


--
-- Name: tenant_skill_assignments_subject_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX tenant_skill_assignments_subject_idx ON oryh.tenant_skill_assignments USING btree (tenant_id, subject_type, subject_id);


--
-- Name: tenant_skill_assignments_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX tenant_skill_assignments_tenant_idx ON oryh.tenant_skill_assignments USING btree (tenant_id);


--
-- Name: tenant_skills_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX tenant_skills_tenant_idx ON oryh.tenant_skills USING btree (tenant_id, status);


--
-- Name: tenants_slug_key; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX tenants_slug_key ON oryh.tenants USING btree (slug);


--
-- Name: territories_manager_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territories_manager_employee_id_idx ON oryh.territories USING btree (manager_employee_id);


--
-- Name: territories_parent_territory_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territories_parent_territory_id_idx ON oryh.territories USING btree (parent_territory_id);


--
-- Name: territories_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territories_tenant_id_idx ON oryh.territories USING btree (tenant_id);


--
-- Name: territory_geos_geo_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territory_geos_geo_id_idx ON oryh.territory_geos USING btree (geo_id);


--
-- Name: territory_geos_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territory_geos_tenant_id_idx ON oryh.territory_geos USING btree (tenant_id);


--
-- Name: territory_geos_territory_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territory_geos_territory_id_idx ON oryh.territory_geos USING btree (territory_id);


--
-- Name: territory_members_employee_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territory_members_employee_id_idx ON oryh.territory_members USING btree (employee_id);


--
-- Name: territory_members_tenant_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territory_members_tenant_id_idx ON oryh.territory_members USING btree (tenant_id);


--
-- Name: territory_members_territory_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX territory_members_territory_id_idx ON oryh.territory_members USING btree (territory_id);


--
-- Name: timesheet_entries_task_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX timesheet_entries_task_id_idx ON oryh.timesheet_entries USING btree (task_id);


--
-- Name: timesheet_entries_tenant_employee_date_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX timesheet_entries_tenant_employee_date_idx ON oryh.timesheet_entries USING btree (tenant_id, employee_id, work_date) WHERE (deleted_at IS NULL);


--
-- Name: timesheet_entries_tenant_header_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX timesheet_entries_tenant_header_idx ON oryh.timesheet_entries USING btree (tenant_id, header_id) WHERE (deleted_at IS NULL);


--
-- Name: timesheet_headers_tenant_active_period_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX timesheet_headers_tenant_active_period_idx ON oryh.timesheet_headers USING btree (tenant_id, employee_id, period_start DESC) WHERE (deleted_at IS NULL);


--
-- Name: timesheet_headers_tenant_employee_period_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX timesheet_headers_tenant_employee_period_uk ON oryh.timesheet_headers USING btree (tenant_id, employee_id, period_start, period_end);


--
-- Name: todos_open_entity_assignee_uk; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX todos_open_entity_assignee_uk ON oryh.todos USING btree (tenant_id, employee_id, entity_type, entity_id) WHERE (status = 'open'::text);


--
-- Name: todos_tenant_assignee_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX todos_tenant_assignee_status_idx ON oryh.todos USING btree (tenant_id, employee_id, status, created_at DESC);


--
-- Name: transfer_request_items_request_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX transfer_request_items_request_idx ON oryh.transfer_request_items USING btree (request_id);


--
-- Name: transfer_requests_tenant_status_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX transfer_requests_tenant_status_idx ON oryh.transfer_requests USING btree (tenant_id, status, created_at DESC);


--
-- Name: type_options_family_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX type_options_family_idx ON oryh.type_options USING btree (family);


--
-- Name: type_options_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX type_options_tenant_idx ON oryh.type_options USING btree (tenant_id);


--
-- Name: user_sessions_user_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX user_sessions_user_idx ON oryh.user_sessions USING btree (user_id);


--
-- Name: users_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX users_tenant_idx ON oryh.users USING btree (tenant_id);


--
-- Name: vendors_tenant_code_uq; Type: INDEX; Schema: oryh; Owner: -
--

CREATE UNIQUE INDEX vendors_tenant_code_uq ON oryh.vendors USING btree (tenant_id, vendor_code) WHERE (vendor_code IS NOT NULL);


--
-- Name: vendors_tenant_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX vendors_tenant_idx ON oryh.vendors USING btree (tenant_id, status, created_at DESC);


--
-- Name: vendors_tenant_tax_id_idx; Type: INDEX; Schema: oryh; Owner: -
--

CREATE INDEX vendors_tenant_tax_id_idx ON oryh.vendors USING btree (tenant_id, tax_id) WHERE (tax_id IS NOT NULL);


--
-- Name: accounting_settings accounting_settings_retained_earnings_account_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.accounting_settings
    ADD CONSTRAINT accounting_settings_retained_earnings_account_id_fkey FOREIGN KEY (retained_earnings_account_id) REFERENCES oryh.ledger_accounts(id);


--
-- Name: activities activities_communication_event_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.activities
    ADD CONSTRAINT activities_communication_event_id_fkey FOREIGN KEY (communication_event_id) REFERENCES oryh.communication_events(id);


--
-- Name: activities activities_contact_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.activities
    ADD CONSTRAINT activities_contact_id_fkey FOREIGN KEY (contact_id) REFERENCES oryh.customer_contacts(id);


--
-- Name: activities activities_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.activities
    ADD CONSTRAINT activities_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: activities activities_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.activities
    ADD CONSTRAINT activities_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: activities activities_event_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.activities
    ADD CONSTRAINT activities_event_id_fkey FOREIGN KEY (event_id) REFERENCES oryh.events(id);


--
-- Name: activities activities_lead_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.activities
    ADD CONSTRAINT activities_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES oryh.leads(id);


--
-- Name: activities activities_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.activities
    ADD CONSTRAINT activities_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: api_keys api_keys_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.api_keys
    ADD CONSTRAINT api_keys_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: api_keys api_keys_user_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.api_keys
    ADD CONSTRAINT api_keys_user_id_fkey FOREIGN KEY (user_id) REFERENCES oryh.users(id);


--
-- Name: billing_account_entries billing_account_entries_billing_account_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.billing_account_entries
    ADD CONSTRAINT billing_account_entries_billing_account_id_fkey FOREIGN KEY (billing_account_id) REFERENCES oryh.billing_accounts(id);


--
-- Name: billing_accounts billing_accounts_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.billing_accounts
    ADD CONSTRAINT billing_accounts_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: billing_accounts billing_accounts_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.billing_accounts
    ADD CONSTRAINT billing_accounts_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: billing_accounts billing_accounts_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.billing_accounts
    ADD CONSTRAINT billing_accounts_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: bills_of_materials bills_of_materials_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.bills_of_materials
    ADD CONSTRAINT bills_of_materials_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: bom_items bom_items_bom_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.bom_items
    ADD CONSTRAINT bom_items_bom_id_fkey FOREIGN KEY (bom_id) REFERENCES oryh.bills_of_materials(id);


--
-- Name: bom_items bom_items_component_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.bom_items
    ADD CONSTRAINT bom_items_component_product_id_fkey FOREIGN KEY (component_product_id) REFERENCES oryh.products(id);


--
-- Name: budget_change_lines budget_change_lines_budget_line_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_change_lines
    ADD CONSTRAINT budget_change_lines_budget_line_id_fkey FOREIGN KEY (budget_line_id) REFERENCES oryh.budget_lines(id);


--
-- Name: budget_change_lines budget_change_lines_change_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_change_lines
    ADD CONSTRAINT budget_change_lines_change_id_fkey FOREIGN KEY (change_id) REFERENCES oryh.budget_changes(id);


--
-- Name: budget_changes budget_changes_budget_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_changes
    ADD CONSTRAINT budget_changes_budget_id_fkey FOREIGN KEY (budget_id) REFERENCES oryh.budgets(id);


--
-- Name: budget_changes budget_changes_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_changes
    ADD CONSTRAINT budget_changes_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: budget_changes budget_changes_source_budget_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_changes
    ADD CONSTRAINT budget_changes_source_budget_id_fkey FOREIGN KEY (source_budget_id) REFERENCES oryh.budgets(id);


--
-- Name: budget_entries budget_entries_budget_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_entries
    ADD CONSTRAINT budget_entries_budget_id_fkey FOREIGN KEY (budget_id) REFERENCES oryh.budgets(id);


--
-- Name: budget_entries budget_entries_budget_line_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_entries
    ADD CONSTRAINT budget_entries_budget_line_id_fkey FOREIGN KEY (budget_line_id) REFERENCES oryh.budget_lines(id);


--
-- Name: budget_entries budget_entries_change_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_entries
    ADD CONSTRAINT budget_entries_change_id_fkey FOREIGN KEY (change_id) REFERENCES oryh.budget_changes(id);


--
-- Name: budget_entries budget_entries_change_line_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_entries
    ADD CONSTRAINT budget_entries_change_line_id_fkey FOREIGN KEY (change_line_id) REFERENCES oryh.budget_change_lines(id);


--
-- Name: budget_lines budget_lines_budget_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_budget_id_fkey FOREIGN KEY (budget_id) REFERENCES oryh.budgets(id);


--
-- Name: budget_lines budget_lines_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: budget_lines budget_lines_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: budget_lines budget_lines_owner_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_owner_employee_id_fkey FOREIGN KEY (owner_employee_id) REFERENCES oryh.employees(id);


--
-- Name: budget_lines budget_lines_parent_line_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_parent_line_id_fkey FOREIGN KEY (parent_line_id) REFERENCES oryh.budget_lines(id);


--
-- Name: budget_lines budget_lines_product_category_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_product_category_id_fkey FOREIGN KEY (product_category_id) REFERENCES oryh.product_categories(id);


--
-- Name: budget_lines budget_lines_sales_channel_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_sales_channel_id_fkey FOREIGN KEY (sales_channel_id) REFERENCES oryh.sales_channels(id);


--
-- Name: budget_lines budget_lines_store_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_store_id_fkey FOREIGN KEY (store_id) REFERENCES oryh.stores(id);


--
-- Name: budget_lines budget_lines_territory_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budget_lines
    ADD CONSTRAINT budget_lines_territory_id_fkey FOREIGN KEY (territory_id) REFERENCES oryh.territories(id);


--
-- Name: budgets budgets_cost_center_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budgets
    ADD CONSTRAINT budgets_cost_center_id_fkey FOREIGN KEY (cost_center_id) REFERENCES oryh.cost_centers(id);


--
-- Name: budgets budgets_owner_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.budgets
    ADD CONSTRAINT budgets_owner_employee_id_fkey FOREIGN KEY (owner_employee_id) REFERENCES oryh.employees(id);


--
-- Name: business_object_links business_object_links_source_object_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_object_links
    ADD CONSTRAINT business_object_links_source_object_id_fkey FOREIGN KEY (source_object_id) REFERENCES oryh.business_objects(id);


--
-- Name: business_object_links business_object_links_target_object_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_object_links
    ADD CONSTRAINT business_object_links_target_object_id_fkey FOREIGN KEY (target_object_id) REFERENCES oryh.business_objects(id);


--
-- Name: campaign_members campaign_members_campaign_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaign_members
    ADD CONSTRAINT campaign_members_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES oryh.campaigns(id);


--
-- Name: campaign_members campaign_members_contact_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaign_members
    ADD CONSTRAINT campaign_members_contact_id_fkey FOREIGN KEY (contact_id) REFERENCES oryh.customer_contacts(id);


--
-- Name: campaign_members campaign_members_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaign_members
    ADD CONSTRAINT campaign_members_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: campaign_members campaign_members_lead_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaign_members
    ADD CONSTRAINT campaign_members_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES oryh.leads(id);


--
-- Name: campaigns campaigns_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaigns
    ADD CONSTRAINT campaigns_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: campaigns campaigns_parent_campaign_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.campaigns
    ADD CONSTRAINT campaigns_parent_campaign_id_fkey FOREIGN KEY (parent_campaign_id) REFERENCES oryh.campaigns(id);


--
-- Name: communication_events communication_events_contact_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.communication_events
    ADD CONSTRAINT communication_events_contact_id_fkey FOREIGN KEY (contact_id) REFERENCES oryh.customer_contacts(id);


--
-- Name: communication_events communication_events_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.communication_events
    ADD CONSTRAINT communication_events_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: communication_events communication_events_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.communication_events
    ADD CONSTRAINT communication_events_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: communication_events communication_events_lead_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.communication_events
    ADD CONSTRAINT communication_events_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES oryh.leads(id);


--
-- Name: communication_events communication_events_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.communication_events
    ADD CONSTRAINT communication_events_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: contract_documents contract_documents_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_documents
    ADD CONSTRAINT contract_documents_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: contract_documents contract_documents_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_documents
    ADD CONSTRAINT contract_documents_contract_id_fkey FOREIGN KEY (contract_id) REFERENCES oryh.contracts(id);


--
-- Name: contract_items contract_items_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_items
    ADD CONSTRAINT contract_items_contract_id_fkey FOREIGN KEY (contract_id) REFERENCES oryh.contracts(id);


--
-- Name: contract_items contract_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_items
    ADD CONSTRAINT contract_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: contract_terms contract_terms_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_terms
    ADD CONSTRAINT contract_terms_contract_id_fkey FOREIGN KEY (contract_id) REFERENCES oryh.contracts(id);


--
-- Name: contract_terms contract_terms_document_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contract_terms
    ADD CONSTRAINT contract_terms_document_id_fkey FOREIGN KEY (document_id) REFERENCES oryh.contract_documents(id);


--
-- Name: contracts contracts_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contracts
    ADD CONSTRAINT contracts_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: contracts contracts_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contracts
    ADD CONSTRAINT contracts_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: contracts contracts_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contracts
    ADD CONSTRAINT contracts_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: contracts contracts_parent_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contracts
    ADD CONSTRAINT contracts_parent_contract_id_fkey FOREIGN KEY (parent_contract_id) REFERENCES oryh.contracts(id);


--
-- Name: contracts contracts_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.contracts
    ADD CONSTRAINT contracts_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: cost_centers cost_centers_parent_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.cost_centers
    ADD CONSTRAINT cost_centers_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES oryh.cost_centers(id);


--
-- Name: customer_contacts customer_contacts_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_contacts
    ADD CONSTRAINT customer_contacts_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: customer_identities customer_identities_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identities
    ADD CONSTRAINT customer_identities_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: customer_identities customer_identities_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identities
    ADD CONSTRAINT customer_identities_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: customer_identity_links customer_identity_links_left_identity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identity_links
    ADD CONSTRAINT customer_identity_links_left_identity_id_fkey FOREIGN KEY (left_identity_id) REFERENCES oryh.customer_identities(id);


--
-- Name: customer_identity_links customer_identity_links_left_same_tenant_fk; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identity_links
    ADD CONSTRAINT customer_identity_links_left_same_tenant_fk FOREIGN KEY (tenant_id, left_identity_id) REFERENCES oryh.customer_identities(tenant_id, id);


--
-- Name: customer_identity_links customer_identity_links_right_identity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identity_links
    ADD CONSTRAINT customer_identity_links_right_identity_id_fkey FOREIGN KEY (right_identity_id) REFERENCES oryh.customer_identities(id);


--
-- Name: customer_identity_links customer_identity_links_right_same_tenant_fk; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identity_links
    ADD CONSTRAINT customer_identity_links_right_same_tenant_fk FOREIGN KEY (tenant_id, right_identity_id) REFERENCES oryh.customer_identities(tenant_id, id);


--
-- Name: customer_identity_links customer_identity_links_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_identity_links
    ADD CONSTRAINT customer_identity_links_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: customer_products customer_products_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_products
    ADD CONSTRAINT customer_products_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: customer_products customer_products_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_products
    ADD CONSTRAINT customer_products_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: customer_relations customer_relations_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_relations
    ADD CONSTRAINT customer_relations_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: customer_relations customer_relations_related_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_relations
    ADD CONSTRAINT customer_relations_related_customer_id_fkey FOREIGN KEY (related_customer_id) REFERENCES oryh.customers(id);


--
-- Name: customer_statement_items customer_statement_items_statement_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_statement_items
    ADD CONSTRAINT customer_statement_items_statement_id_fkey FOREIGN KEY (statement_id) REFERENCES oryh.customer_statements(id) ON DELETE CASCADE;


--
-- Name: customer_statements customer_statements_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_statements
    ADD CONSTRAINT customer_statements_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: customer_statements customer_statements_evidence_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_statements
    ADD CONSTRAINT customer_statements_evidence_attachment_id_fkey FOREIGN KEY (evidence_attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: customer_statements customer_statements_supersedes_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customer_statements
    ADD CONSTRAINT customer_statements_supersedes_id_fkey FOREIGN KEY (supersedes_id) REFERENCES oryh.customer_statements(id);


--
-- Name: customers customers_geo_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customers
    ADD CONSTRAINT customers_geo_id_fkey FOREIGN KEY (geo_id) REFERENCES oryh.geos(id);


--
-- Name: customers customers_owner_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customers
    ADD CONSTRAINT customers_owner_employee_id_fkey FOREIGN KEY (owner_employee_id) REFERENCES oryh.employees(id);


--
-- Name: customers customers_territory_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.customers
    ADD CONSTRAINT customers_territory_id_fkey FOREIGN KEY (territory_id) REFERENCES oryh.territories(id);


--
-- Name: document_parties document_parties_contact_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.document_parties
    ADD CONSTRAINT document_parties_contact_id_fkey FOREIGN KEY (contact_id) REFERENCES oryh.customer_contacts(id);


--
-- Name: document_parties document_parties_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.document_parties
    ADD CONSTRAINT document_parties_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: employee_leaves employee_leaves_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.employee_leaves
    ADD CONSTRAINT employee_leaves_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: employee_leaves employee_leaves_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.employee_leaves
    ADD CONSTRAINT employee_leaves_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: employees employees_cost_center_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.employees
    ADD CONSTRAINT employees_cost_center_id_fkey FOREIGN KEY (cost_center_id) REFERENCES oryh.cost_centers(id);


--
-- Name: enterprise_pilot_applications enterprise_pilot_applications_reviewed_by_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.enterprise_pilot_applications
    ADD CONSTRAINT enterprise_pilot_applications_reviewed_by_fkey FOREIGN KEY (reviewed_by) REFERENCES oryh.platform_admins(id);


--
-- Name: event_participants event_participants_contact_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.event_participants
    ADD CONSTRAINT event_participants_contact_id_fkey FOREIGN KEY (contact_id) REFERENCES oryh.customer_contacts(id);


--
-- Name: event_participants event_participants_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.event_participants
    ADD CONSTRAINT event_participants_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: event_participants event_participants_event_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.event_participants
    ADD CONSTRAINT event_participants_event_id_fkey FOREIGN KEY (event_id) REFERENCES oryh.events(id);


--
-- Name: events events_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.events
    ADD CONSTRAINT events_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: events events_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.events
    ADD CONSTRAINT events_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: events events_lead_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.events
    ADD CONSTRAINT events_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES oryh.leads(id);


--
-- Name: events events_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.events
    ADD CONSTRAINT events_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: expense_claims expense_claims_cost_center_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_claims
    ADD CONSTRAINT expense_claims_cost_center_id_fkey FOREIGN KEY (cost_center_id) REFERENCES oryh.cost_centers(id);


--
-- Name: expense_claims expense_claims_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_claims
    ADD CONSTRAINT expense_claims_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: expense_items expense_items_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_items
    ADD CONSTRAINT expense_items_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: expense_items expense_items_budget_line_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_items
    ADD CONSTRAINT expense_items_budget_line_id_fkey FOREIGN KEY (budget_line_id) REFERENCES oryh.budget_lines(id);


--
-- Name: expense_items expense_items_claim_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_items
    ADD CONSTRAINT expense_items_claim_id_fkey FOREIGN KEY (claim_id) REFERENCES oryh.expense_claims(id);


--
-- Name: expense_items expense_items_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_items
    ADD CONSTRAINT expense_items_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: expense_items expense_items_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_items
    ADD CONSTRAINT expense_items_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: expense_items expense_items_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.expense_items
    ADD CONSTRAINT expense_items_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: external_product_maps external_product_maps_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.external_product_maps
    ADD CONSTRAINT external_product_maps_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: external_product_maps external_product_maps_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.external_product_maps
    ADD CONSTRAINT external_product_maps_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: fin_account_transactions fin_account_transactions_fin_account_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.fin_account_transactions
    ADD CONSTRAINT fin_account_transactions_fin_account_id_fkey FOREIGN KEY (fin_account_id) REFERENCES oryh.fin_accounts(id);


--
-- Name: fin_account_transactions fin_account_transactions_payment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.fin_account_transactions
    ADD CONSTRAINT fin_account_transactions_payment_id_fkey FOREIGN KEY (payment_id) REFERENCES oryh.payments(id);


--
-- Name: flow_runs flow_runs_subscription_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.flow_runs
    ADD CONSTRAINT flow_runs_subscription_id_fkey FOREIGN KEY (subscription_id) REFERENCES oryh.flow_subscriptions(id);


--
-- Name: flow_subscriptions flow_subscriptions_api_key_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.flow_subscriptions
    ADD CONSTRAINT flow_subscriptions_api_key_id_fkey FOREIGN KEY (api_key_id) REFERENCES oryh.api_keys(id);


--
-- Name: geos geos_parent_geo_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.geos
    ADD CONSTRAINT geos_parent_geo_id_fkey FOREIGN KEY (parent_geo_id) REFERENCES oryh.geos(id);


--
-- Name: inventory_item_details inventory_item_details_inventory_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.inventory_item_details
    ADD CONSTRAINT inventory_item_details_inventory_item_id_fkey FOREIGN KEY (inventory_item_id) REFERENCES oryh.inventory_items(id);


--
-- Name: inventory_item_details inventory_item_details_purchase_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.inventory_item_details
    ADD CONSTRAINT inventory_item_details_purchase_order_id_fkey FOREIGN KEY (purchase_order_id) REFERENCES oryh.purchase_orders(id);


--
-- Name: inventory_item_details inventory_item_details_sales_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.inventory_item_details
    ADD CONSTRAINT inventory_item_details_sales_order_id_fkey FOREIGN KEY (sales_order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: inventory_items inventory_items_facility_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.inventory_items
    ADD CONSTRAINT inventory_items_facility_id_fkey FOREIGN KEY (facility_id) REFERENCES oryh.facilities(id);


--
-- Name: inventory_items inventory_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.inventory_items
    ADD CONSTRAINT inventory_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: inventory_items inventory_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.inventory_items
    ADD CONSTRAINT inventory_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: invoice_items invoice_items_billing_account_entry_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_billing_account_entry_id_fkey FOREIGN KEY (billing_account_entry_id) REFERENCES oryh.billing_account_entries(id);


--
-- Name: invoice_items invoice_items_budget_line_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_budget_line_id_fkey FOREIGN KEY (budget_line_id) REFERENCES oryh.budget_lines(id);


--
-- Name: invoice_items invoice_items_expense_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_expense_item_id_fkey FOREIGN KEY (expense_item_id) REFERENCES oryh.expense_items(id);


--
-- Name: invoice_items invoice_items_invoice_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_invoice_id_fkey FOREIGN KEY (invoice_id) REFERENCES oryh.invoices(id);


--
-- Name: invoice_items invoice_items_original_invoice_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_original_invoice_item_id_fkey FOREIGN KEY (original_invoice_item_id) REFERENCES oryh.invoice_items(id);


--
-- Name: invoice_items invoice_items_pay_history_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_pay_history_id_fkey FOREIGN KEY (pay_history_id) REFERENCES oryh.pay_histories(id);


--
-- Name: invoice_items invoice_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: invoice_items invoice_items_purchase_order_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_purchase_order_item_id_fkey FOREIGN KEY (purchase_order_item_id) REFERENCES oryh.purchase_order_items(id);


--
-- Name: invoice_items invoice_items_sales_order_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_sales_order_item_id_fkey FOREIGN KEY (sales_order_item_id) REFERENCES oryh.sales_order_items(id);


--
-- Name: invoice_items invoice_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_items
    ADD CONSTRAINT invoice_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: invoice_offsets invoice_offsets_credit_note_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_offsets
    ADD CONSTRAINT invoice_offsets_credit_note_id_fkey FOREIGN KEY (credit_note_id) REFERENCES oryh.invoices(id);


--
-- Name: invoice_offsets invoice_offsets_invoice_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoice_offsets
    ADD CONSTRAINT invoice_offsets_invoice_id_fkey FOREIGN KEY (invoice_id) REFERENCES oryh.invoices(id);


--
-- Name: invoices invoices_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: invoices invoices_billing_account_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_billing_account_id_fkey FOREIGN KEY (billing_account_id) REFERENCES oryh.billing_accounts(id);


--
-- Name: invoices invoices_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_contract_id_fkey FOREIGN KEY (contract_id) REFERENCES oryh.contracts(id);


--
-- Name: invoices invoices_cost_center_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_cost_center_id_fkey FOREIGN KEY (cost_center_id) REFERENCES oryh.cost_centers(id);


--
-- Name: invoices invoices_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: invoices invoices_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: invoices invoices_expense_claim_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_expense_claim_id_fkey FOREIGN KEY (expense_claim_id) REFERENCES oryh.expense_claims(id);


--
-- Name: invoices invoices_original_invoice_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_original_invoice_id_fkey FOREIGN KEY (original_invoice_id) REFERENCES oryh.invoices(id);


--
-- Name: invoices invoices_payee_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_payee_employee_id_fkey FOREIGN KEY (payee_employee_id) REFERENCES oryh.employees(id);


--
-- Name: invoices invoices_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: invoices invoices_purchase_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_purchase_order_id_fkey FOREIGN KEY (purchase_order_id) REFERENCES oryh.purchase_orders(id);


--
-- Name: invoices invoices_sales_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_sales_order_id_fkey FOREIGN KEY (sales_order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: invoices invoices_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.invoices
    ADD CONSTRAINT invoices_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: journal_entries journal_entries_reverses_entry_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_entries
    ADD CONSTRAINT journal_entries_reverses_entry_id_fkey FOREIGN KEY (reverses_entry_id) REFERENCES oryh.journal_entries(id);


--
-- Name: journal_lines journal_lines_cost_center_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_cost_center_id_fkey FOREIGN KEY (cost_center_id) REFERENCES oryh.cost_centers(id);


--
-- Name: journal_lines journal_lines_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: journal_lines journal_lines_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: journal_lines journal_lines_entry_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_entry_id_fkey FOREIGN KEY (entry_id) REFERENCES oryh.journal_entries(id);


--
-- Name: journal_lines journal_lines_exchange_rate_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_exchange_rate_id_fkey FOREIGN KEY (exchange_rate_id) REFERENCES oryh.exchange_rates(id);


--
-- Name: journal_lines journal_lines_ledger_account_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_ledger_account_id_fkey FOREIGN KEY (ledger_account_id) REFERENCES oryh.ledger_accounts(id);


--
-- Name: journal_lines journal_lines_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: journal_lines journal_lines_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.journal_lines
    ADD CONSTRAINT journal_lines_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: leads leads_campaign_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.leads
    ADD CONSTRAINT leads_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES oryh.campaigns(id);


--
-- Name: leads leads_converted_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.leads
    ADD CONSTRAINT leads_converted_customer_id_fkey FOREIGN KEY (converted_customer_id) REFERENCES oryh.customers(id);


--
-- Name: leads leads_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.leads
    ADD CONSTRAINT leads_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: leads leads_geo_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.leads
    ADD CONSTRAINT leads_geo_id_fkey FOREIGN KEY (geo_id) REFERENCES oryh.geos(id);


--
-- Name: leads leads_referrer_contact_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.leads
    ADD CONSTRAINT leads_referrer_contact_id_fkey FOREIGN KEY (referrer_contact_id) REFERENCES oryh.customer_contacts(id);


--
-- Name: leads leads_referrer_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.leads
    ADD CONSTRAINT leads_referrer_customer_id_fkey FOREIGN KEY (referrer_customer_id) REFERENCES oryh.customers(id);


--
-- Name: ledger_accounts ledger_accounts_parent_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.ledger_accounts
    ADD CONSTRAINT ledger_accounts_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES oryh.ledger_accounts(id);


--
-- Name: opportunities opportunities_campaign_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunities
    ADD CONSTRAINT opportunities_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES oryh.campaigns(id);


--
-- Name: opportunities opportunities_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunities
    ADD CONSTRAINT opportunities_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: opportunities opportunities_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunities
    ADD CONSTRAINT opportunities_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: opportunities opportunities_lead_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunities
    ADD CONSTRAINT opportunities_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES oryh.leads(id);


--
-- Name: opportunity_contacts opportunity_contacts_contact_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunity_contacts
    ADD CONSTRAINT opportunity_contacts_contact_id_fkey FOREIGN KEY (contact_id) REFERENCES oryh.customer_contacts(id);


--
-- Name: opportunity_contacts opportunity_contacts_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunity_contacts
    ADD CONSTRAINT opportunity_contacts_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: opportunity_items opportunity_items_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunity_items
    ADD CONSTRAINT opportunity_items_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: opportunity_items opportunity_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunity_items
    ADD CONSTRAINT opportunity_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: opportunity_items opportunity_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.opportunity_items
    ADD CONSTRAINT opportunity_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: pay_histories pay_histories_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.pay_histories
    ADD CONSTRAINT pay_histories_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: payment_applications payment_applications_billing_account_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_billing_account_id_fkey FOREIGN KEY (billing_account_id) REFERENCES oryh.billing_accounts(id);


--
-- Name: payment_applications payment_applications_exchange_rate_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_exchange_rate_id_fkey FOREIGN KEY (exchange_rate_id) REFERENCES oryh.exchange_rates(id);


--
-- Name: payment_applications payment_applications_expense_claim_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_expense_claim_id_fkey FOREIGN KEY (expense_claim_id) REFERENCES oryh.expense_claims(id);


--
-- Name: payment_applications payment_applications_invoice_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_invoice_id_fkey FOREIGN KEY (invoice_id) REFERENCES oryh.invoices(id);


--
-- Name: payment_applications payment_applications_invoice_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_invoice_item_id_fkey FOREIGN KEY (invoice_item_id) REFERENCES oryh.invoice_items(id);


--
-- Name: payment_applications payment_applications_payment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_payment_id_fkey FOREIGN KEY (payment_id) REFERENCES oryh.payments(id);


--
-- Name: payment_applications payment_applications_sales_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_sales_order_id_fkey FOREIGN KEY (sales_order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: payment_applications payment_applications_to_payment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payment_applications
    ADD CONSTRAINT payment_applications_to_payment_id_fkey FOREIGN KEY (to_payment_id) REFERENCES oryh.payments(id);


--
-- Name: payments payments_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payments
    ADD CONSTRAINT payments_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: payments payments_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payments
    ADD CONSTRAINT payments_contract_id_fkey FOREIGN KEY (contract_id) REFERENCES oryh.contracts(id);


--
-- Name: payments payments_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payments
    ADD CONSTRAINT payments_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: payments payments_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payments
    ADD CONSTRAINT payments_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: payments payments_payee_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payments
    ADD CONSTRAINT payments_payee_employee_id_fkey FOREIGN KEY (payee_employee_id) REFERENCES oryh.employees(id);


--
-- Name: payments payments_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.payments
    ADD CONSTRAINT payments_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: pending_registrations pending_registrations_reviewer_fk; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.pending_registrations
    ADD CONSTRAINT pending_registrations_reviewer_fk FOREIGN KEY (reviewed_by) REFERENCES oryh.platform_admins(id);


--
-- Name: pending_registrations pending_registrations_tenant_fk; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.pending_registrations
    ADD CONSTRAINT pending_registrations_tenant_fk FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: picklist_items picklist_items_inventory_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklist_items
    ADD CONSTRAINT picklist_items_inventory_item_id_fkey FOREIGN KEY (inventory_item_id) REFERENCES oryh.inventory_items(id);


--
-- Name: picklist_items picklist_items_picklist_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklist_items
    ADD CONSTRAINT picklist_items_picklist_id_fkey FOREIGN KEY (picklist_id) REFERENCES oryh.picklists(id);


--
-- Name: picklist_items picklist_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklist_items
    ADD CONSTRAINT picklist_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: picklist_items picklist_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklist_items
    ADD CONSTRAINT picklist_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: picklists picklists_facility_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklists
    ADD CONSTRAINT picklists_facility_id_fkey FOREIGN KEY (facility_id) REFERENCES oryh.facilities(id);


--
-- Name: picklists picklists_sales_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.picklists
    ADD CONSTRAINT picklists_sales_order_id_fkey FOREIGN KEY (sales_order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: platform_sessions platform_sessions_platform_admin_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.platform_sessions
    ADD CONSTRAINT platform_sessions_platform_admin_id_fkey FOREIGN KEY (platform_admin_id) REFERENCES oryh.platform_admins(id);


--
-- Name: platform_settings platform_settings_updated_by_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.platform_settings
    ADD CONSTRAINT platform_settings_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES oryh.platform_admins(id);


--
-- Name: business_rules policies_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_rules
    ADD CONSTRAINT policies_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: business_rules policies_owner_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_rules
    ADD CONSTRAINT policies_owner_employee_id_fkey FOREIGN KEY (owner_employee_id) REFERENCES oryh.employees(id);


--
-- Name: business_rules policies_supersedes_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.business_rules
    ADD CONSTRAINT policies_supersedes_id_fkey FOREIGN KEY (supersedes_id) REFERENCES oryh.business_rules(id);


--
-- Name: price_rules price_rules_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.price_rules
    ADD CONSTRAINT price_rules_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: price_rules price_rules_product_category_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.price_rules
    ADD CONSTRAINT price_rules_product_category_id_fkey FOREIGN KEY (product_category_id) REFERENCES oryh.product_categories(id);


--
-- Name: price_rules price_rules_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.price_rules
    ADD CONSTRAINT price_rules_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: price_rules price_rules_sales_channel_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.price_rules
    ADD CONSTRAINT price_rules_sales_channel_id_fkey FOREIGN KEY (sales_channel_id) REFERENCES oryh.sales_channels(id);


--
-- Name: price_rules price_rules_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.price_rules
    ADD CONSTRAINT price_rules_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: price_rules price_rules_store_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.price_rules
    ADD CONSTRAINT price_rules_store_id_fkey FOREIGN KEY (store_id) REFERENCES oryh.stores(id);


--
-- Name: product_categories product_categories_parent_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_categories
    ADD CONSTRAINT product_categories_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES oryh.product_categories(id);


--
-- Name: product_classifications product_classifications_category_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_classifications
    ADD CONSTRAINT product_classifications_category_id_fkey FOREIGN KEY (category_id) REFERENCES oryh.product_categories(id);


--
-- Name: product_classifications product_classifications_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_classifications
    ADD CONSTRAINT product_classifications_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: product_classifications product_classifications_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_classifications
    ADD CONSTRAINT product_classifications_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: product_images product_images_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_images
    ADD CONSTRAINT product_images_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: product_images product_images_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_images
    ADD CONSTRAINT product_images_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: product_images product_images_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_images
    ADD CONSTRAINT product_images_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: product_prices product_prices_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_prices
    ADD CONSTRAINT product_prices_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: product_prices product_prices_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_prices
    ADD CONSTRAINT product_prices_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: product_skus product_skus_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.product_skus
    ADD CONSTRAINT product_skus_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: products products_category_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.products
    ADD CONSTRAINT products_category_id_fkey FOREIGN KEY (category_id) REFERENCES oryh.product_categories(id);


--
-- Name: project_baselines project_baselines_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_baselines
    ADD CONSTRAINT project_baselines_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: project_issues project_issues_owner_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_issues
    ADD CONSTRAINT project_issues_owner_employee_id_fkey FOREIGN KEY (owner_employee_id) REFERENCES oryh.employees(id);


--
-- Name: project_issues project_issues_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_issues
    ADD CONSTRAINT project_issues_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: project_issues project_issues_raised_by_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_issues
    ADD CONSTRAINT project_issues_raised_by_employee_id_fkey FOREIGN KEY (raised_by_employee_id) REFERENCES oryh.employees(id);


--
-- Name: project_issues project_issues_task_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_issues
    ADD CONSTRAINT project_issues_task_id_fkey FOREIGN KEY (task_id) REFERENCES oryh.project_tasks(id);


--
-- Name: project_milestones project_milestones_contract_term_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_milestones
    ADD CONSTRAINT project_milestones_contract_term_id_fkey FOREIGN KEY (contract_term_id) REFERENCES oryh.contract_terms(id);


--
-- Name: project_milestones project_milestones_evidence_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_milestones
    ADD CONSTRAINT project_milestones_evidence_attachment_id_fkey FOREIGN KEY (evidence_attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: project_milestones project_milestones_invoice_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_milestones
    ADD CONSTRAINT project_milestones_invoice_id_fkey FOREIGN KEY (invoice_id) REFERENCES oryh.invoices(id);


--
-- Name: project_milestones project_milestones_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_milestones
    ADD CONSTRAINT project_milestones_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: project_reports project_reports_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_reports
    ADD CONSTRAINT project_reports_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: project_task_dependencies project_task_dependencies_predecessor_task_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_task_dependencies
    ADD CONSTRAINT project_task_dependencies_predecessor_task_id_fkey FOREIGN KEY (predecessor_task_id) REFERENCES oryh.project_tasks(id);


--
-- Name: project_task_dependencies project_task_dependencies_successor_task_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_task_dependencies
    ADD CONSTRAINT project_task_dependencies_successor_task_id_fkey FOREIGN KEY (successor_task_id) REFERENCES oryh.project_tasks(id);


--
-- Name: project_tasks project_tasks_assignee_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_tasks
    ADD CONSTRAINT project_tasks_assignee_employee_id_fkey FOREIGN KEY (assignee_employee_id) REFERENCES oryh.employees(id);


--
-- Name: project_tasks project_tasks_parent_task_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_tasks
    ADD CONSTRAINT project_tasks_parent_task_id_fkey FOREIGN KEY (parent_task_id) REFERENCES oryh.project_tasks(id);


--
-- Name: project_tasks project_tasks_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.project_tasks
    ADD CONSTRAINT project_tasks_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: projects projects_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.projects
    ADD CONSTRAINT projects_contract_id_fkey FOREIGN KEY (contract_id) REFERENCES oryh.contracts(id);


--
-- Name: projects projects_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.projects
    ADD CONSTRAINT projects_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: projects projects_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.projects
    ADD CONSTRAINT projects_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: projects projects_owner_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.projects
    ADD CONSTRAINT projects_owner_employee_id_fkey FOREIGN KEY (owner_employee_id) REFERENCES oryh.employees(id);


--
-- Name: purchase_order_adjustments purchase_order_adjustments_po_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_adjustments
    ADD CONSTRAINT purchase_order_adjustments_po_id_fkey FOREIGN KEY (po_id) REFERENCES oryh.purchase_orders(id);


--
-- Name: purchase_order_adjustments purchase_order_adjustments_po_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_adjustments
    ADD CONSTRAINT purchase_order_adjustments_po_item_id_fkey FOREIGN KEY (po_item_id) REFERENCES oryh.purchase_order_items(id);


--
-- Name: purchase_order_items purchase_order_items_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_items
    ADD CONSTRAINT purchase_order_items_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: purchase_order_items purchase_order_items_budget_line_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_items
    ADD CONSTRAINT purchase_order_items_budget_line_id_fkey FOREIGN KEY (budget_line_id) REFERENCES oryh.budget_lines(id);


--
-- Name: purchase_order_items purchase_order_items_po_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_items
    ADD CONSTRAINT purchase_order_items_po_id_fkey FOREIGN KEY (po_id) REFERENCES oryh.purchase_orders(id);


--
-- Name: purchase_order_items purchase_order_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_items
    ADD CONSTRAINT purchase_order_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: purchase_order_items purchase_order_items_purchase_request_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_items
    ADD CONSTRAINT purchase_order_items_purchase_request_item_id_fkey FOREIGN KEY (purchase_request_item_id) REFERENCES oryh.purchase_request_items(id);


--
-- Name: purchase_order_items purchase_order_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_order_items
    ADD CONSTRAINT purchase_order_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: purchase_orders purchase_orders_billing_account_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_billing_account_id_fkey FOREIGN KEY (billing_account_id) REFERENCES oryh.billing_accounts(id);


--
-- Name: purchase_orders purchase_orders_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_contract_id_fkey FOREIGN KEY (contract_id) REFERENCES oryh.contracts(id);


--
-- Name: purchase_orders purchase_orders_cost_center_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_cost_center_id_fkey FOREIGN KEY (cost_center_id) REFERENCES oryh.cost_centers(id);


--
-- Name: purchase_orders purchase_orders_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: purchase_orders purchase_orders_original_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_original_order_id_fkey FOREIGN KEY (original_order_id) REFERENCES oryh.purchase_orders(id);


--
-- Name: purchase_orders purchase_orders_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: purchase_orders purchase_orders_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_orders
    ADD CONSTRAINT purchase_orders_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: purchase_request_items purchase_request_items_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_request_items
    ADD CONSTRAINT purchase_request_items_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: purchase_request_items purchase_request_items_budget_line_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_request_items
    ADD CONSTRAINT purchase_request_items_budget_line_id_fkey FOREIGN KEY (budget_line_id) REFERENCES oryh.budget_lines(id);


--
-- Name: purchase_request_items purchase_request_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_request_items
    ADD CONSTRAINT purchase_request_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: purchase_request_items purchase_request_items_request_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_request_items
    ADD CONSTRAINT purchase_request_items_request_id_fkey FOREIGN KEY (request_id) REFERENCES oryh.purchase_requests(id);


--
-- Name: purchase_request_items purchase_request_items_sales_order_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_request_items
    ADD CONSTRAINT purchase_request_items_sales_order_item_id_fkey FOREIGN KEY (sales_order_item_id) REFERENCES oryh.sales_order_items(id);


--
-- Name: purchase_request_items purchase_request_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_request_items
    ADD CONSTRAINT purchase_request_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: purchase_requests purchase_requests_cost_center_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_requests
    ADD CONSTRAINT purchase_requests_cost_center_id_fkey FOREIGN KEY (cost_center_id) REFERENCES oryh.cost_centers(id);


--
-- Name: purchase_requests purchase_requests_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_requests
    ADD CONSTRAINT purchase_requests_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: purchase_requests purchase_requests_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_requests
    ADD CONSTRAINT purchase_requests_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: purchase_requests purchase_requests_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.purchase_requests
    ADD CONSTRAINT purchase_requests_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: resource_bookings resource_bookings_booked_by_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.resource_bookings
    ADD CONSTRAINT resource_bookings_booked_by_employee_id_fkey FOREIGN KEY (booked_by_employee_id) REFERENCES oryh.employees(id);


--
-- Name: resource_bookings resource_bookings_resource_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.resource_bookings
    ADD CONSTRAINT resource_bookings_resource_id_fkey FOREIGN KEY (resource_id) REFERENCES oryh.resources(id);


--
-- Name: sales_order_adjustments sales_order_adjustments_billing_account_entry_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_adjustments
    ADD CONSTRAINT sales_order_adjustments_billing_account_entry_id_fkey FOREIGN KEY (billing_account_entry_id) REFERENCES oryh.billing_account_entries(id);


--
-- Name: sales_order_adjustments sales_order_adjustments_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_adjustments
    ADD CONSTRAINT sales_order_adjustments_order_id_fkey FOREIGN KEY (order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: sales_order_adjustments sales_order_adjustments_order_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_adjustments
    ADD CONSTRAINT sales_order_adjustments_order_item_id_fkey FOREIGN KEY (order_item_id) REFERENCES oryh.sales_order_items(id);


--
-- Name: sales_order_item_attributions sales_order_item_attributions_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_item_attributions
    ADD CONSTRAINT sales_order_item_attributions_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: sales_order_item_attributions sales_order_item_attributions_order_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_item_attributions
    ADD CONSTRAINT sales_order_item_attributions_order_item_id_fkey FOREIGN KEY (order_item_id) REFERENCES oryh.sales_order_items(id);


--
-- Name: sales_order_item_attributions sales_order_item_attributions_same_tenant_fk; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_item_attributions
    ADD CONSTRAINT sales_order_item_attributions_same_tenant_fk FOREIGN KEY (tenant_id, order_item_id) REFERENCES oryh.sales_order_items(tenant_id, id);


--
-- Name: sales_order_item_attributions sales_order_item_attributions_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_item_attributions
    ADD CONSTRAINT sales_order_item_attributions_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: sales_order_items sales_order_items_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_items
    ADD CONSTRAINT sales_order_items_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: sales_order_items sales_order_items_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_items
    ADD CONSTRAINT sales_order_items_order_id_fkey FOREIGN KEY (order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: sales_order_items sales_order_items_original_order_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_items
    ADD CONSTRAINT sales_order_items_original_order_item_id_fkey FOREIGN KEY (original_order_item_id) REFERENCES oryh.sales_order_items(id);


--
-- Name: sales_order_items sales_order_items_price_rule_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_items
    ADD CONSTRAINT sales_order_items_price_rule_id_fkey FOREIGN KEY (price_rule_id) REFERENCES oryh.price_rules(id);


--
-- Name: sales_order_items sales_order_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_items
    ADD CONSTRAINT sales_order_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: sales_order_items sales_order_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_order_items
    ADD CONSTRAINT sales_order_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: sales_orders sales_orders_billing_account_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_billing_account_id_fkey FOREIGN KEY (billing_account_id) REFERENCES oryh.billing_accounts(id);


--
-- Name: sales_orders sales_orders_contract_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_contract_id_fkey FOREIGN KEY (contract_id) REFERENCES oryh.contracts(id);


--
-- Name: sales_orders sales_orders_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: sales_orders sales_orders_customer_identity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_customer_identity_id_fkey FOREIGN KEY (customer_identity_id) REFERENCES oryh.customer_identities(id);


--
-- Name: sales_orders sales_orders_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: sales_orders sales_orders_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: sales_orders sales_orders_original_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_original_order_id_fkey FOREIGN KEY (original_order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: sales_orders sales_orders_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: sales_orders sales_orders_quotation_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_quotation_id_fkey FOREIGN KEY (quotation_id) REFERENCES oryh.sales_quotations(id);


--
-- Name: sales_orders sales_orders_store_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_store_id_fkey FOREIGN KEY (store_id) REFERENCES oryh.stores(id);


--
-- Name: sales_orders sales_orders_supersedes_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_orders
    ADD CONSTRAINT sales_orders_supersedes_order_id_fkey FOREIGN KEY (supersedes_order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: sales_quotation_adjustments sales_quotation_adjustments_quotation_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_adjustments
    ADD CONSTRAINT sales_quotation_adjustments_quotation_id_fkey FOREIGN KEY (quotation_id) REFERENCES oryh.sales_quotations(id);


--
-- Name: sales_quotation_adjustments sales_quotation_adjustments_quotation_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_adjustments
    ADD CONSTRAINT sales_quotation_adjustments_quotation_item_id_fkey FOREIGN KEY (quotation_item_id) REFERENCES oryh.sales_quotation_items(id);


--
-- Name: sales_quotation_items sales_quotation_items_attachment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_items
    ADD CONSTRAINT sales_quotation_items_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES oryh.attachments(id);


--
-- Name: sales_quotation_items sales_quotation_items_price_rule_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_items
    ADD CONSTRAINT sales_quotation_items_price_rule_id_fkey FOREIGN KEY (price_rule_id) REFERENCES oryh.price_rules(id);


--
-- Name: sales_quotation_items sales_quotation_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_items
    ADD CONSTRAINT sales_quotation_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: sales_quotation_items sales_quotation_items_quotation_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_items
    ADD CONSTRAINT sales_quotation_items_quotation_id_fkey FOREIGN KEY (quotation_id) REFERENCES oryh.sales_quotations(id);


--
-- Name: sales_quotation_items sales_quotation_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotation_items
    ADD CONSTRAINT sales_quotation_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: sales_quotations sales_quotations_customer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotations
    ADD CONSTRAINT sales_quotations_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES oryh.customers(id);


--
-- Name: sales_quotations sales_quotations_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotations
    ADD CONSTRAINT sales_quotations_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: sales_quotations sales_quotations_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotations
    ADD CONSTRAINT sales_quotations_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES oryh.opportunities(id);


--
-- Name: sales_quotations sales_quotations_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotations
    ADD CONSTRAINT sales_quotations_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: sales_quotations sales_quotations_revision_of_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.sales_quotations
    ADD CONSTRAINT sales_quotations_revision_of_id_fkey FOREIGN KEY (revision_of_id) REFERENCES oryh.sales_quotations(id);


--
-- Name: shipment_items shipment_items_inventory_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipment_items
    ADD CONSTRAINT shipment_items_inventory_item_id_fkey FOREIGN KEY (inventory_item_id) REFERENCES oryh.inventory_items(id);


--
-- Name: shipment_items shipment_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipment_items
    ADD CONSTRAINT shipment_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: shipment_items shipment_items_shipment_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipment_items
    ADD CONSTRAINT shipment_items_shipment_id_fkey FOREIGN KEY (shipment_id) REFERENCES oryh.shipments(id);


--
-- Name: shipment_items shipment_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipment_items
    ADD CONSTRAINT shipment_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: shipments shipments_picklist_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipments
    ADD CONSTRAINT shipments_picklist_id_fkey FOREIGN KEY (picklist_id) REFERENCES oryh.picklists(id);


--
-- Name: shipments shipments_purchase_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipments
    ADD CONSTRAINT shipments_purchase_order_id_fkey FOREIGN KEY (purchase_order_id) REFERENCES oryh.purchase_orders(id);


--
-- Name: shipments shipments_sales_order_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.shipments
    ADD CONSTRAINT shipments_sales_order_id_fkey FOREIGN KEY (sales_order_id) REFERENCES oryh.sales_orders(id);


--
-- Name: statement_layout_rows statement_layout_rows_layout_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.statement_layout_rows
    ADD CONSTRAINT statement_layout_rows_layout_id_fkey FOREIGN KEY (layout_id) REFERENCES oryh.statement_layouts(id) ON DELETE CASCADE;


--
-- Name: stock_transfer_items stock_transfer_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfer_items
    ADD CONSTRAINT stock_transfer_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: stock_transfer_items stock_transfer_items_same_tenant_fk; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfer_items
    ADD CONSTRAINT stock_transfer_items_same_tenant_fk FOREIGN KEY (tenant_id, transfer_id) REFERENCES oryh.stock_transfers(tenant_id, id);


--
-- Name: stock_transfer_items stock_transfer_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfer_items
    ADD CONSTRAINT stock_transfer_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: stock_transfer_items stock_transfer_items_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfer_items
    ADD CONSTRAINT stock_transfer_items_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: stock_transfer_items stock_transfer_items_transfer_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfer_items
    ADD CONSTRAINT stock_transfer_items_transfer_id_fkey FOREIGN KEY (transfer_id) REFERENCES oryh.stock_transfers(id);


--
-- Name: stock_transfer_items stock_transfer_items_transfer_request_item_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfer_items
    ADD CONSTRAINT stock_transfer_items_transfer_request_item_id_fkey FOREIGN KEY (transfer_request_item_id) REFERENCES oryh.transfer_request_items(id);


--
-- Name: stock_transfers stock_transfers_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfers
    ADD CONSTRAINT stock_transfers_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: stock_transfers stock_transfers_from_facility_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfers
    ADD CONSTRAINT stock_transfers_from_facility_id_fkey FOREIGN KEY (from_facility_id) REFERENCES oryh.facilities(id);


--
-- Name: stock_transfers stock_transfers_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfers
    ADD CONSTRAINT stock_transfers_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: stock_transfers stock_transfers_to_facility_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfers
    ADD CONSTRAINT stock_transfers_to_facility_id_fkey FOREIGN KEY (to_facility_id) REFERENCES oryh.facilities(id);


--
-- Name: stock_transfers stock_transfers_transfer_request_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stock_transfers
    ADD CONSTRAINT stock_transfers_transfer_request_id_fkey FOREIGN KEY (transfer_request_id) REFERENCES oryh.transfer_requests(id);


--
-- Name: store_daily_reports store_daily_reports_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_daily_reports
    ADD CONSTRAINT store_daily_reports_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: store_daily_reports store_daily_reports_store_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_daily_reports
    ADD CONSTRAINT store_daily_reports_store_id_fkey FOREIGN KEY (store_id) REFERENCES oryh.stores(id);


--
-- Name: store_daily_reports store_daily_reports_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_daily_reports
    ADD CONSTRAINT store_daily_reports_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: store_facilities store_facilities_facility_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_facilities
    ADD CONSTRAINT store_facilities_facility_id_fkey FOREIGN KEY (facility_id) REFERENCES oryh.facilities(id);


--
-- Name: store_facilities store_facilities_store_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_facilities
    ADD CONSTRAINT store_facilities_store_id_fkey FOREIGN KEY (store_id) REFERENCES oryh.stores(id);


--
-- Name: store_group_members store_group_members_store_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_group_members
    ADD CONSTRAINT store_group_members_store_id_fkey FOREIGN KEY (store_id) REFERENCES oryh.stores(id);


--
-- Name: store_group_members store_group_members_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.store_group_members
    ADD CONSTRAINT store_group_members_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: stores stores_sales_channel_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stores
    ADD CONSTRAINT stores_sales_channel_id_fkey FOREIGN KEY (sales_channel_id) REFERENCES oryh.sales_channels(id);


--
-- Name: stores stores_territory_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.stores
    ADD CONSTRAINT stores_territory_id_fkey FOREIGN KEY (territory_id) REFERENCES oryh.territories(id);


--
-- Name: supplier_products supplier_products_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.supplier_products
    ADD CONSTRAINT supplier_products_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: supplier_products supplier_products_vendor_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.supplier_products
    ADD CONSTRAINT supplier_products_vendor_id_fkey FOREIGN KEY (vendor_id) REFERENCES oryh.vendors(id);


--
-- Name: tenant_skill_assignments tenant_skill_assignments_skill_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.tenant_skill_assignments
    ADD CONSTRAINT tenant_skill_assignments_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES oryh.tenant_skills(id) ON DELETE CASCADE;


--
-- Name: territories territories_manager_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territories
    ADD CONSTRAINT territories_manager_employee_id_fkey FOREIGN KEY (manager_employee_id) REFERENCES oryh.employees(id);


--
-- Name: territories territories_parent_territory_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territories
    ADD CONSTRAINT territories_parent_territory_id_fkey FOREIGN KEY (parent_territory_id) REFERENCES oryh.territories(id);


--
-- Name: territory_geos territory_geos_geo_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territory_geos
    ADD CONSTRAINT territory_geos_geo_id_fkey FOREIGN KEY (geo_id) REFERENCES oryh.geos(id);


--
-- Name: territory_geos territory_geos_territory_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territory_geos
    ADD CONSTRAINT territory_geos_territory_id_fkey FOREIGN KEY (territory_id) REFERENCES oryh.territories(id);


--
-- Name: territory_members territory_members_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territory_members
    ADD CONSTRAINT territory_members_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: territory_members territory_members_territory_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.territory_members
    ADD CONSTRAINT territory_members_territory_id_fkey FOREIGN KEY (territory_id) REFERENCES oryh.territories(id);


--
-- Name: timesheet_entries timesheet_entries_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.timesheet_entries
    ADD CONSTRAINT timesheet_entries_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: timesheet_entries timesheet_entries_header_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.timesheet_entries
    ADD CONSTRAINT timesheet_entries_header_id_fkey FOREIGN KEY (header_id) REFERENCES oryh.timesheet_headers(id);


--
-- Name: timesheet_entries timesheet_entries_project_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.timesheet_entries
    ADD CONSTRAINT timesheet_entries_project_id_fkey FOREIGN KEY (project_id) REFERENCES oryh.projects(id);


--
-- Name: timesheet_entries timesheet_entries_task_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.timesheet_entries
    ADD CONSTRAINT timesheet_entries_task_id_fkey FOREIGN KEY (task_id) REFERENCES oryh.project_tasks(id);


--
-- Name: timesheet_headers timesheet_headers_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.timesheet_headers
    ADD CONSTRAINT timesheet_headers_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: todos todos_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.todos
    ADD CONSTRAINT todos_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: transfer_request_items transfer_request_items_product_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_request_items
    ADD CONSTRAINT transfer_request_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES oryh.products(id);


--
-- Name: transfer_request_items transfer_request_items_request_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_request_items
    ADD CONSTRAINT transfer_request_items_request_id_fkey FOREIGN KEY (request_id) REFERENCES oryh.transfer_requests(id);


--
-- Name: transfer_request_items transfer_request_items_same_tenant_fk; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_request_items
    ADD CONSTRAINT transfer_request_items_same_tenant_fk FOREIGN KEY (tenant_id, request_id) REFERENCES oryh.transfer_requests(tenant_id, id);


--
-- Name: transfer_request_items transfer_request_items_sku_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_request_items
    ADD CONSTRAINT transfer_request_items_sku_id_fkey FOREIGN KEY (sku_id) REFERENCES oryh.product_skus(id);


--
-- Name: transfer_request_items transfer_request_items_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_request_items
    ADD CONSTRAINT transfer_request_items_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: transfer_requests transfer_requests_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_requests
    ADD CONSTRAINT transfer_requests_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: transfer_requests transfer_requests_from_facility_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_requests
    ADD CONSTRAINT transfer_requests_from_facility_id_fkey FOREIGN KEY (from_facility_id) REFERENCES oryh.facilities(id);


--
-- Name: transfer_requests transfer_requests_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_requests
    ADD CONSTRAINT transfer_requests_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: transfer_requests transfer_requests_to_facility_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.transfer_requests
    ADD CONSTRAINT transfer_requests_to_facility_id_fkey FOREIGN KEY (to_facility_id) REFERENCES oryh.facilities(id);


--
-- Name: user_sessions user_sessions_user_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.user_sessions
    ADD CONSTRAINT user_sessions_user_id_fkey FOREIGN KEY (user_id) REFERENCES oryh.users(id);


--
-- Name: users users_employee_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.users
    ADD CONSTRAINT users_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES oryh.employees(id);


--
-- Name: users users_tenant_id_fkey; Type: FK CONSTRAINT; Schema: oryh; Owner: -
--

ALTER TABLE ONLY oryh.users
    ADD CONSTRAINT users_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES oryh.tenants(id);


--
-- Name: accounting_periods; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.accounting_periods ENABLE ROW LEVEL SECURITY;

--
-- Name: accounting_settings; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.accounting_settings ENABLE ROW LEVEL SECURITY;

--
-- Name: activities; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.activities ENABLE ROW LEVEL SECURITY;

--
-- Name: api_keys; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.api_keys ENABLE ROW LEVEL SECURITY;

--
-- Name: approval_records; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.approval_records ENABLE ROW LEVEL SECURITY;

--
-- Name: attachments; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.attachments ENABLE ROW LEVEL SECURITY;

--
-- Name: audit_logs; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.audit_logs ENABLE ROW LEVEL SECURITY;

--
-- Name: api_keys auth_lookup; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY auth_lookup ON oryh.api_keys FOR SELECT USING (true);


--
-- Name: users auth_lookup; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY auth_lookup ON oryh.users FOR SELECT USING (true);


--
-- Name: billing_account_entries; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.billing_account_entries ENABLE ROW LEVEL SECURITY;

--
-- Name: billing_accounts; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.billing_accounts ENABLE ROW LEVEL SECURITY;

--
-- Name: bills_of_materials; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.bills_of_materials ENABLE ROW LEVEL SECURITY;

--
-- Name: bom_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.bom_items ENABLE ROW LEVEL SECURITY;

--
-- Name: budget_change_lines; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.budget_change_lines ENABLE ROW LEVEL SECURITY;

--
-- Name: budget_changes; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.budget_changes ENABLE ROW LEVEL SECURITY;

--
-- Name: budget_entries; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.budget_entries ENABLE ROW LEVEL SECURITY;

--
-- Name: budget_lines; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.budget_lines ENABLE ROW LEVEL SECURITY;

--
-- Name: budgets; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.budgets ENABLE ROW LEVEL SECURITY;

--
-- Name: business_object_links; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.business_object_links ENABLE ROW LEVEL SECURITY;

--
-- Name: business_objects; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.business_objects ENABLE ROW LEVEL SECURITY;

--
-- Name: business_rules; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.business_rules ENABLE ROW LEVEL SECURITY;

--
-- Name: campaign_members; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.campaign_members ENABLE ROW LEVEL SECURITY;

--
-- Name: campaigns; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.campaigns ENABLE ROW LEVEL SECURITY;

--
-- Name: capabilities; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.capabilities ENABLE ROW LEVEL SECURITY;

--
-- Name: communication_events; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.communication_events ENABLE ROW LEVEL SECURITY;

--
-- Name: contract_documents; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.contract_documents ENABLE ROW LEVEL SECURITY;

--
-- Name: contract_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.contract_items ENABLE ROW LEVEL SECURITY;

--
-- Name: contract_terms; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.contract_terms ENABLE ROW LEVEL SECURITY;

--
-- Name: contracts; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.contracts ENABLE ROW LEVEL SECURITY;

--
-- Name: cost_centers; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.cost_centers ENABLE ROW LEVEL SECURITY;

--
-- Name: customer_contacts; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.customer_contacts ENABLE ROW LEVEL SECURITY;

--
-- Name: customer_identities; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.customer_identities ENABLE ROW LEVEL SECURITY;

--
-- Name: customer_identity_links; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.customer_identity_links ENABLE ROW LEVEL SECURITY;

--
-- Name: customer_products; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.customer_products ENABLE ROW LEVEL SECURITY;

--
-- Name: customer_relations; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.customer_relations ENABLE ROW LEVEL SECURITY;

--
-- Name: customer_statement_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.customer_statement_items ENABLE ROW LEVEL SECURITY;

--
-- Name: customer_statements; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.customer_statements ENABLE ROW LEVEL SECURITY;

--
-- Name: customers; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.customers ENABLE ROW LEVEL SECURITY;

--
-- Name: document_parties; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.document_parties ENABLE ROW LEVEL SECURITY;

--
-- Name: employee_leaves; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.employee_leaves ENABLE ROW LEVEL SECURITY;

--
-- Name: employees; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.employees ENABLE ROW LEVEL SECURITY;

--
-- Name: event_participants; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.event_participants ENABLE ROW LEVEL SECURITY;

--
-- Name: events; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.events ENABLE ROW LEVEL SECURITY;

--
-- Name: exchange_rates; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.exchange_rates ENABLE ROW LEVEL SECURITY;

--
-- Name: expense_claims; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.expense_claims ENABLE ROW LEVEL SECURITY;

--
-- Name: expense_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.expense_items ENABLE ROW LEVEL SECURITY;

--
-- Name: external_document_links; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.external_document_links ENABLE ROW LEVEL SECURITY;

--
-- Name: external_product_maps; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.external_product_maps ENABLE ROW LEVEL SECURITY;

--
-- Name: facilities; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.facilities ENABLE ROW LEVEL SECURITY;

--
-- Name: fin_account_transactions; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.fin_account_transactions ENABLE ROW LEVEL SECURITY;

--
-- Name: fin_accounts; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.fin_accounts ENABLE ROW LEVEL SECURITY;

--
-- Name: flow_runs; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.flow_runs ENABLE ROW LEVEL SECURITY;

--
-- Name: flow_subscriptions; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.flow_subscriptions ENABLE ROW LEVEL SECURITY;

--
-- Name: geos; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.geos ENABLE ROW LEVEL SECURITY;

--
-- Name: inventory_item_details; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.inventory_item_details ENABLE ROW LEVEL SECURITY;

--
-- Name: inventory_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.inventory_items ENABLE ROW LEVEL SECURITY;

--
-- Name: invoice_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.invoice_items ENABLE ROW LEVEL SECURITY;

--
-- Name: invoice_offsets; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.invoice_offsets ENABLE ROW LEVEL SECURITY;

--
-- Name: invoices; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.invoices ENABLE ROW LEVEL SECURITY;

--
-- Name: journal_entries; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.journal_entries ENABLE ROW LEVEL SECURITY;

--
-- Name: journal_lines; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.journal_lines ENABLE ROW LEVEL SECURITY;

--
-- Name: leads; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.leads ENABLE ROW LEVEL SECURITY;

--
-- Name: ledger_accounts; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.ledger_accounts ENABLE ROW LEVEL SECURITY;

--
-- Name: ledger_waivers; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.ledger_waivers ENABLE ROW LEVEL SECURITY;

--
-- Name: object_type_definitions; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.object_type_definitions ENABLE ROW LEVEL SECURITY;

--
-- Name: opportunities; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.opportunities ENABLE ROW LEVEL SECURITY;

--
-- Name: opportunity_contacts; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.opportunity_contacts ENABLE ROW LEVEL SECURITY;

--
-- Name: opportunity_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.opportunity_items ENABLE ROW LEVEL SECURITY;

--
-- Name: pay_histories; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.pay_histories ENABLE ROW LEVEL SECURITY;

--
-- Name: payment_applications; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.payment_applications ENABLE ROW LEVEL SECURITY;

--
-- Name: payments; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.payments ENABLE ROW LEVEL SECURITY;

--
-- Name: picklist_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.picklist_items ENABLE ROW LEVEL SECURITY;

--
-- Name: picklists; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.picklists ENABLE ROW LEVEL SECURITY;

--
-- Name: flow_runs platform_update; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY platform_update ON oryh.flow_runs FOR UPDATE USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: flow_subscriptions platform_update; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY platform_update ON oryh.flow_subscriptions FOR UPDATE USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: flow_runs platform_write; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY platform_write ON oryh.flow_runs FOR INSERT WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: flow_subscriptions platform_write; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY platform_write ON oryh.flow_subscriptions FOR INSERT WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: price_rules; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.price_rules ENABLE ROW LEVEL SECURITY;

--
-- Name: product_categories; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.product_categories ENABLE ROW LEVEL SECURITY;

--
-- Name: product_classifications; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.product_classifications ENABLE ROW LEVEL SECURITY;

--
-- Name: product_images; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.product_images ENABLE ROW LEVEL SECURITY;

--
-- Name: product_prices; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.product_prices ENABLE ROW LEVEL SECURITY;

--
-- Name: product_skus; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.product_skus ENABLE ROW LEVEL SECURITY;

--
-- Name: products; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.products ENABLE ROW LEVEL SECURITY;

--
-- Name: project_baselines; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.project_baselines ENABLE ROW LEVEL SECURITY;

--
-- Name: project_issues; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.project_issues ENABLE ROW LEVEL SECURITY;

--
-- Name: project_milestones; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.project_milestones ENABLE ROW LEVEL SECURITY;

--
-- Name: project_reports; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.project_reports ENABLE ROW LEVEL SECURITY;

--
-- Name: project_task_dependencies; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.project_task_dependencies ENABLE ROW LEVEL SECURITY;

--
-- Name: project_tasks; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.project_tasks ENABLE ROW LEVEL SECURITY;

--
-- Name: projects; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.projects ENABLE ROW LEVEL SECURITY;

--
-- Name: purchase_order_adjustments; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.purchase_order_adjustments ENABLE ROW LEVEL SECURITY;

--
-- Name: purchase_order_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.purchase_order_items ENABLE ROW LEVEL SECURITY;

--
-- Name: purchase_orders; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.purchase_orders ENABLE ROW LEVEL SECURITY;

--
-- Name: purchase_request_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.purchase_request_items ENABLE ROW LEVEL SECURITY;

--
-- Name: purchase_requests; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.purchase_requests ENABLE ROW LEVEL SECURITY;

--
-- Name: resource_bookings; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.resource_bookings ENABLE ROW LEVEL SECURITY;

--
-- Name: resources; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.resources ENABLE ROW LEVEL SECURITY;

--
-- Name: roles; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.roles ENABLE ROW LEVEL SECURITY;

--
-- Name: sales_channels; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.sales_channels ENABLE ROW LEVEL SECURITY;

--
-- Name: sales_order_adjustments; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.sales_order_adjustments ENABLE ROW LEVEL SECURITY;

--
-- Name: sales_order_item_attributions; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.sales_order_item_attributions ENABLE ROW LEVEL SECURITY;

--
-- Name: sales_order_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.sales_order_items ENABLE ROW LEVEL SECURITY;

--
-- Name: sales_orders; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.sales_orders ENABLE ROW LEVEL SECURITY;

--
-- Name: sales_quotation_adjustments; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.sales_quotation_adjustments ENABLE ROW LEVEL SECURITY;

--
-- Name: sales_quotation_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.sales_quotation_items ENABLE ROW LEVEL SECURITY;

--
-- Name: sales_quotations; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.sales_quotations ENABLE ROW LEVEL SECURITY;

--
-- Name: shipment_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.shipment_items ENABLE ROW LEVEL SECURITY;

--
-- Name: shipments; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.shipments ENABLE ROW LEVEL SECURITY;

--
-- Name: statement_layout_rows; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.statement_layout_rows ENABLE ROW LEVEL SECURITY;

--
-- Name: statement_layouts; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.statement_layouts ENABLE ROW LEVEL SECURITY;

--
-- Name: stock_transfer_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.stock_transfer_items ENABLE ROW LEVEL SECURITY;

--
-- Name: stock_transfers; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.stock_transfers ENABLE ROW LEVEL SECURITY;

--
-- Name: store_daily_reports; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.store_daily_reports ENABLE ROW LEVEL SECURITY;

--
-- Name: store_facilities; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.store_facilities ENABLE ROW LEVEL SECURITY;

--
-- Name: store_group_members; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.store_group_members ENABLE ROW LEVEL SECURITY;

--
-- Name: stores; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.stores ENABLE ROW LEVEL SECURITY;

--
-- Name: supplier_products; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.supplier_products ENABLE ROW LEVEL SECURITY;

--
-- Name: api_keys tenant_insert; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_insert ON oryh.api_keys FOR INSERT WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: users tenant_insert; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_insert ON oryh.users FOR INSERT WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: accounting_periods tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.accounting_periods USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: accounting_settings tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.accounting_settings USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: activities tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.activities USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: approval_records tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.approval_records USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: attachments tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.attachments USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: audit_logs tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.audit_logs USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: billing_account_entries tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.billing_account_entries USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: billing_accounts tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.billing_accounts USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: bills_of_materials tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.bills_of_materials USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: bom_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.bom_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: budget_change_lines tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.budget_change_lines USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: budget_changes tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.budget_changes USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: budget_entries tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.budget_entries USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: budget_lines tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.budget_lines USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: budgets tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.budgets USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: business_object_links tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.business_object_links USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: business_objects tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.business_objects USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: business_rules tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.business_rules USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: campaign_members tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.campaign_members USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: campaigns tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.campaigns USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: capabilities tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.capabilities USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: communication_events tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.communication_events USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: contract_documents tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.contract_documents USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: contract_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.contract_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: contract_terms tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.contract_terms USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: contracts tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.contracts USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: cost_centers tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.cost_centers USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: customer_contacts tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.customer_contacts USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: customer_identities tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.customer_identities USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: customer_identity_links tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.customer_identity_links USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: customer_products tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.customer_products USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: customer_relations tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.customer_relations USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: customer_statement_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.customer_statement_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: customer_statements tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.customer_statements USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: customers tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.customers USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: document_parties tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.document_parties USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: employee_leaves tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.employee_leaves USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: employees tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.employees USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: event_participants tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.event_participants USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: events tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.events USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: exchange_rates tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.exchange_rates USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: expense_claims tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.expense_claims USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: expense_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.expense_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: external_document_links tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.external_document_links USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: external_product_maps tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.external_product_maps USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: facilities tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.facilities USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: fin_account_transactions tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.fin_account_transactions USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: fin_accounts tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.fin_accounts USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: geos tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.geos USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: inventory_item_details tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.inventory_item_details USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: inventory_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.inventory_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: invoice_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.invoice_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: invoice_offsets tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.invoice_offsets USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: invoices tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.invoices USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: journal_entries tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.journal_entries USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: journal_lines tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.journal_lines USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: leads tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.leads USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: ledger_accounts tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.ledger_accounts USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: ledger_waivers tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.ledger_waivers USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: object_type_definitions tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.object_type_definitions USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: opportunities tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.opportunities USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: opportunity_contacts tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.opportunity_contacts USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: opportunity_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.opportunity_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: pay_histories tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.pay_histories USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: payment_applications tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.payment_applications USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: payments tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.payments USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: picklist_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.picklist_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: picklists tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.picklists USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: price_rules tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.price_rules USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: product_categories tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.product_categories USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: product_classifications tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.product_classifications USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: product_images tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.product_images USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: product_prices tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.product_prices USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: product_skus tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.product_skus USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: products tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.products USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: project_baselines tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.project_baselines USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: project_issues tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.project_issues USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: project_milestones tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.project_milestones USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: project_reports tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.project_reports USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: project_task_dependencies tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.project_task_dependencies USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: project_tasks tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.project_tasks USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: projects tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.projects USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: purchase_order_adjustments tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.purchase_order_adjustments USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: purchase_order_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.purchase_order_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: purchase_orders tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.purchase_orders USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: purchase_request_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.purchase_request_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: purchase_requests tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.purchase_requests USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: resource_bookings tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.resource_bookings USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: resources tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.resources USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: roles tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.roles USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: sales_channels tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.sales_channels USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: sales_order_adjustments tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.sales_order_adjustments USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: sales_order_item_attributions tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.sales_order_item_attributions USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: sales_order_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.sales_order_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: sales_orders tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.sales_orders USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: sales_quotation_adjustments tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.sales_quotation_adjustments USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: sales_quotation_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.sales_quotation_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: sales_quotations tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.sales_quotations USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: shipment_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.shipment_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: shipments tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.shipments USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: statement_layout_rows tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.statement_layout_rows USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: statement_layouts tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.statement_layouts USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: stock_transfer_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.stock_transfer_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: stock_transfers tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.stock_transfers USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: store_daily_reports tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.store_daily_reports USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: store_facilities tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.store_facilities USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: store_group_members tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.store_group_members USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: stores tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.stores USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: supplier_products tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.supplier_products USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: tenant_skill_assignments tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.tenant_skill_assignments USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: tenant_skills tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.tenant_skills USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: territories tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.territories USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: territory_geos tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.territory_geos USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: territory_members tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.territory_members USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: timesheet_entries tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.timesheet_entries USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: timesheet_headers tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.timesheet_headers USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: todos tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.todos USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: transfer_request_items tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.transfer_request_items USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: transfer_requests tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.transfer_requests USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: type_options tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.type_options USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: vendors tenant_isolation; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_isolation ON oryh.vendors USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK (((tenant_id)::text = current_setting('app.tenant_id'::text, true)));


--
-- Name: flow_runs tenant_read; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_read ON oryh.flow_runs FOR SELECT USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: flow_subscriptions tenant_read; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_read ON oryh.flow_subscriptions FOR SELECT USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: tenant_skill_assignments; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.tenant_skill_assignments ENABLE ROW LEVEL SECURITY;

--
-- Name: tenant_skills; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.tenant_skills ENABLE ROW LEVEL SECURITY;

--
-- Name: api_keys tenant_update; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_update ON oryh.api_keys FOR UPDATE USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: users tenant_update; Type: POLICY; Schema: oryh; Owner: -
--

CREATE POLICY tenant_update ON oryh.users FOR UPDATE USING ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text))) WITH CHECK ((((tenant_id)::text = current_setting('app.tenant_id'::text, true)) OR (current_setting('app.is_platform_admin'::text, true) = 'on'::text)));


--
-- Name: territories; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.territories ENABLE ROW LEVEL SECURITY;

--
-- Name: territory_geos; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.territory_geos ENABLE ROW LEVEL SECURITY;

--
-- Name: territory_members; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.territory_members ENABLE ROW LEVEL SECURITY;

--
-- Name: timesheet_entries; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.timesheet_entries ENABLE ROW LEVEL SECURITY;

--
-- Name: timesheet_headers; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.timesheet_headers ENABLE ROW LEVEL SECURITY;

--
-- Name: todos; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.todos ENABLE ROW LEVEL SECURITY;

--
-- Name: transfer_request_items; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.transfer_request_items ENABLE ROW LEVEL SECURITY;

--
-- Name: transfer_requests; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.transfer_requests ENABLE ROW LEVEL SECURITY;

--
-- Name: type_options; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.type_options ENABLE ROW LEVEL SECURITY;

--
-- Name: users; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.users ENABLE ROW LEVEL SECURITY;

--
-- Name: vendors; Type: ROW SECURITY; Schema: oryh; Owner: -
--

ALTER TABLE oryh.vendors ENABLE ROW LEVEL SECURITY;

--
-- PostgreSQL database dump complete
--


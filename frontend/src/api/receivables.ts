// Aging and customer statements (plan docs/plans/statements-and-aging-2026-11-30.md).
// Read-only in the console: the server states the facts; generating, sending
// and recording a customer's answer are the agent's (oryh-receivables).
// Aging and drift return untyped JSON, so the shapes read here are declared here.
import { apiRequest } from "./client";
import type { components } from "./schema";

export type AgingSide = "receivable" | "payable";

export type AgingDocument = {
  type: string;
  id: string;
  number: string | null;
  title: string | null;
  status: string | null;
  date: string | null;
  due_date: string | null;
  days_past_due: number | null;
  bucket: string;
  billed: number;
  settled: number;
  outstanding: number;
  direction?: string;
};

export type AgingParty = {
  party_type: string;
  party_id: string;
  name: string | null;
  totals: Record<string, number>;
  oldest_days_past_due: number | null;
  documents?: AgingDocument[];
};

export type Aging = {
  side: AgingSide;
  as_of: string;
  buckets: string[];
  currencies: { currency: string; totals: Record<string, number>; parties: AgingParty[] }[];
  credits_omitted: boolean;
  omitted: string[];
  orders: boolean;
  basis: string;
};

export type CustomerStatement = components["schemas"]["CustomerStatementRead"];

type DriftLine = {
  line_no?: number;
  entity_type: string;
  entity_id: string;
  reference: string | null;
  description?: string | null;
  occurred_on: string;
};

export type StatementDrift = {
  statement_id: string;
  statement_no: string;
  status: string;
  currency: string;
  period_start: string;
  period_end: string;
  generated_at: string | null;
  frozen: { opening_balance: number; closing_balance: number };
  now: { opening_balance: number; closing_balance: number };
  difference: { opening: number; closing: number };
  added: (DriftLine & { charge: number; credit: number; recorded_at: string | null; recorded_after_generation: boolean })[];
  removed: (DriftLine & { charge: number; credit: number; state_now: Record<string, unknown> })[];
  changed: (DriftLine & { was: { occurred_on: string; amount: number }; now: { occurred_on: string; amount: number } })[];
  // null: this reader cannot verify the book behind the statement
  has_drift: boolean | null;
  basis: string;
};

export function getAging(side: AgingSide, asOf: string, orders = false): Promise<Aging> {
  const search = new URLSearchParams({ side, as_of: asOf });
  if (orders) search.set("orders", "true");
  return apiRequest<Aging>(`/api/v1/aging?${search.toString()}`);
}

export function listCustomerStatements(): Promise<CustomerStatement[]> {
  return apiRequest<CustomerStatement[]>("/api/v1/customer-statements?with_drift=true");
}

export function getCustomerStatement(id: string): Promise<CustomerStatement> {
  return apiRequest<CustomerStatement>(`/api/v1/customer-statements/${encodeURIComponent(id)}`);
}

export function getStatementDrift(id: string): Promise<StatementDrift> {
  return apiRequest<StatementDrift>(`/api/v1/customer-statements/${encodeURIComponent(id)}/drift`);
}

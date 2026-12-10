import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LanguageProvider } from "../i18n";
import { StatementsPage } from "./StatementsPage";

const api = vi.hoisted(() => ({
  getIncomeStatement: vi.fn(),
  getBalanceSheet: vi.fn(),
  getCashSummary: vi.fn(),
  getAccountLedger: vi.fn(),
}));
vi.mock("../api/statements", async () => ({
  ...(await vi.importActual<typeof import("../api/statements")>("../api/statements")),
  ...api,
}));
const receivables = vi.hoisted(() => ({
  getAging: vi.fn(),
  listCustomerStatements: vi.fn(),
  getCustomerStatement: vi.fn(),
  getStatementDrift: vi.fn(),
}));
vi.mock("../api/receivables", () => receivables);

const provisional = {
  currency: "CNY",
  period_status: { open_months: ["2026-03-01"], closed_months: [] },
  drafts: 1,
  coverage: [{ period: "2026-03-01", missing: 3, stale: 0 }],
  layout: null,
};

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <LanguageProvider defaultLanguage="en">
        <MemoryRouter><StatementsPage /></MemoryRouter>
      </LanguageProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.setItem("oryh.console.language", "en");
  api.getIncomeStatement.mockResolvedValue({
    ...provisional,
    date_from: "2026-03-01", date_to: "2026-03-31",
    compare: { date_from: "2026-02-01", date_to: "2026-02-28" },
    sections: [
      { key: "income", label: "Income", total: 5000, compare: 1000, change: 4000, change_ratio: 4,
        rows: [{ ledger_account_id: "acc-sales", account_code: "6001", name: "Sales", depth: 0, summary: false,
                 amount: 5000, compare: 1000, change: 4000, change_ratio: 4 }] },
      { key: "expense", label: "Expenses", total: 2000, compare: 0, change: 2000, change_ratio: null, rows: [] },
    ],
    result: { amount: 3000, compare: 1000, change: 2000, change_ratio: 2 },
  });
  api.getAccountLedger.mockResolvedValue({
    ledger_account_id: "acc-sales", account_code: "6001", opening: 0, closing: -5000, total_lines: 1,
    lines: [{ posting_date: "2026-03-05", entry_no: "JE-0007", description: "March sales", debit: 0, credit: 5000,
              balance: -5000 }],
  });
  api.getBalanceSheet.mockResolvedValue({
    ...provisional,
    as_of: "2026-03-31", compare: null,
    sections: [
      { key: "asset", label: "Assets", total: 10500, rows: [] },
      { key: "liability", label: "Liabilities", total: 0, rows: [] },
      { key: "equity", label: "Equity", total: 10500, rows: [],
        earnings_not_yet_closed: { key: "earnings_not_yet_closed", name: "Earnings not yet closed", amount: 500 } },
    ],
    totals: { assets: 10500, liabilities_and_equity: 10400 },
    balanced: false,
  });
  api.getCashSummary.mockResolvedValue({
    ...provisional,
    date_from: "2026-03-01", date_to: "2026-03-31", compare: null, basis: "Money into and out of the cash accounts.",
    cash_accounts: [], opening: 0, closing: 0, net_change: 0, sections: [],
    transfers: { count: 0, amount: 0 }, reconciled: true,
  });
});

afterEach(cleanup);

describe("StatementsPage", () => {
  it("says the figures are not final before showing them, and opens an account's ledger", async () => {
    const user = userEvent.setup();
    renderPage();
    const notice = await screen.findByText(/These figures are not final/);
    expect(notice.parentElement).toHaveTextContent("2026-03 not closed");
    expect(notice.parentElement).toHaveTextContent("1 draft entry left out");
    expect(notice.parentElement).toHaveTextContent("3 document(s) not in the book yet");
    expect(screen.getByText("Result (income − expenses)").closest("tr")).toHaveTextContent("3,000.00");
    const sales = screen.getByRole("button", { name: "6001 Sales" }).closest("tr");
    expect(sales).toHaveTextContent("5,000.00");
    expect(sales).toHaveTextContent("400.0%");
    expect(screen.getByText("Expenses").closest("tr")).toHaveTextContent("new");

    await user.click(screen.getByRole("button", { name: "6001 Sales" }));
    const ledger = await screen.findByRole("region", { name: "Account ledger" });
    expect(await within(ledger).findByText("JE-0007")).toBeInTheDocument();
    expect(api.getAccountLedger).toHaveBeenCalledWith("acc-sales", expect.stringMatching(/-01$/), expect.any(String));
  });

  it("states a balance sheet that does not balance as a defect", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole("tab", { name: "Balance sheet" }));
    expect(await screen.findByText(/Assets do not equal liabilities plus equity/)).toBeInTheDocument();
    expect(screen.getByText("Earnings not yet closed").closest("tr")).toHaveTextContent("500.00");
  });

  it("asks for cash accounts when none is marked", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole("tab", { name: "Cash summary" }));
    expect(await screen.findByText(/No ledger account is marked as a cash account yet/)).toBeInTheDocument();
  });

  it("shows aging as the server groups it, with a party's documents", async () => {
    const user = userEvent.setup();
    receivables.getAging.mockResolvedValue({
      side: "receivable", as_of: "2026-06-30", buckets: ["not_due", "1-30", "31-60", "61-90", "over_90"],
      currencies: [{
        currency: "CNY",
        totals: { not_due: 0, "1-30": 0, "31-60": 0, "61-90": 0, over_90: 500, no_due_date: 0, credits: -120, net: 380 },
        parties: [{
          party_type: "customer", party_id: "c-1", name: "Pacific Trading", oldest_days_past_due: 91,
          totals: { not_due: 0, "1-30": 0, "31-60": 0, "61-90": 0, over_90: 500, no_due_date: 0, credits: -120, net: 380 },
          documents: [{ type: "invoice", id: "i-1", number: "INV-0001", title: null, status: "issued", date: "2026-03-01",
                        due_date: "2026-03-31", days_past_due: 91, bucket: "over_90", billed: 500, settled: 0, outstanding: 500 }],
        }],
      }],
      credits_omitted: false, omitted: ["reimbursement"], basis: "Open documents as of the day.",
    });
    renderPage();
    await user.click(await screen.findByRole("tab", { name: "Aging" }));
    const party = await screen.findByRole("button", { name: "Pacific Trading" });
    const row = party.closest("tr");
    expect(row).toHaveTextContent("500.00");
    expect(row).toHaveTextContent("-120.00");
    expect(row).toHaveTextContent("380.00");
    expect(screen.getByRole("columnheader", { name: "Over 90 days" })).toBeInTheDocument();
    expect(screen.getByText(/Your access does not cover: reimbursement/)).toBeInTheDocument();
    expect(receivables.getAging).toHaveBeenCalledWith("receivable", expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/), false);

    await user.click(party);
    expect(await screen.findByText("INV-0001")).toBeInTheDocument();

    // counting orders settled directly is the reader's choice, passed to the server as asked
    await user.click(screen.getByRole("checkbox", { name: "Count orders settled directly (no invoice)" }));
    expect(receivables.getAging).toHaveBeenLastCalledWith("receivable", expect.any(String), true);
  });

  it("lists customer statements with a changed book flagged, and shows what changed without acting on it", async () => {
    const user = userEvent.setup();
    const statement = {
      id: "s-1", statement_no: "CS-0001", customer_id: "c-1", customer_name: "Pacific Trading", currency: "CNY",
      period_start: "2026-03-01", period_end: "2026-03-31", opening_balance: 0, charged_total: 1300, credited_total: 0,
      closing_balance: 1300, status: "confirmed", sent_via: "email to ap@pacific.example", sent_by: "agent",
      answered_by: "Ms Lin", answer: null, has_drift: true,
    };
    receivables.listCustomerStatements.mockResolvedValue([statement]);
    receivables.getCustomerStatement.mockResolvedValue({
      ...statement,
      items: [{ line_no: 1, occurred_on: "2026-03-05", entity_type: "invoice", entity_id: "i-1", reference: "INV-0001",
                description: null, due_date: "2026-04-04", charge: 1300, credit: 0, balance_after: 1300 }],
    });
    receivables.getStatementDrift.mockResolvedValue({
      statement_id: "s-1", statement_no: "CS-0001", status: "confirmed", currency: "CNY",
      period_start: "2026-03-01", period_end: "2026-03-31", generated_at: "2026-04-01T09:00:00Z",
      frozen: { opening_balance: 0, closing_balance: 1300 }, now: { opening_balance: 0, closing_balance: 750 },
      difference: { opening: 0, closing: -550 },
      added: [{ entity_type: "invoice", entity_id: "i-2", reference: "INV-0002", occurred_on: "2026-03-20", charge: 750,
                credit: 0, recorded_at: "2026-04-02T10:00:00Z", recorded_after_generation: true }],
      removed: [{ line_no: 1, entity_type: "invoice", entity_id: "i-1", reference: "INV-0001", occurred_on: "2026-03-05",
                  charge: 1300, credit: 0, state_now: { exists: true, status: "void", deleted: false } }],
      changed: [], has_drift: true, basis: "The book now, read the way the statement was.",
    });
    renderPage();
    await user.click(await screen.findByRole("tab", { name: "Customer statements" }));
    const number = await screen.findByRole("button", { name: "CS-0001" });
    expect(number.closest("tr")).toHaveTextContent("Changed since frozen");
    expect(receivables.listCustomerStatements).toHaveBeenCalled();

    await user.click(number);
    const panel = await screen.findByRole("region", { name: "Customer statement" });
    expect(await within(panel).findByText(/Closing was 1,300.00 when frozen, 750.00 now, a difference of -550.00/)).toBeInTheDocument();
    expect(within(panel).getByText("Recorded after generation")).toBeInTheDocument();
    expect(within(panel).getByText(/status: void/)).toBeInTheDocument();
    expect(within(panel).queryByRole("button", { name: /send|confirm|supersede|delete/i })).toBeNull();
  });
  it("tells a verified unchanged statement from one this reader cannot verify (FIN-09)", async () => {
    const user = userEvent.setup();
    const base = {
      customer_id: "c-1", customer_name: "Pacific Trading", currency: "CNY", period_start: "2026-03-01",
      period_end: "2026-03-31", opening_balance: 0, charged_total: 0, credited_total: 0, closing_balance: 0,
      status: "sent", sent_via: null, sent_by: null, answered_by: null, answer: null,
    };
    receivables.listCustomerStatements.mockResolvedValue([
      { ...base, id: "s-1", statement_no: "CS-0001", has_drift: true },
      { ...base, id: "s-2", statement_no: "CS-0002", has_drift: false },
      { ...base, id: "s-3", statement_no: "CS-0003", has_drift: null },
    ]);
    renderPage();
    await user.click(await screen.findByRole("tab", { name: "Customer statements" }));
    const row = async (number: string) => (await screen.findByRole("button", { name: number })).closest("tr");
    expect(await row("CS-0001")).toHaveTextContent("Changed since frozen");
    expect(await row("CS-0002")).toHaveTextContent("Unchanged");
    const unknown = await row("CS-0003");
    expect(unknown).toHaveTextContent("Cannot verify");
    expect(unknown).not.toHaveTextContent("Unchanged");
  });

  it("does not call an empty partial aging view settled, and keeps what it omits in view (FIN-10)", async () => {
    const user = userEvent.setup();
    receivables.getAging.mockResolvedValue({
      side: "receivable", as_of: "2026-06-30", buckets: ["not_due", "1-30", "31-60", "61-90", "over_90"],
      currencies: [], credits_omitted: true, omitted: ["sales orders settled directly (needs order.read_all)"],
      basis: "Open documents as of the day.",
    });
    renderPage();
    await user.click(await screen.findByRole("tab", { name: "Aging" }));
    expect(await screen.findByText("Nothing open as of this day in what you can see")).toBeInTheDocument();
    expect(screen.queryByText("Every issued document is settled.")).toBeNull();
    expect(screen.getByText(/Your access does not cover: sales orders settled directly/)).toBeInTheDocument();
    expect(screen.getByText(/Your access does not cover payments/)).toBeInTheDocument();
  });
});

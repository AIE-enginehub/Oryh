import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it } from "vitest";

import type { DashboardData } from "../api/client";
import { LanguageProvider } from "../i18n";
import { RoutingTrial } from "./RoutingTrial";

type Trial = NonNullable<DashboardData["routing_trial"]>;
const current = { version: 1, body: "Assign to Avery" };
const trial = { code: "approval_flow:builtin:sales_quotation:trial", current, quotes: [] };
const quote = {
  id: "quote-1", number: "NW-ROUTE-1", amount: 100, currency: "USD", status: "submitted",
  tasks: [{ id: "task-1", employee_id: "employee-1", recipient: "Avery", status: "open", rule: current }],
};
function panel(data: Trial) {
  return <MemoryRouter><LanguageProvider defaultLanguage="en"><RoutingTrial trial={data} /></LanguageProvider></MemoryRouter>;
}

afterEach(cleanup);

it("copies the next instruction without hardcoding who gets either task", async () => {
  const user = userEvent.setup();
  const { rerender } = render(panel(trial));
  const copy = async () => {
    await user.click(screen.getByRole("button", { name: "Copy prompt" }));
    return navigator.clipboard.readText();
  };
  const first = await copy();
  expect(first).toContain("NW-ROUTE-1");
  expect(first).not.toMatch(/Avery|Blair/);
  rerender(panel({ ...trial, quotes: [quote] }));
  expect(await copy()).toContain("Blair Backup (NW-005)");
  rerender(panel({ ...trial, current: { version: 2, body: "Assign to Blair" }, quotes: [quote] }));
  const second = await copy();
  expect(second).toContain("NW-ROUTE-2");
  expect(second).not.toMatch(/Avery|Blair/);
  expect(screen.getByText("Rule cited by task · v1")).toBeInTheDocument();
});

it("shows an incomplete handoff without prompting another submission", () => {
  const { rerender } = render(panel({ ...trial, quotes: [{ ...quote, tasks: [] }] }));
  expect(screen.getByText("No review task yet")).toBeInTheDocument();
  expect(screen.queryByRole("button")).toBeNull();
  rerender(panel({ ...trial, quotes: [{ ...quote, tasks: [{ ...quote.tasks[0], rule: null }] }] }));
  expect(screen.getByText("No matching rule version")).toBeInTheDocument();
  expect(screen.queryByRole("button")).toBeNull();
});

// Run directly with Node so screenshots, browser traces and first-boot secrets
// never enter a test report. Keep errors limited to the failed step.
import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { chromium } from "@playwright/test";

const origin = "http://127.0.0.1:8080";
const email = "admin@oryh.local";
const clientName = "Oryh Docker trial";
let stage;

function step(name) {
  stage = name;
  console.log("Checking " + name);
}

function check(ok) {
  if (!ok) throw new Error(stage);
}

async function request(path, body, status = 200, key) {
  const response = await fetch(origin + path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      ...(key && { Authorization: "Bearer " + key }),
    },
    redirect: "error",
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  });
  check(response.status === status);
  if (status !== 202) return response.json();
}

async function login(browser, password) {
  const page = await browser.newPage({ locale: "en-US" });
  page.setDefaultTimeout(15000);
  await page.goto(origin);
  await page.locator("#email").fill(email);
  await page.locator("#password").fill(password);
  await page.locator('form button[type="submit"]').click();
  await page.getByRole("link", { name: "View sample invoice" }).waitFor();
  check((await page.getByTestId("metric-objects").textContent()) === "3");
  return page;
}

// The same prompt must work from either entry point. Never execute Markdown.
async function verifyConnectionPrompt(page, expectedPrompt) {
  step("copy connection prompt from the Northwind dashboard");
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin });
  const panel = page.locator(".trial-connect");
  await panel.getByRole("button", { name: "Copy connection prompt" }).click();
  await panel.getByText(/Copied/).waitFor();
  const prompt = await page.evaluate(() => navigator.clipboard.readText());
  check(prompt === await panel.locator("p").textContent());
  check(prompt === expectedPrompt);

  step("manual fallback and matching public connection page");
  await panel.getByRole("link", { name: "Manual installation" }).click();
  await page.locator("#manual[open]").waitFor();
  const download = page.locator("#manual a[download]");
  check(await download.getAttribute("href") === "/api/v1/connect-skill");
  check(await page.locator("#connection-prompt").textContent() === prompt);
  await page.goto(origin + "/web/connect?lang=zh");
  check(!await page.locator("#manual").evaluate(el => el.open));
  await page.locator("#copy-connection").click();
  await page.waitForFunction(() => document.querySelector("#copy-result").textContent.length > 0);
  const translated = await page.evaluate(() => navigator.clipboard.readText());
  check(translated !== prompt && translated.includes(origin + "/connect.md"));
  check(translated === await page.locator("#connection-prompt").textContent());
  await page.goto(origin + "/console/dashboard");
}

async function readTrialPrompt() {
  step("README connection prompt before signing in");
  const readme = readFileSync("README.md", "utf8");
  const afterStartup = readme.split("docker compose up -d --pull always --no-build --wait")[1];
  // The first code block after the Compose commands must be the prompt.
  const prompt = afterStartup?.split("```")[2]?.match(/^text\n(.+)\n$/)?.[1];
  check(prompt);
  const published = await fetch(origin + "/web/connect/prompt?lang=en", { redirect: "error" });
  check(published.ok && prompt === await published.text());
  check(prompt.includes(origin + "/connect.md") && prompt.includes("invoice"));
  const guide = await fetch(origin + "/connect.md", { redirect: "error" });
  check(guide.ok && guide.headers.get("content-type").startsWith("text/markdown"));
  const text = await guide.text();
  check(text.includes(origin + "/api/v1/connect-skill") && text.includes("scripts/oryh_connect.py"));
  return prompt;
}

async function connect(page, password) {
  step("personal device approval");
  const { data: grant } = await request("/api/v1/auth/device/start", { client_name: clientName }, 201);
  const approval = new URL(grant.verification_uri_complete);
  check(approval.origin === origin && approval.searchParams.get("code") === grant.user_code);
  step("first browser visit from the agent device link");
  await page.goto(approval.href);
  check(new URL(page.url()).pathname === "/web/login");
  await page.locator("#email").fill(email);
  await page.locator("#password").fill(password);
  await page.locator('form button[type="submit"]').click();
  await page.getByText(clientName, { exact: true }).waitFor();
  check((await page.locator("code").first().textContent()) === grant.user_code);
  await page.getByRole("button", { name: "Authorize", exact: true }).click();
  await page.getByRole("heading", { name: "Device connected" }).waitFor();
  const { data } = await request("/api/v1/auth/device/token", { device_code: grant.device_code });
  check(data.status === "approved" && data.user.email === email && data.api_key);

  step("read workspace and outstanding invoice as the agent before opening the console");
  const me = (await request("/api/v1/auth/me", undefined, 200, data.api_key)).data;
  check(me.email === email && me.tenant.name === "Northwind Instruments");
  const invoices = (await request("/api/v1/invoices", undefined, 200, data.api_key)).data;
  check(invoices.some(row => row.direction === "sales" && row.invoice_no === "INV-000001"
    && row.counterparty_name_snapshot === "Cascade Marine Lab" && row.currency === "USD"
    && row.outstanding_amount === 7400));
  return data.api_key;
}

async function verifyMcpAndRouting(page, key) {
  step("MCP initialization and tool discovery");
  const rpc = async (id, method, params = {}) => {
    const reply = await request("/mcp", { jsonrpc: "2.0", id, method, params }, id ? 200 : 202, key);
    if (id) {
      check(reply.id === id && reply.result && !reply.result.isError);
      return reply.result;
    }
  };
  const init = await rpc(1, "initialize", {
    protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: clientName, version: "1" },
  });
  check(init.capabilities.tools);
  await rpc(undefined, "notifications/initialized");
  const { tools } = await rpc(2, "tools/list");
  check(tools.some(tool => tool.name === "oryh_list"));
  step("read sample customers through MCP");
  const result = await rpc(3, "tools/call", { name: "oryh_list", arguments: { collection: "customers" } });
  check(result.structuredContent.data.some(row => row.name === "Cascade Marine Lab"));
  await routeQuotes(page, key);
}

// Act as one connected agent. Only this test interprets the fixture sentence.
// The service must leave each quotation unassigned until we create the task.
async function routeQuotes(page, key) {
  const api = async (path, body, expected) =>
    (await request("/api/v1/" + path, body, expected, key)).data;
  // Use the default Compose business day, including when the CI host is in UTC.
  const businessDay = () => new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Shanghai" }).format(new Date());
  const scope = { kind: "approval_flow", entity_kind: "builtin", object_type: "sales_quotation", name: "trial" };
  const activeRule = async () => {
    const rules = await api("business-rules?" + new URLSearchParams({ ...scope, in_force_on: businessDay() }));
    check(rules.length === 1 && rules[0].code === "approval_flow:builtin:sales_quotation:trial");
    return rules[0];
  };
  const refresh = () => page.getByRole("button", { name: "Refresh", exact: true }).click();
  const panel = page.locator(".routing-trial");
  const cards = panel.locator(".routing-result");
  step("one device and the initial Northwind routing rule");
  const me = await api("auth/me");
  check(me.employee_id);
  await page.goto(origin + "/console/dashboard");
  await panel.getByText("1 / 3", { exact: false }).waitFor();
  const first = await activeRule();
  check(first.version === 1 && first.body.includes("Avery Reviewer (NW-004)"));
  const route = async version => {
    const rule = await activeRule();
    const number = "NW-ROUTE-" + version;
    check(rule.version === version && rule.body.includes(number));
    const name = rule.body.match(/to (.+) \(NW-\d+\)\.$/)?.[1];
    check(name);
    const employees = await api("employees?keyword=" + encodeURIComponent(name));
    check(employees.length === 1 && employees[0].name === name);
    const quote = await api("sales-quotations", {
      employee_id: me.employee_id, quote_number: number, title: "Routing trial",
      customer_name_snapshot: "Trial Customer", currency: "USD", quote_date: businessDay(),
      items: [{ product_name_snapshot: "Trial kit", quantity: 1, unit_price: 100 }],
    }, 201);
    const path = "sales-quotations/" + quote.id;
    await api(path + "/submit", {});
    await refresh();
    const card = cards.nth(version - 1);
    await card.getByText("No review task yet").waitFor();
    const task = await api("todos", {
      employee_id: employees[0].id, entity_type: "sales_quotation", entity_id: quote.id,
      todo_type: "approval", title: "Review " + number,
      metadata: { rule_code: rule.code, rule_version: rule.version, round_no: 1, sequence_no: 2 },
    }, 201);
    const detail = await api(path + "/detail");
    check(detail.approval_records.length === 1 && detail.approval_records[0].action === "submitted");
    await refresh();
    await card.getByText(name + " · open", { exact: true }).waitFor();
    check((await card.innerText()).includes("USD 100 · submitted"));
    await card.getByText("Rule cited by task · v" + version).click();
    await card.getByText(rule.body, { exact: true }).waitFor();
    await card.getByText(task.id, { exact: false }).waitFor();
  };
  step("first USD 100 quote and open review");
  await route(1);
  step("change only the reviewer in the trial rule");
  await panel.getByText("2 / 3", { exact: false }).waitFor();
  await api("business-rules/publish", {
    ...scope, title: first.title,
    body: first.body.replace("Avery Reviewer (NW-004)", "Blair Backup (NW-005)"),
  }, 201);
  await refresh();
  await panel.getByText("3 / 3", { exact: false }).waitFor();
  step("second USD 100 quote and preserved first assignment");
  await route(2);
  await cards.first().getByText(first.body, { exact: true }).waitFor();
  await cards.first().getByText("Avery Reviewer · open").waitFor();
  await cards.last().getByText("Blair Backup · open").waitFor();
  await panel.getByText("Two reviews are open", { exact: false }).waitFor();
}

async function trial() {
  step("initial workspace and generated administrator password");
  const log = readFileSync(0, "utf8");
  check(log.split("standalone workspace created").length === 2 && log.includes("sign in as " + email));
  const password = log.match(/^\s*password:\s+(\S+)/m)?.[1];
  check(password);
  step("OpenAPI release version");
  check((await request("/openapi.json")).info.version === process.argv[2]);

  const prompt = await readTrialPrompt();
  step("Chromium startup");
  const browser = await chromium.launch();
  try {
    const first = await browser.newPage({ locale: "en-US" });
    first.setDefaultTimeout(15000);
    const key = await connect(first, password);
    step("optional console visit after the first answer");
    await first.goto(origin);
    step("change the generated password");
    const next = randomBytes(24).toString("base64url");
    await first.locator(".workspace-password-hint").getByRole("link", { name: "Change password" }).click();
    await first.locator("#current").fill(password);
    await first.locator("#next").fill(next);
    await first.locator("#confirm").fill(next);
    await first.getByRole("button", { name: "Change password", exact: true }).click();
    await first.getByText("Your password has been changed.").waitFor();
    await first.close();

    step("login with the new password in a fresh browser context");
    const page = await login(browser, next);
    check((await page.locator(".workspace-password-hint").count()) === 0);
    await verifyConnectionPrompt(page, prompt);
    step("sample invoice and outstanding balance");
    await page.getByRole("link", { name: "View sample invoice" }).click();
    await page.getByText("Cascade Marine Lab", { exact: false }).first().waitFor();
    const balance = page.locator("dl > div").filter({ has: page.getByText("Outstanding", { exact: true }) });
    await balance.getByText("$7,400.00", { exact: true }).waitFor();
    await verifyMcpAndRouting(page, key);
  } finally {
    await browser.close();
  }
}

trial().catch(() => {
  console.error("Docker trial failed during " + stage);
  process.exitCode = 1;
});

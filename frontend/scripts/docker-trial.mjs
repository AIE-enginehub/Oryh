// Run directly with Node so screenshots, browser traces and first-boot secrets
// never enter a test report. Keep errors limited to the failed step.
import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { chromium } from "@playwright/test";

const origin = "http://127.0.0.1:8080";
const email = "admin@oryh.local";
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

async function connect(page) {
  step("personal device approval");
  const client_name = "Oryh Docker trial";
  const { data: grant } = await request("/api/v1/auth/device/start", { client_name }, 201);
  const approval = new URL(grant.verification_uri_complete);
  check(approval.origin === origin && approval.searchParams.get("code") === grant.user_code);
  await page.goto(approval.href);
  await page.getByText(client_name, { exact: true }).waitFor();
  check((await page.locator("code").first().textContent()) === grant.user_code);
  await page.getByRole("button", { name: "Authorize", exact: true }).click();
  await page.getByRole("heading", { name: "Device connected" }).waitFor();
  const { data } = await request("/api/v1/auth/device/token", { device_code: grant.device_code });
  check(data.status === "approved" && data.user.email === email && data.api_key);

  step("MCP initialization and tool discovery");
  const rpc = async (id, method, params = {}) => {
    const reply = await request("/mcp", { jsonrpc: "2.0", id, method, params }, id ? 200 : 202, data.api_key);
    if (id) {
      check(reply.id === id && reply.result && !reply.result.isError);
      return reply.result;
    }
  };
  const init = await rpc(1, "initialize", {
    protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: client_name, version: "1" },
  });
  check(init.capabilities.tools);
  await rpc(undefined, "notifications/initialized");
  const { tools } = await rpc(2, "tools/list");
  check(tools.some(tool => tool.name === "oryh_list"));
  step("read sample customers through MCP");
  const result = await rpc(3, "tools/call", { name: "oryh_list", arguments: { collection: "customers" } });
  check(result.structuredContent.data.some(row => row.name === "Cascade Marine Lab"));
}

async function trial() {
  step("initial workspace and generated administrator password");
  const log = readFileSync(0, "utf8");
  check(log.split("standalone workspace created").length === 2 && log.includes("sign in as " + email));
  const password = log.match(/^\s*password:\s+(\S+)/m)?.[1];
  check(password);
  step("OpenAPI release version");
  check((await request("/openapi.json")).info.version === process.argv[2]);

  step("Chromium startup");
  const browser = await chromium.launch();
  try {
    step("first console login");
    const first = await login(browser, password);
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
    step("sample invoice and outstanding balance");
    await page.getByRole("link", { name: "View sample invoice" }).click();
    await page.getByText("Cascade Marine Lab", { exact: false }).first().waitFor();
    const balance = page.locator("dl > div").filter({ has: page.getByText("Outstanding", { exact: true }) });
    await balance.getByText("$7,400.00", { exact: true }).waitFor();
    await connect(page);
  } finally {
    await browser.close();
  }
}

trial().catch(() => {
  console.error("Docker trial failed during " + stage);
  process.exitCode = 1;
});

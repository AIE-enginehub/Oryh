# ORYH — the AI-native ERP/CRM

**Software records business facts. Your agent applies the business rules.**

ORYH is an open-source ERP and CRM. **Your agent is your interface to ORYH.**
In the same conversation with Claude Code or Codex, you can create an order,
check who approved it and ask how much the customer still owes.

Tell your agent how your company handles orders, approvals and payments.
It reads the relevant records and rules, proposes an action and carries it
out with your authorization. ORYH checks permissions and records each action.

[![CI](https://github.com/AIE-enginehub/Oryh/actions/workflows/ci.yml/badge.svg)](https://github.com/AIE-enginehub/Oryh/actions/workflows/ci.yml)
[![AIE-enginehub/Oryh MCP server](https://glama.ai/mcp/servers/AIE-enginehub/Oryh/badges/score.svg)](https://glama.ai/mcp/servers/AIE-enginehub/Oryh)
[![ORYH MCP connector](https://glama.ai/mcp/connectors/ai.oryh/oryh/badges/score.svg)](https://glama.ai/mcp/connectors/ai.oryh/oryh)

[Try locally](#try-oryh-locally) · [Hosted workspace](#hosted-workspace) · [First transaction](#your-first-transaction) · [Documentation](https://docs.oryh.ai/) · [Chinese documentation](https://docs.oryh.ai/zh/) · [Watch the demo](https://youtu.be/l4FrfPuXtvk)

**[Change one sentence with one agent →](https://docs.oryh.ai/start/first-workflow/)**
([Simplified Chinese](https://docs.oryh.ai/zh/start/first-workflow/))

[Start the Docker trial](#try-oryh-locally) and connect one agent. Submit two
USD 100 quotes in the sample company. Change only the reviewer in a written
rule and see the second task go to a different person.
[See the steps](#change-one-sentence) · [Preview without a model key](https://docs.oryh.ai/concepts/flow-runner/#offline-replay).

## How a rule changes a shipment

With one warehouse and enough stock, a customer order can go out in one
shipment. Now you have two warehouses. A customer orders **12 kits**.
East has **8** available and West has **10**. Both can ship for this store.

| What you tell the agent | What it proposes |
|---|---|
| “Use a single warehouse, otherwise ask me.” | Pause and ask. Neither warehouse can fill the order alone. |
| “Use East first and fill the remainder from West. Ask me if the two cannot cover it.” | Ship 8 from East and 4 from West. West will have 6 left. |

**The order stays at 12.** With both warehouses configured and the agent
reading the store's policy, an authorized owner can
[change the rule in plain language](https://docs.oryh.ai/customization/rules/)
without a code change or redeployment. The agent uses the published rule
on its next decision once the rule takes effect.

An authorized operator can then create two shipments against the same
order. Each warehouse confirms what it actually ships. If only East has
shipped, you can
[check the records](https://docs.oryh.ai/concepts/audit/) and see that 4 kits
are still due.

[![Watch the ORYH demo: Change the Rules. Run the Order. Verify the Shipment.](docs/assets/oryh-demo.gif)](https://youtu.be/l4FrfPuXtvk)

[Try the read-only simulation](https://docs.oryh.ai/scenarios/sales/) to compare
both rules, including what happens if West has only 3 kits. East and West
are example warehouses. The local trial below uses a separate sample company.

<a name="enable-flow-runner-optional"></a>

## How Flow Runner works

**Flow Runner is the clearest example of ORYH's design: software records
facts, agents apply business logic.** A reviewer approves a quote. ORYH
records who approved it and when. The agent reads the approval history and
the company's rule to decide whether to ask a second reviewer or mark the
quote approved. ORYH checks permissions and records the result.

**New developers: start with your own agent.** Walk through one quote with
Codex or Claude Code. You can **replace Flow Runner entirely** by calling
your agent yourself or on a schedule. The optional runner checks for work
and starts an agent when needed. It doesn't decide who approves.

[Use your own agent](https://docs.oryh.ai/concepts/flow-runner/#use-your-own-agent) ·
[Simplified Chinese](https://docs.oryh.ai/zh/concepts/flow-runner/#use-your-own-agent) ·
[Optional Flow Runner setup](https://docs.oryh.ai/manual/operations/#run-the-flow-runner)

<a name="try-it-in-five-minutes"></a>

## Try ORYH locally

Use Git and Docker with Compose v2 or later. Allow about 2 GB of RAM and
keep port 8080 free. Bring a local agent that can download files, install
skills and run Python 3. The trial uses prebuilt images and requires no hosted
account. Already on [oryh.ai](https://oryh.ai)? [Connect your hosted workspace](#hosted-workspace).

A fresh database includes **Northwind Instruments**, a fictional company with
customers, stock, an open invoice and a project. To start with your own company,
[disable the sample data](https://docs.oryh.ai/manual/install/#the-first-workspace)
before the first start.

**After Docker starts, go straight to your agent.** In one chat you’ll
check an invoice, change a rule and see who gets the next quote.

Run these commands in a fresh terminal on macOS, Linux or WSL.

```bash
git clone --depth 1 --branch v2026.12.19 https://github.com/AIE-enginehub/Oryh.git oryh-trial &&
cd oryh-trial && (
cat > .env <<'EOF'
ORYH_CONSOLE_PORT=127.0.0.1:8080
ORYH_API_IMAGE=ghcr.io/aie-enginehub/oryh-api
ORYH_CONSOLE_IMAGE=ghcr.io/aie-enginehub/oryh-console
ORYH_API_TAG=v2026.12.19
ORYH_CONSOLE_TAG=v2026.12.19
EOF
docker compose up -d --pull always --no-build --wait
)
```

## Connect your agent

**Open your local agent** (for example, Codex or Claude Code) on the same
computer as Docker. Paste this into a new chat. You can leave the browser
closed until your agent gives you a device link.

```text
Connect to my ORYH workspace at http://127.0.0.1:8080. Follow http://127.0.0.1:8080/connect.md to install the skills and show me the device link and code for approval. Then verify my workspace and account and show one outstanding sales invoice if visible. Do not change business data.
```

Your agent reads `/connect.md`, downloads the connector and shows you a
device link and short code. When the link appears, read the generated
password privately in the terminal where you started Compose.

```bash
docker compose logs --no-log-prefix api | awk '/^[[:space:]]*password:/ {print $2}'
```

Open the agent's link yourself. Sign in as `admin@oryh.local`, check the
account, device name and code, and select **Authorize**. Keep passwords,
keys and logs out of chat.

**Return to your agent.** In a fresh trial it should report **Northwind
Instruments**, invoice `INV-000001` and **USD 7,400** outstanding for
**Cascade Marine Lab**. No business records have changed.

Stay in this chat and [change one sentence](#change-one-sentence).
Ask your agent to route two identical USD 100 quotes. Which reviewer gets
each task, and why?

After the first sign-in, use **Change password** on the
[dashboard](http://127.0.0.1:8080/) to replace the generated password.
**View sample invoice** lets you cross-check the agent's answer there.

### Local trial or self-hosted workspace

For a different port or host, replace both origins in the prompt or choose
**Copy connection prompt** on your server's `/web/connect` page. Use HTTPS
for remote servers. If your client needs a fresh session to discover skills,
reopen it and [check the connection](#check-the-connection).

<details>
<summary>Check, stop or restart the local trial</summary>

Run `docker compose ps` in `oryh-trial`. All four services should be healthy.
Check `info.version` in the [API description](http://127.0.0.1:8080/openapi.json)
for `2026.12.19`. See [first boot](https://docs.oryh.ai/manual/first-boot/)
for password recovery. Keep the startup log private. It also contains a
workspace service key.

Use `docker compose stop` to pause the trial and `docker compose start` to
resume it. Compose reads the images and loopback address from `.env`.
The settings above match [trial.env](trial.env). Preserve existing local
changes and use a separate checkout for [source builds](https://docs.oryh.ai/manual/install/#build-from-source).

</details>

If your agent cannot install files or the server predates `v2026.12.19`,
use the manual steps below.

<details>
<summary>Manual installation</summary>

```bash
curl -fL http://127.0.0.1:8080/api/v1/connect-skill -o oryh-connect.zip
unzip -l oryh-connect.zip
```

| Client | Install from the download directory |
|---|---|
| Claude Code | `mkdir -p ~/.claude/skills && unzip oryh-connect.zip -d ~/.claude/skills` |
| Codex or Copilot CLI | `mkdir -p ~/.agents/skills && unzip oryh-connect.zip -d ~/.agents/skills` |
| Hermes | `mkdir -p ~/.hermes/skills && unzip oryh-connect.zip -d ~/.hermes/skills` |
| OpenClaw | `unzip oryh-connect.zip && openclaw skills install ./oryh-connect --global` |

Check that `oryh-connect/SKILL.md` is in the skills directory. Start a new
session and ask your agent to connect.

> Use oryh-connect to connect this device to my local ORYH workspace.

Open the link in your browser. Check that the device name and short code
match what the agent showed you before approving. Then
[check the connection](#check-the-connection) and [try the two quotes](#change-one-sentence).

In `v2026.12.19`, the bootstrap and personal skill bundles contain no device
key. The connection helper stores credentials in a separate private profile.
Use `oryh-skill-sync` to refresh skills without changing device access.
Upgrading from `v2026.12.12`? [Migrate your old bundle](docs/device-flow.md#migration-and-revocation)
before replacing it, then revoke any old embedded keys after reconnecting.

</details>

### Hosted workspace

[Sign up on oryh.ai](https://oryh.ai/web/register) with a personal or work
email address. Open the verification link in your email to create your
workspace and sign in immediately. If your team already has a workspace,
ask your team administrator for an invitation.

Choose one client below and authorize it in your browser.
Hosted MCP needs no separate skill download.
The hosted workspace and local trial have separate accounts and databases.

**Claude Code**

```bash
claude mcp add --transport http oryh https://oryh.ai/mcp
```

Open `/mcp` in Claude Code, select `oryh` and follow the sign-in prompt.

**Codex**

```bash
codex mcp add oryh --url https://oryh.ai/mcp
codex mcp login oryh
```

Check the company and account before approving access. The
[connection guide](https://docs.oryh.ai/manual/connect-agent/) covers both
local skills and hosted MCP.

### Check the connection

> Which workspace and account am I using? Read one open sales invoice and
> show the customer, currency and balance. If none is visible, say so.
> Do not create or change any records.

In the fresh local trial, expect **Northwind Instruments**, `admin@oryh.local`
and **USD 7,400** outstanding for **Cascade Marine Lab**. If the workspace
is wrong, stop and check the server and account. An empty workspace may
have no invoices.

### Change one sentence

Use a **fresh local Northwind Instruments** workspace. Give your agent these
requests one at a time in the same chat. Review each proposed change before
confirming it. Leave both quotes pending review and unsent.

1. Work only in my local Northwind Instruments trial. Prepare quote
   `NW-ROUTE-1` for Trial Customer. Include one Trial kit at USD 100. Stop if
   the quote already exists. Ask me before submitting. Then read the current
   **trial** approval rule, look up the reviewer and confirm the assignment
   with me. Create one review task citing the rule code and version.
2. In the **trial** rule only, replace **Avery Reviewer (NW-004)** with
   **Blair Backup (NW-005)**. Show me the one-line change before publishing
   v2. Check that the first task still belongs to Avery.
3. Prepare `NW-ROUTE-2` with the same customer, item and price. Use the
   same checks and confirmations, reading the **trial** rule again before
   assigning the task. Read back both quotes and their saved tasks. Show
   the recipients, task statuses and rule versions side by side.

| Quotation | Amount | Rule | Task recipient | Quotation status |
|---|---|---|---|---|
| NW-ROUTE-1 | USD 100 | trial v1 | Avery Reviewer | submitted |
| NW-ROUTE-2 | USD 100 | trial v2 | Blair Backup | submitted |

If you want to follow along visually, the dashboard offers **Copy prompt**
for each step. Click **Refresh** after the agent finishes and expand
**Rule cited by task** to see the saved rule text.

**The agent chooses the reviewer.** ORYH stores the rule versions, submissions
and tasks. Submitting a quote alone creates no task. Both reviews stay open
for humans. No second login or Flow Runner is needed. The trial leaves the
default discount rules alone. Existing databases are never reseeded.
[Walkthrough and troubleshooting](https://docs.oryh.ai/start/first-workflow/) ·
[Optional multi-user approval lab](https://docs.oryh.ai/start/approval-lab/).

### Your first transaction

In a fresh **Northwind Instruments** trial, find the sales invoice titled
*Cascade Q4 Calibration Supply*. It bills **Cascade Marine Lab** for
**USD 7,400**. An order has the same title, so check the document type and ID.

Next, preview a quotation in the sample company.

> In Northwind Instruments only, preview a quotation for Cascade Marine Lab
> titled “Cascade kit trial 01”. Use two units of “Portable Calibration Kit”
> at the current list price. Show the customer and product IDs, unit price,
> currency and total. Do not save or send anything.

The sample price is USD 1,250 per kit, for a total of **USD 2,500** before
adjustments. Follow [Your first transaction](https://docs.oryh.ai/start/first-transaction/)
to check for duplicates, save a single draft and read it back by ID.

Try one more read-only question in the local workspace. It uses the
sample pricing rules and needs only the existing Main Warehouse.

> Compare 8% and 9% discounts on those two kits. Show both totals, the
> reviewers and the effective rule versions. Do not change or send the quote.

Under the sample `SALES-DISC-01` policy and quotation approval flow (both v1),
8% gives **USD 2,300** with Daniel Cho reviewing. At 9%, **USD 2,275**
requires operations and finance review. No approval is started by this preview.

For real submissions in the sample workspace, use the [two trial quotes](#change-one-sentence).
Keep this draft for the discount comparison.

## What you get

The [v2026.12.19 release](https://github.com/AIE-enginehub/Oryh/releases/tag/v2026.12.19)
includes [39 skills organized by role](https://docs.oryh.ai/manual/daily-use/).
Each scenario below includes a prompt and a way to check the result.

| Business scenario | Try asking your agent |
|---|---|
| [Sales and fulfillment](https://docs.oryh.ai/scenarios/sales/) | Which warehouses can fill the remaining order lines? |
| [Procurement and inventory](https://docs.oryh.ai/scenarios/procurement/) | We ordered 20 probes and received 12. How many are still due? |
| [Finance and accounting](https://docs.oryh.ai/scenarios/finance/) | Which invoice did this payment settle, and did it reach the general ledger? |
| [HR and payroll](https://docs.oryh.ai/scenarios/payroll/) | Which pay terms and published standards explain the change in my payslip? |
| [Projects and budgets](https://docs.oryh.ai/scenarios/projects/) | Which tasks move if installation runs three days late? What happens to the budget? |
| [CRM and marketing](https://docs.oryh.ai/scenarios/crm/) | Which leads, opportunities and wins came from the trade fair? |

<a name="customising-it-is-a-conversation-not-a-project"></a>

### How agents work with your records

1. **Read the facts.** The agent checks the records it can see and looks up
   the published rule for the business date and scope.
2. **Propose a decision.** Ask for source IDs, the rule version and a brief explanation.
   Review the proposed changes before confirming an interactive write.
3. **Verify the result.** ORYH checks the caller's permissions, allowed
   state transitions and data constraints. Read the saved records back by ID.

A skill describes how to do a job. Receiving a skill doesn't grant permission
to perform every step. For example, a payroll specialist may maintain pay
terms while another person authorizes the payment.

### Customize a workflow

- [Change a business rule](https://docs.oryh.ai/customization/rules/) to give one warehouse priority. Test shortages and partially fulfilled orders before publishing.
- [Customize a skill](https://docs.oryh.ai/customization/skills/) to show only titles, due dates and status in the morning briefing. Refresh installed skills after editing.
- [Define an object type](https://docs.oryh.ai/customization/objects/) for a site survey, with required fields and allowed transitions.
- [Automate approval routing](https://docs.oryh.ai/customization/approvals/) so discounts above 10% go to the sales manager for a decision.

<a name="what-this-is-not"></a>

## Running it

The self-hosted edition runs one company per deployment. See
[`.env.example`](.env.example) for configuration. Set `ORYH_BASE_URL` to
your canonical HTTPS address and configure SMTP for invitations and password
resets before sharing the workspace.

Use the same [release tag](https://github.com/AIE-enginehub/Oryh/releases)
for the Compose checkout and images. The prebuilt API and console images
support Linux AMD64 and ARM64. [Back up the database](https://docs.oryh.ai/manual/operations/#back-up)
before an upgrade. Migrations run at startup. Review the
[v2026.12.15.1 upgrade checks](docs/manual/operations.md#upgrade) for stock
transfers, store reports and device credentials before restarting.

<details>
<summary>Pin the prebuilt images in .env</summary>

For a checkout of `v2026.12.19`, save these settings beside `docker-compose.yml`.
Use a fresh shell so earlier exports do not override the file.

```dotenv
ORYH_CONSOLE_PORT=127.0.0.1:8080
ORYH_API_IMAGE=ghcr.io/aie-enginehub/oryh-api
ORYH_CONSOLE_IMAGE=ghcr.io/aie-enginehub/oryh-console
ORYH_API_TAG=v2026.12.19
ORYH_CONSOLE_TAG=v2026.12.19
```

Run `docker compose up -d --pull always --no-build --wait` for the four
core services. The ORYH images are published on GitHub Container Registry (GHCR).

</details>

## Documentation

Read the guides in [English](https://docs.oryh.ai/) or [Simplified Chinese](https://docs.oryh.ai/zh/).

| Section | Start here |
|---|---|
| Getting started | [What is ORYH?](https://docs.oryh.ai/manual/) · [Install](https://docs.oryh.ai/manual/install/) · [First boot](https://docs.oryh.ai/manual/first-boot/) · [Connect an agent](https://docs.oryh.ai/manual/connect-agent/) · [First transaction](https://docs.oryh.ai/start/first-transaction/) |
| Core concepts | [Business facts](https://docs.oryh.ai/concepts/facts/) · [Agent decisions](https://docs.oryh.ai/concepts/agents/) · [Business rules](https://docs.oryh.ai/concepts/rules/) · [Skills and permissions](https://docs.oryh.ai/concepts/skills/) · [Audit](https://docs.oryh.ai/concepts/audit/) |
| Business scenarios | [Six worked examples](#what-you-get) · [Daily use by role](https://docs.oryh.ai/manual/daily-use/) |
| Customization | [Four tutorials](#customize-a-workflow) · [Change a shipping rule](https://docs.oryh.ai/customization/rules/) |
| Administration | [Workspace setup](https://docs.oryh.ai/manual/workspace/) · [Users and permissions](https://docs.oryh.ai/manual/administration/) · [Security and credentials](https://docs.oryh.ai/admin/security/) · [Operations](https://docs.oryh.ai/manual/operations/) |
| Technical reference | [Architecture](https://docs.oryh.ai/reference/architecture/) · [REST API](https://docs.oryh.ai/reference/rest/) · [MCP](https://docs.oryh.ai/reference/mcp/) · [Design notes](#design-notes) |
| Articles | [All articles](https://docs.oryh.ai/writing/) · [Ontology essays](https://docs.oryh.ai/writing/#ontology-essays) · [FDE essays](https://docs.oryh.ai/writing/#fde-essays) |

On a running instance, open `/redoc` for the API reference or `/openapi.json`
for the contract used by the console.

### Design notes

- [Rule versions and scope](https://docs.oryh.ai/design/business-rules/) · [Device authorization](https://docs.oryh.ai/design/device-flow/) · [Capability map](https://docs.oryh.ai/design/capabilities-skills-api/)
- [Customers](https://docs.oryh.ai/design/customers/) · [Receivables and payables](https://docs.oryh.ai/design/receivables-payables/) · [Billing accounts](https://docs.oryh.ai/design/billing-accounts/) · [Payroll](https://docs.oryh.ai/design/payroll/)

## Development

```bash
uv sync --extra dev
uv run --extra dev pytest
```

The test suite uses in-memory SQLite. Deployments use PostgreSQL.
`sql/schema.sql` contains the schema snapshot checked by the tests.

## Relationship to the hosted service

This repository contains the open-source, single-company edition of ORYH.
Each release exports the product from our development repository.
[oryh.ai](https://oryh.ai) and [oryh.cn](https://oryh.cn) provide hosted
access. We maintain the hosted registration and review process, platform
operator console and hosted approval skills separately. Self-hosted teams
can author their own approval skills.

<a name="licence"></a>

## Community and licence

[Discord](https://discord.gg/gtYHvKFXTu) · [X](https://x.com/OryhAI) · [YouTube](https://www.youtube.com/@Oryhai) · [Contributing](CONTRIBUTING.md) · [Security reports](SECURITY.md)

The code is licensed under [Apache-2.0](LICENSE). See
[TRADEMARK.md](TRADEMARK.md) for the name and logo.

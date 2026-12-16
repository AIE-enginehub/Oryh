# ORYH — the AI-native ERP/CRM

**Software records business facts. Your agent applies the business rules.**

ORYH is an open-source ERP and CRM you can use through a general-purpose AI
agent such as Claude Code or Codex. Tell your agent how your company handles
orders, approvals and payments. The agent reads the relevant records and
rules, proposes an action and carries it out with your authorization.
ORYH checks permissions and records each action for review in the console.

[![CI](https://github.com/AIE-enginehub/Oryh/actions/workflows/ci.yml/badge.svg)](https://github.com/AIE-enginehub/Oryh/actions/workflows/ci.yml)
[![AIE-enginehub/Oryh MCP server](https://glama.ai/mcp/servers/AIE-enginehub/Oryh/badges/score.svg)](https://glama.ai/mcp/servers/AIE-enginehub/Oryh)
[![ORYH MCP connector](https://glama.ai/mcp/connectors/ai.oryh/oryh/badges/score.svg)](https://glama.ai/mcp/connectors/ai.oryh/oryh)

[Try locally](#try-oryh-locally) · [Hosted workspace](#hosted-workspace) · [First transaction](#your-first-transaction) · [Documentation](https://docs.oryh.ai/) · [Chinese documentation](https://docs.oryh.ai/zh/) · [Watch the demo](https://youtu.be/l4FrfPuXtvk)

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

## How Flow Runner works

Who picks up a quotation after the salesperson closes their chat?
The optional **Flow Runner** checks subscribed queues through the API. A
subscription selects the records and the **driver skill** to run. With an
effective approval flow and work waiting, the runner starts an agent.
The agent reads the company's rule and the recorded facts to decide what to do.

| What ORYH records | What happens next |
|---|---|
| Submitted quote, no open task | The driver assigns the reviewer named in the rule. |
| Reviewer has an open task | The quote stays out of the queue. No model call for it. |
| Reviewer approves and the task closes | The next pass checks the decision and finalizes the quote if the rule is satisfied. |

An authorized driver can also follow a `linkage` rule to create a shipment
draft from a confirmed order. A draft does not mean stock has left the warehouse.

**Try it without a model key.** From a checkout of `main` with [uv](https://docs.astral.sh/uv/),
run the [quotation example](examples/flow-runner/example-quotation-approval-flow/SKILL.md):

```bash
uv run --extra dev pytest -q -s tests/test_example_quotation_flow.py
```

This replays two scripted decisions against the real dispatcher and a temporary
API database. It does not contact a model or your workspace. To run the skill
with Pi, follow the [developer guide](https://docs.oryh.ai/concepts/flow-runner/)
([Simplified Chinese](https://docs.oryh.ai/zh/concepts/flow-runner/)).
The example is opt-in. Self-hosting includes the runner and rule templates,
not the hosted service's production drivers.

<a name="try-it-in-five-minutes"></a>

## Try ORYH locally

Use Git and Docker with Compose v2 or later. Allow about 2 GB of RAM and
keep port 8080 free. This trial uses prebuilt images and requires no hosted
account. Already on [oryh.ai](https://oryh.ai)? [Connect your hosted workspace](#hosted-workspace).
For [unattended work](#how-flow-runner-works), [enable Flow Runner](#enable-flow-runner-optional)
after the trial is running.

A fresh database includes **Northwind Instruments**, a fictional company with
customers, stock, an open invoice and a project. To start with your own company,
[disable the sample data](https://docs.oryh.ai/manual/install/#the-first-workspace)
before the first start.

Run these commands in a fresh terminal on macOS, Linux or WSL.

```bash
git clone --depth 1 --branch v2026.12.15.1 https://github.com/AIE-enginehub/Oryh.git oryh-trial &&
cd oryh-trial && (
cat > .env <<'EOF'
ORYH_CONSOLE_PORT=127.0.0.1:8080
ORYH_API_IMAGE=ghcr.io/aie-enginehub/oryh-api
ORYH_CONSOLE_IMAGE=ghcr.io/aie-enginehub/oryh-console
ORYH_API_TAG=v2026.12.15.1
ORYH_CONSOLE_TAG=v2026.12.15.1
EOF
docker compose up -d --pull always --no-build --wait
)
```

Run `docker compose ps` to check that all four services are healthy. Read
the generated administrator password privately in the same terminal.

```bash
docker compose logs api | grep -A6 "standalone workspace created"
```

Open <http://127.0.0.1:8080/>, sign in as `admin@oryh.local` and select
**Change password** on the dashboard. The [first-boot log](https://docs.oryh.ai/manual/first-boot/)
also contains a workspace service key. Keep it private and use your personal
account to connect your agent.

In a fresh sample workspace, the dashboard shows **3 business records**.
Select **View sample invoice** to check the **USD 7,400** outstanding for
Cascade Marine Lab. Return to the dashboard to **Connect an agent** or
expand **Try a quotation** for a read-only exercise.

Use `docker compose stop` to pause the trial and `docker compose start` to
resume it. In a new terminal, return to `oryh-trial`. Compose reads the
pinned images and loopback address from `.env`. The [installation guide](https://docs.oryh.ai/manual/install/)
also covers [building from source](https://docs.oryh.ai/manual/install/#build-from-source).

The settings above match [trial.env](trial.env). Keep any existing `.env`
and local changes intact. To check the running release, open
[the API description](http://127.0.0.1:8080/openapi.json) and look for
`2026.12.15.1` in `info.version`.

## Connect your agent

### Local trial or self-hosted workspace

For the local trial, run your agent on the same computer as ORYH. Open
<http://127.0.0.1:8080/web/connect> or download the bootstrap skill below.
For a shared deployment, use its HTTPS address in place of the local URL.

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
[check the connection](#check-the-connection).

In `v2026.12.15.1`, the bootstrap and personal skill bundles contain no device
key. The connection helper stores credentials in a separate private profile.
Use `oryh-skill-sync` to refresh skills without changing device access.
Upgrading from `v2026.12.12`? [Migrate your old bundle](docs/device-flow.md#migration-and-revocation)
before replacing it, then revoke any old embedded keys after reconnecting.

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

If the workspace is wrong, stop and check the server and account. An empty
workspace may have no invoices.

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

## What you get

The [v2026.12.15.1 release](https://github.com/AIE-enginehub/Oryh/releases/tag/v2026.12.15.1)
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

For a checkout of `v2026.12.15.1`, save these settings beside `docker-compose.yml`.
Use a fresh shell so earlier exports do not override the file.

```dotenv
ORYH_CONSOLE_PORT=127.0.0.1:8080
ORYH_API_IMAGE=ghcr.io/aie-enginehub/oryh-api
ORYH_CONSOLE_IMAGE=ghcr.io/aie-enginehub/oryh-console
ORYH_RUNNER_IMAGE=ghcr.io/aie-enginehub/oryh-flow-runner
ORYH_API_TAG=v2026.12.15.1
ORYH_CONSOLE_TAG=v2026.12.15.1
ORYH_RUNNER_TAG=v2026.12.15.1
```

Run `docker compose up -d --pull always --no-build --wait` for the four
core services. If the [Docker Hub mirror job](https://github.com/AIE-enginehub/Oryh/actions/workflows/ghcr.yml)
succeeded for your tag, you can replace `ghcr.io/aie-enginehub/` with
`docker.io/oryh/` in the image names.

</details>

## Enable Flow Runner (optional)

The four-service trial works without a model key. To route approvals
automatically, add the fifth service after [first boot](docs/manual/first-boot.md).
The image includes Pi. Keep the two keys in separate **private files** outside
the checkout, readable by the container's UID 10001. Never edit the tracked
templates with real keys.

| Private file | What goes in it |
|---|---|
| [flow-runner-credentials.json](flow-runner-credentials.example.json) | Set `tenant_id` to the first-boot `workspace id` and `api_key` to a service key from **Access credentials** or the first-boot `agent key`. |
| [flow-runner-provider.json](flow-runner-provider.example.json) | Set `ANTHROPIC_API_KEY` to your model key, or use the key variable for your provider. |

Save copies under `../oryh-runner/` using the filenames above. If your
pinned checkout predates the templates, use the linked examples on GitHub.
If the log has no workspace ID, use `data.id` from `GET /api/v1/tenant`
with the service key in the `X-API-Key` header.

For the [prebuilt trial](#try-oryh-locally), add these lines to the existing
`.env` after `ORYH_API_TAG`. Replace the model ID. The keys stay in JSON.

```dotenv
ORYH_RUNNER_IMAGE=ghcr.io/aie-enginehub/oryh-flow-runner
ORYH_RUNNER_TAG=${ORYH_API_TAG}
ORYH_RUNNER_CREDENTIALS_HOST_FILE=../oryh-runner/flow-runner-credentials.json
ORYH_RUNNER_PROVIDER_HOST_FILE=../oryh-runner/flow-runner-provider.json
ORYH_RUNNER_PI_BINARY=pi
ORYH_RUNNER_PI_PROVIDER=anthropic
ORYH_RUNNER_PI_MODEL=<your-model-id>
```

```bash
docker compose --profile flow-runner up -d --pull always --no-build --no-deps flow-runner
docker compose --profile flow-runner logs --tail=30 flow-runner
```

Look for `adapter=pi`. To poll without model calls, leave
`ORYH_RUNNER_PI_BINARY` empty and put `{}` in the provider file instead.
The runner needs an installed driver skill, an effective approval flow and an
enabled subscription to advance a document. [Import the example in a disposable
workspace](https://docs.oryh.ai/concepts/flow-runner/#run-with-pi) or
[configure your own driver](https://docs.oryh.ai/manual/operations/#run-the-flow-runner).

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
See [Reproducing CI locally](CONTRIBUTING.md#reproducing-ci-locally) for PostgreSQL and Docker tests.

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

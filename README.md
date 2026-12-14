# ORYH — the AI-native ERP/CRM

**ORYH records business facts. Your agent applies the business rules.**

ORYH is an open-source ERP and CRM for teams that work through AI agents.
Employees use the agent they already have to take orders, check stock and
match payments. The browser console lets you manage access and verify what
happened.

[![CI](https://github.com/AIE-enginehub/Oryh/actions/workflows/ci.yml/badge.svg)](https://github.com/AIE-enginehub/Oryh/actions/workflows/ci.yml)
[![AIE-enginehub/Oryh MCP server](https://glama.ai/mcp/servers/AIE-enginehub/Oryh/badges/score.svg)](https://glama.ai/mcp/servers/AIE-enginehub/Oryh)
[![ORYH MCP connector](https://glama.ai/mcp/connectors/ai.oryh/oryh/badges/score.svg)](https://glama.ai/mcp/connectors/ai.oryh/oryh)

[Try locally](#try-oryh-locally) · [Hosted service](https://oryh.ai) · [Documentation](https://docs.oryh.ai/) · [Chinese documentation](https://docs.oryh.ai/zh/) · [Video walkthrough](https://youtu.be/xmoYj1fPGxQ) · [Apache-2.0](LICENSE)

## How a rule changes a shipment

A customer orders **12 units**. The east warehouse has 8 in stock and the
west warehouse has 10. What should the agent do?

| Business rule | Agent's proposed action |
|---|---|
| “Ship the whole order from one warehouse.” | Flag the shortage. Neither warehouse can ship all 12. |
| “Use the east warehouse first, then send the balance from the west.” | Propose shipping 8 from the east and 4 from the west against the same order. |

The order still says 12. Your team can publish the second
[business rule](https://docs.oryh.ai/design/business-rules/) in plain language
without changing the order schema or deploying new code. ORYH checks the
agent's permissions and records each authorized action. You can trace both
shipments back to the original order.

[![Watch the ORYH demo: Change the Rules. Run the Order. Verify the Shipment.](docs/assets/demo-cover.jpg)](https://youtu.be/xmoYj1fPGxQ)

[Watch the walkthrough](https://youtu.be/xmoYj1fPGxQ) to see an agent apply
a rule to a sales order, then check the stock reservation and shipment in ORYH.

<a name="try-it-in-five-minutes"></a>

## Try ORYH locally

Use Git and Docker with Compose v2 or later. Allow about 2 GB of RAM and
keep port 8080 free. This trial uses prebuilt images and requires no hosted
account. Already on oryh.ai? [Connect your hosted workspace](#hosted-workspace).

A fresh database includes **Northwind Instruments**, a fictional company with
customers, stock, an open invoice and a project. To start with your own company,
[disable the sample data](https://docs.oryh.ai/manual/install/#the-first-workspace)
before the first start.

Run these commands in a fresh terminal on macOS, Linux or WSL.

```bash
git clone --depth 1 --branch v2026.12.12 https://github.com/AIE-enginehub/Oryh.git oryh-trial
cd oryh-trial
export ORYH_CONSOLE_PORT=127.0.0.1:8080
export ORYH_API_IMAGE=ghcr.io/aie-enginehub/oryh-api
export ORYH_CONSOLE_IMAGE=ghcr.io/aie-enginehub/oryh-console
export ORYH_API_TAG=v2026.12.12 ORYH_CONSOLE_TAG=v2026.12.12
docker compose up -d --pull always --no-build --wait
```

Run `docker compose ps` to check that all four services are healthy. Read
the generated administrator password privately in the same terminal.

```bash
docker compose logs api | grep -A6 "standalone workspace created"
```

Open <http://127.0.0.1:8080/>, sign in as `admin@oryh.local` and change
the password. The [first-boot log](https://docs.oryh.ai/manual/first-boot/)
also contains a service key. Keep it out of chat and support requests.

Use `docker compose stop` to pause the trial and `docker compose start` to
resume it. Keep the same terminal open or save the exported settings in
`oryh-trial/.env`. The [installation guide](https://docs.oryh.ai/manual/install/)
also covers [building from source](https://docs.oryh.ai/manual/install/#build-from-source).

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

The bootstrap contains no key. In `v2026.12.12`, the personal skills you
receive **after authorization** can contain a device key. Keep that directory
private. Deployments that include `scripts/oryh_connect.py` store credentials
separately. See [device sign-in and migration](https://docs.oryh.ai/design/device-flow/).

### Hosted workspace

For [oryh.ai](https://oryh.ai), ask your team for an invitation or
[request a workspace](https://oryh.ai/web/register)
and wait for activation. With an active account, choose one client and
authorize it in your browser. Hosted MCP needs no separate skill download.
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

In a fresh **Northwind Instruments** trial, look for *Cascade Q4 Calibration
Supply* in the console. Compare its customer and balance with the agent's
answer. If the company is wrong, check which server the client used before
asking it to write anything.

[Try a draft quotation](https://oryh.ai/try) · [Set up your workspace](https://docs.oryh.ai/manual/workspace/) · [Explore daily tasks](https://docs.oryh.ai/manual/daily-use/)

## What you get

| Area | Records and actions |
|---|---|
| Sales and CRM | Leads, [customers](https://docs.oryh.ai/design/customers/), opportunities, quotations, sales orders and returns |
| Procurement and inventory | Purchase requests and orders, stock reservations, picking, shipments and stock movements |
| Finance | [Receivables and payables](https://docs.oryh.ai/design/receivables-payables/), invoices, payments, settlement, [billing accounts](https://docs.oryh.ai/design/billing-accounts/) and the general ledger |
| People and projects | Timesheets, expenses, leave, [payroll](https://docs.oryh.ai/design/payroll/), milestones, tasks and project costs |
| Company-specific records | Define a JSON schema and lifecycle for objects such as warranty cards or site surveys. |

<a name="customising-it-is-a-conversation-not-a-project"></a>

### How agents work with your records

- **Business rules** describe how your company works. An agent can read the
  current policy to decide who should approve a quotation or how to allocate
  an order.
- **Skills** give an agent instructions for a task. The workspace controls
  which skills reach each person. A general-purpose agent can use local skills
  over HTTP or connect through MCP.
- **Permissions** govern what the agent can read and change. ORYH checks
  permissions, record state and settlement amounts on the server. The audit
  trail identifies the caller from its credential. Editing a rule cannot
  grant extra access.

See [capabilities and skills](https://docs.oryh.ai/design/capabilities-skills-api/)
and the [administration guide](https://docs.oryh.ai/manual/administration/).

<a name="what-this-is-not"></a>

## Running it

The self-hosted edition runs one company per deployment. See
[`.env.example`](.env.example) for configuration. Set `ORYH_BASE_URL` to
your canonical HTTPS address and configure SMTP for invitations and password
resets before sharing the workspace.

Use the same [release tag](https://github.com/AIE-enginehub/Oryh/releases)
for the Compose checkout and images. The prebuilt API and console images
support Linux AMD64 and ARM64. [Back up the database](https://docs.oryh.ai/manual/operations/#back-up)
before an upgrade. Migrations run at startup.

<details>
<summary>Pin the prebuilt images in .env</summary>

For a checkout of `v2026.12.12`, save these settings beside `docker-compose.yml`.
Use a fresh shell so earlier exports do not override the file.

```dotenv
ORYH_CONSOLE_PORT=127.0.0.1:8080
ORYH_API_IMAGE=ghcr.io/aie-enginehub/oryh-api
ORYH_CONSOLE_IMAGE=ghcr.io/aie-enginehub/oryh-console
ORYH_RUNNER_IMAGE=ghcr.io/aie-enginehub/oryh-flow-runner
ORYH_API_TAG=v2026.12.12
ORYH_CONSOLE_TAG=v2026.12.12
ORYH_RUNNER_TAG=v2026.12.12
```

Run `docker compose up -d --pull always --no-build --wait` for the four
core services. If the [Docker Hub mirror job](https://github.com/AIE-enginehub/Oryh/actions/workflows/ghcr.yml)
succeeded for your tag, you can replace `ghcr.io/aie-enginehub/` with
`docker.io/oryh/` in the image names.

</details>

**Automated approval routing is optional.** The four core services let you
record decisions directly. For unattended routing, the `flow-runner`
profile adds a fifth service. Configure a workspace service credential,
a model provider, a published approval rule, a driver skill for that
document type and an enabled subscription. The
[Flow Runner guide](https://docs.oryh.ai/manual/operations/#run-the-flow-runner)
shows how to verify that a document actually advances.

## Documentation

[User manual](https://docs.oryh.ai/manual/) · [Install](https://docs.oryh.ai/manual/install/) · [Connect your agent](https://docs.oryh.ai/manual/connect-agent/) · [Operations](https://docs.oryh.ai/manual/operations/) · [Chinese documentation](https://docs.oryh.ai/zh/)

### Design notes

- [Business rules](https://docs.oryh.ai/design/business-rules/) and [capabilities and skills](https://docs.oryh.ai/design/capabilities-skills-api/)
- [Device authorization and credential handling](https://docs.oryh.ai/design/device-flow/)
- [Customers](https://docs.oryh.ai/design/customers/), [receivables and payables](https://docs.oryh.ai/design/receivables-payables/), [billing accounts](https://docs.oryh.ai/design/billing-accounts/) and [payroll](https://docs.oryh.ai/design/payroll/)

On a running instance, open `/redoc` for the API reference and
`/openapi.json` for the contract used by the console.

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

[Discord](https://discord.gg/dH38JwJUe) · [X](https://x.com/OryhAI) · [YouTube](https://www.youtube.com/@Oryhai) · [Contributing](CONTRIBUTING.md) · [Security reports](SECURITY.md)

The code is licensed under [Apache-2.0](LICENSE). See
[TRADEMARK.md](TRADEMARK.md) for the name and logo.

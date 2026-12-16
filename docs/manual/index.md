# What is ORYH? {#user-manual}

ORYH is an open-source ERP and CRM for teams using general-purpose AI agents. An agent reads the relevant policy, proposes a decision and requests an action. ORYH checks authority and consistency, then records the result. Changing the warehouse policy leaves the original order intact.

Each self-hosted deployment has one company. If your team already uses **oryh.ai**, go directly to
[hosted agent sign-in](connect-agent.md#hosted-workspace).

<a id="the-shape-of-the-thing"></a>

## What to try first

1. [Start the local trial](install.md) and [sign in](first-boot.md). A fresh
   database contains the fictional company **Northwind Instruments**.
2. [Connect a local agent](connect-agent.md) and ask for the customer and
   balance on an open invoice. Check the record in the console.
3. [Change one sentence](https://docs.oryh.ai/start/first-workflow/) and compare the two USD 100 review tasks with one agent.
4. [Preview and save a quotation draft](https://docs.oryh.ai/start/first-transaction/) in the trial. Verify the record before sending anything.
5. Read the [business rules](../business-rules.md) that guide an agent's
   decisions. The console shows who has access, which skills they receive
   and what actually happened.

For a company deployment, [choose an empty workspace](install.md#the-first-workspace)
**before the first start**. Restarting a deployment preserves its records.

## Read in order

| Step | Page |
|---|---|
| 1 | [Install](install.md) — requirements, the four services, configuration |
| 2 | [First boot](first-boot.md) — the credentials printed once, and signing in |
| 3 | [Connect your agent](connect-agent.md) — the device flow and the skill bundle |
| 4 | [Set up the workspace](workspace.md) — people, access, master data, rules |
| 5 | [Daily use](daily-use.md) — what each role actually does |
| 6 | [Administration](administration.md) — the console, screen by screen |
| 7 | [Operations](operations.md) — backup, upgrade, email, troubleshooting |

For why things are modelled the way they are, the design notes are separate
reading: [capabilities and skills](../capabilities-skills-api.md),
[the device flow](../device-flow.md), and the business-object notes.

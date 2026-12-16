# Connect your agent

Choose the server that holds your records. A hosted sign-in reaches your
company on `oryh.ai`. A [local trial](install.md) has a separate account,
a separate database and its own connection page.

## Hosted workspace

[Sign up on oryh.ai](https://oryh.ai/web/register) with a personal or work
email address. Open the verification link in your email to create your
workspace and sign in immediately. If your team already has a workspace,
ask your team administrator for an invitation.

Choose one client below and authorize it in your browser.
Hosted MCP needs no separate skill download.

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

In your browser, check the company and account before approving. Return to
your client and [check the connection](#check-the-connection).

<a id="why-it-is-not-a-copy-pasted-api-key"></a>

## Local trial or self-hosted workspace

The local trial uses `127.0.0.1:8080`. Run the agent on the same machine.
A remote agent or a separate container has its own loopback address.
For a shared installation, use the HTTPS address of your deployment in
place of the local address below.

### 1. Download the bootstrap skill

Open <http://127.0.0.1:8080/web/connect> or download the archive in a terminal.

```bash
curl -fL http://127.0.0.1:8080/api/v1/connect-skill -o oryh-connect.zip
unzip -l oryh-connect.zip
```

The bootstrap identifies the issuing deployment. Download it again when you
switch servers. Keep your administrator password and service key out of chat.

<a id="2-unzip-it-where-the-agent-looks-for-skills"></a>

### 2. Install the skill

Extract the archive so that `oryh-connect/SKILL.md` sits under the client’s
skills directory. Start a new session if the client has already scanned it.

| Client | Install from the download directory |
|---|---|
| Claude Code | `mkdir -p ~/.claude/skills && unzip oryh-connect.zip -d ~/.claude/skills` |
| Codex or Copilot CLI | `mkdir -p ~/.agents/skills && unzip oryh-connect.zip -d ~/.agents/skills` |
| Hermes | `mkdir -p ~/.hermes/skills && unzip oryh-connect.zip -d ~/.hermes/skills` |
| OpenClaw | `unzip oryh-connect.zip && openclaw skills install ./oryh-connect --global` |

### 3. Ask the agent to connect

Ask your agent to “Use oryh-connect to connect this device to my local ORYH workspace.”
Open the link in your own browser. Check the device name and short code
against the ones shown by your agent. Sign in with your local account and
approve only if they match.

<a id="4-what-the-agent-receives"></a>

### 4. Check the installed bundle

The workspace selects skills using [your permissions and the intended
audience](../capabilities-skills-api.md). The bootstrap contains no key.
In `v2026.12.15.1`, personal bundles contain no device key. The connection
helper stores credentials outside the skills directory. Downloading a new
bundle does not revoke any existing device.

A `v2026.12.12` bundle can contain a key. Keep it private and follow the
[device migration instructions](../device-flow.md#migration-and-revocation)
before replacing it. Verify access on the new device before revoking old keys.

## Check the connection

> Which workspace and account am I using? Read one open sales invoice and
> show the customer, currency and balance. If none is visible, say so.
> Do not create or change any records.

In a fresh **Northwind Instruments** workspace, look for the sales invoice
*Cascade Q4 Calibration Supply* in the console. Compare the customer and
balance with the agent’s answer. On an empty workspace,
a result with no invoices is expected. If the company is wrong, stop and
check which server the client used before asking it to write anything.

## Keeping it current

Ask the agent to run `oryh-skill-sync` to pick up updated local skills.
If access fails, check the device in **Access credentials** and reconnect
through `oryh-connect` if necessary. For hosted MCP, use the client's OAuth
sign-in instead.

## Next

Try [your first transaction](https://docs.oryh.ai/start/first-transaction/) in the sample company.

[Set up the workspace](workspace.md) or [try a daily task](daily-use.md).

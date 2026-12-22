# Connect your agent

Choose the server that holds your records. A hosted sign-in reaches your
company on `oryh.ai`. A [local trial](install.md) has a separate account,
a separate database and its own connection page.

## Copy a connection prompt {#copy-prompt}

[Start the Docker trial](install.md). Use an agent that can download files,
install skills and run Python 3. For a custom host or port, replace both
addresses in the prompt or copy it from your own server's `/web/connect` page.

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

After your first sign-in, change the generated password on the
[dashboard](http://127.0.0.1:8080/). If your client needs a new session
to discover skills, [check access](#check-the-connection) without authorizing again.

A cloud agent cannot reach your computer's loopback address. Keep the trial
private. If the agent cannot install skills or the server predates v2026.12.19,
use [manual installation](#manual-installation).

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

### Choosing an MCP endpoint

By default, both `/mcp` and `/mcp/v2` offer the same 12 standard tools:
reads use `oryh_read`, and writes use `oryh_write` with an idempotency key.

If an older client requires `oryh_request`, set
`ORYH_MCP_LEGACY_REQUEST_ENABLED=true` and restart the API. This reserves
`/mcp` for the eight legacy tools. Configure standard clients to use
`/mcp/v2` and authorize them separately. The two endpoints share business
records, permissions and Skills. The URL determines which tools are
available, not the client name. This is not a separate access control role.

Use the full endpoint URL as the OAuth resource. Existing authorizations
stay on `/mcp`. Changing paths requires a fresh sign-in. Upgrading a running
instance requires the database migration as well as the updated API.

### Manual installation

### 1. Download the bootstrap skill

Expand **Manual installation** at <http://127.0.0.1:8080/web/connect> or download the archive in a terminal.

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

In a fresh **Northwind Instruments** workspace, expect **Cascade Marine Lab**
and **USD 7,400** in the reply. To check the original document, open
*Cascade Q4 Calibration Supply* in the console. On an empty workspace,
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

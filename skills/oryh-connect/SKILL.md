---
name: oryh-connect
description: Use to connect a person's agent to a company's oryh — first run on a new machine ("connect oryh", "sign in oryh"), adding a second employer, or after any oryh skill hits 401. Opens the sign-in page, then installs that company's bundle with a fresh device key. The only oryh skill that works before login.
---

# Oryh Connect

Connect a device using the public bootstrap. Only the local helper handles
credentials. The person approves in their own browser. Every installation
has one company, one server and one signed-in user.

{{include:_common/answer-the-question.md}}

## Trigger Examples

- "Connect me to the company's oryh"
- "I need oryh at my other company too" — a person can work for two companies; each gets
  its own bundle, side by side, and this skill installs both.
- "oryh says my key is invalid" (any oryh skill returning `401 invalid API key`)
- First session on a new machine, before any other oryh skill can work.

## Required Inputs

```yaml
oryh:
<!-- only: bundle -->
  api_base_url: "{{ORYH_API_BASE_URL}}"  # every API path below hangs off THIS — already complete
<!-- /only -->
  base_url: "{{ORYH_BASE_URL}}"          # the console address, for links a person opens
  install_dir: <the agent's skills folder — where the oryh-skills-* directories
               live or should live>
```

## Connect and install

Run `python3 scripts/oryh_connect.py` from this skill's directory. Resolve the
path from this file. Keep the process running, show the verification link
and short code and device label it prints, and wait for the person to approve in their browser.
Never poll manually, open private files, ask for secrets or log response bodies.
The helper handles POST `<api_base_url>/auth/device/start`, polling and
installation. If approval expires, start again with a new code.

Each `oryh-skills-*/` directory has a public manifest. Check its API address
and environment before reporting a connected company. The helper installs
`oryh-skills-<slug>/` beside this skill and refuses to overwrite a different
account. To use a separate skills folder pass `--install-dir <folder>`.
Use `oryh-<slug>-skill-sync` for later updates. Downloading a bundle leaves
all device keys active. Revoke an old device in Access credentials.

## Upgrade an old installation

Download the current bootstrap from this deployment first. For an older
`oryh-skills/` or company directory without a profile, run the same helper
with `--migrate <old-directory>`. It checks the account, stages the download,
verifies private storage and replaces only that directory. Never inspect the
old skill text. Append `--reconnect` for browser approval if the old key has expired.
Tell the person that old copies held a key. If they know
which private refresh file belongs to this device, they may also supply
`--legacy-refresh-file <path>` for rotation. Otherwise reconnect and revoke
the old key in the console. Remove legacy archives and backups securely.
On failure keep the original files and report the error.

## If Your Runtime Speaks MCP

Some runtimes (Claude Code, Codex and others that implement the Model
Context Protocol) can connect without any skill files at all: add oryh as
an MCP server at `{{ORYH_BASE_URL}}/mcp`. The runtime discovers the
authorization server from `{{ORYH_BASE_URL}}/.well-known/oauth-authorization-server`,
opens the browser for the person to sign in and approve (authorization
code with PKCE), and holds an expiring access token it refreshes itself —
no key is ever written to disk. Behind that door the same three layers
arrive: tools are the REST contract bound one-to-one, **prompts are these
very skills** (read the desk's prompt before calling tools — the judgement
is there, not in the tool descriptions), and resources are their reference
files. The door is the same door: capabilities, permissions and the audit
trail are exactly what a skills-only agent gets.

Both paths coexist. A runtime without MCP installs the bundle exactly as
above; a runtime with MCP may skip the bundle. Nothing about the company's
side changes either way.

## Reference

- [references/api.md](references/api.md): exact endpoints and response shapes.

Chinese request aliases and original example wording are available in
[locale examples](locales/zh-CN/examples.json); preserve user-provided names and text.

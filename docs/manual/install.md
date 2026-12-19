# Run ORYH with Docker Compose

## What you need

Use Git and Docker with Compose v2 or later. Allow about 2 GB of RAM for
the four core services and keep port 8080 free. The commands use a POSIX
shell on macOS, Linux or WSL. The local trial runs without a hosted account.
Use a local agent with permission to download files, install skills and run Python 3.

## Get it running

### Try the prebuilt release

In a fresh terminal, run the following commands in a new directory.
The checkout, API and console use the same release tag. The gateway listens
only on this computer. To start with your own company, [disable sample
data](#the-first-workspace) before the first `docker compose up`.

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

### Open your agent and paste this prompt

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

## Explore the demo workspace

Stay in the same chat to [route two USD 100 quotes](https://docs.oryh.ai/start/first-workflow/).
Ask the agent to change one sentence in the trial rule between submissions.
It should find two open reviews, one for Avery and one for Blair. ORYH
keeps the rule version cited on each task. You need one account and one agent.

After the first sign-in, replace the generated password with **Change password**
on the [dashboard](http://127.0.0.1:8080/). To compare the saved invoice with
the answer in chat, choose **View sample invoice**. For a different address
or client, see [connection options and manual installation](connect-agent.md).

Existing databases keep their data. To try the sample company from scratch,
use a new directory and a unique Compose project.

### Keep the trial settings

Compose reads the image names, versions and loopback binding from `oryh-trial/.env`
even in a new terminal. Run later commands in that directory. Environment variables
exported in your shell take precedence. Check `docker compose config --images`
and `docker compose port gateway 8080` if the version or address differs.
Keep this checkout for the pinned trial and use a separate directory for source builds.

### Build from source

For development, use a separate terminal and checkout. Stop the trial first
if it is already using port 8080.

```bash
git clone https://github.com/AIE-enginehub/Oryh.git
cd Oryh
printf '%s\n' ORYH_CONSOLE_PORT=127.0.0.1:8080 >> .env
docker compose up -d --build --wait
```

After startup, [open your agent and paste the same prompt](#open-your-agent-and-paste-this-prompt).

### Check the services and sign in

Run `docker compose ps`. All four services should report healthy.

| Service | Purpose |
|---|---|
| `db` | PostgreSQL 16 stores the workspace records. |
| `api` | FastAPI applies migrations on startup and handles requests. |
| `console` | The browser console displays records and settings. |
| `gateway` | nginx publishes the local port. |

Check `info.version` in <http://127.0.0.1:8080/openapi.json>. For the prebuilt
trial it should be `2026.12.19`. If PostgreSQL reports `No space left on device`,
check the Docker disk image as well as free space on the host.

Use the device link from your agent to sign in. See [first boot](first-boot.md)
if you need to recover the password.

Use `docker compose stop` to pause the trial and `docker compose start` to
resume it. For the source checkout, rerun `docker compose up -d --build --wait`
after an edit. A restart preserves your database. The `-v` flag on
`docker compose down` deletes the database volume.

## Configuration

Configuration lives in a `.env` file next to the compose file. The four core
services have defaults. The prebuilt trial uses `.env` to pin both images and the local address.
`.env.example` documents the full set; these are the ones that matter for a
real deployment.

### The address it answers on

```bash
ORYH_CONSOLE_PORT=127.0.0.1:8080          # the port the gateway publishes
ORYH_BASE_URL=https://oryh.example.com
```

Leave `ORYH_BASE_URL` unset only for a loopback trial on the same computer. For access from other machines, configure TLS at the proxy, keep the upstream private and set `ORYH_BASE_URL` to the canonical HTTPS origin. Verify the origin in a new skill bundle and an invitation. SMTP requires an explicit origin for invitation and password-reset links.

### The first workspace

Read only on the boot that creates the workspace, and inert forever after.
The defaults use the demo dataset and the `admin@oryh.local` sign-in.
For a fresh workspace with your own data, set the following in `.env` before
starting Compose:

```dotenv
ORYH_STANDALONE_SEED_SAMPLE=false
ORYH_STANDALONE_COMPANY_NAME=Acme Ltd
ORYH_STANDALONE_ADMIN_EMAIL=admin@acme.example.com
ORYH_STANDALONE_ADMIN_PASSWORD=
```

Leaving the password empty is the better default: a generated password is
printed once and cannot have been committed to anything. See
[first boot](first-boot.md).

To load the fictional dataset into an existing evaluation workspace, run
`docker compose exec api python scripts/seed_sample.py`.

### Language

```bash
ORYH_LOCALE=en                              # en (default here) or zh
```

What the server itself writes and seeds: the shipped vocabularies (leave
types, expense categories, payment methods and the rest), the capability
catalogue, system emails, the console shell. A self-hosted deployment is
English unless this says `zh`. Web pages follow the browser's language on
their own; skills and business rules are the workspace's own text and
carry whatever language their authors wrote.

### Email

```bash
ORYH_EMAIL_BACKEND=console      # the standalone default
```

`console` prints every outbound message — invitations, password resets — to
the `api` service log instead of sending it. That is deliberate: a fresh
standalone box has no mail relay, and invitations must still be usable from
`docker compose logs`. Switch to real delivery when you have a relay:

```bash
ORYH_EMAIL_BACKEND=smtp
ORYH_SMTP_HOST=smtp.example.com
ORYH_SMTP_PORT=465
# ssl: implicit TLS, usually port 465. starttls: usually port 587.
ORYH_SMTP_SECURITY=ssl
ORYH_SMTP_USER=service@example.com
ORYH_SMTP_PASSWORD=...
ORYH_SMTP_FROM=service@example.com
```

`ORYH_SMTP_USER` and `ORYH_SMTP_PASSWORD` can stay unset with a relay that
authenticates by your egress IP. `ORYH_BASE_URL` cannot — see above.

### The database password

```bash
ORYH_APP_DB_PASSWORD=change-me
```

The API connects at runtime as a restricted `oryh_app` role so row-level
security applies; migrations use the owning role. Set this to something of
your own before the deployment holds real data.

## Next

[First boot](first-boot.md) — the credentials, and what to do with them.

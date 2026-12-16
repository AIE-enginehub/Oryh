# Operations

## Back up

Back up PostgreSQL for workspace records and history. Separately preserve deployment settings, any external files and the credentials needed to restore service in a protected location. Limit access to the database dump.

```bash
docker compose exec -T db pg_dump -U ofbiz -d oryh > oryh-$(date +%F).sql
```

Restore into an empty database on a **separate, fresh volume**. Keep the
original database and backup intact. Bring up only `db` in the new Compose
project and wait for it to report healthy before importing the backup.
Replace the example filename with your own. Start the remaining services
after the import so first boot sees the restored workspace.

```bash
docker compose up -d db
docker compose ps db
```

Once `db` is healthy, restore the backup and start the application.

```bash
docker compose exec -T db psql -U ofbiz -d oryh < oryh-2026-08-29.sql
docker compose up -d --wait
```

The restore prints `ERROR:  role "oryh_app" does not exist` for every grant
in the backup. That is expected: the restricted runtime role is created by the
API's first start, which grants it again. The `api` log then reports that the
workspace already exists.

Take one before every upgrade. Test a restore before you need one.

## Upgrade

Back up the database. If it still contains legacy inventory snapshots, follow
the [inventory snapshot retirement guide](https://github.com/AIE-enginehub/Oryh/blob/v2026.12.15.1/docs/development/retire-inventory-snapshots.md)
before upgrading. The migration stops if the legacy table contains rows.

### Upgrade the prebuilt images to v2026.12.15.1

The update from `v2026.12.15` keeps schema revision `0138`. After backing
up, follow the image update steps below. Keep your existing database and
device profiles. After startup, compare a known invoice balance in the list
and detail views. Sample shortcuts appear only in a seeded workspace.

#### Additional checks for v2026.12.12

Pause writers, including any automation. Restore a backup into an isolated
PostgreSQL instance and rehearse the upgrade there first. The API applies
three migrations on startup, from revision `0135` through `0138`:

- **0136 — stock transfers.** Check for multiple postings of the same
  transfer line at one stock position in the same direction. A duplicate
  blocks the new unique index. Review the original movements with the data
  owner. A compensating movement alone does not remove duplicate index keys.
- **0137 — transfer requests.** The old `fulfilled_quantity` counter must
  equal the sum of quantities on all linked transfer lines (zero if none).
  Resolve discrepancies against the source records before the counter is
  removed. Sent and received quantities now reflect posted movements.
- **0138 — store reports.** Review reports without `store_id`. A trimmed
  name or code must match exactly one store in that tenant without a
  store/day collision. Missing, ambiguous or conflicting matches stop the
  upgrade. Confirm the store with the data owner; never guess or discard
  a revision.

If a check fails, preserve the original records, resolve the discrepancy
and repeat the rehearsal. Do not skip or stamp migrations. For rollback,
restore the pre-upgrade backup and the previous checkout and images together.

#### Update the images

Use the same Compose project and data volume. Fetch the tag in the existing
checkout, preserve local configuration, and set `ORYH_API_TAG`,
`ORYH_CONSOLE_TAG` and, if used, `ORYH_RUNNER_TAG` to `v2026.12.15.1`.
Use the [matching GHCR image names](../../README.md#running-it) and remove
any stale shell overrides before starting the services.

```bash
git fetch origin tag v2026.12.15.1
git switch --detach v2026.12.15.1
docker compose up -d --pull always --no-build --wait
```

Before resuming writes, verify API version `2026.12.15.1` in `/openapi.json`,
then check a known record. When upgrading from `v2026.12.12`, also review
transfers and reports and update integrations:

- Use `store_id` or `store_code` for daily reports. Writers need
  `store_report.record`. Revisions replace the whole report. Read totals
  per currency.
- Refresh the MCP tool list. Replace deprecated `oryh_request` calls with
  `oryh_read` for GET or `oryh_write` with an idempotency key for writes.
- [Migrate existing device bundles](../device-flow.md#migration-and-revocation)
  with the new bootstrap. Verify the correct workspace and a read-only
  request, then revoke any replaced device keys. Downloading skills does
  not revoke old credentials. Check the [runner credential file](#run-the-flow-runner)
  before restarting optional automation.

### Source checkouts

The following commands apply to a source checkout on a branch. A trial pinned
to a release tag does not track a branch. When upgrading a tagged installation,
match the Compose checkout and all image tags to the target release.

```bash
git pull
docker compose up -d --build --wait
```

Migrations run on start and are idempotent, so a restart on the same version
is a no-op. Watch the API log through the first start after an upgrade:

```bash
docker compose logs -f api
```

`ensure_standalone_tenant` runs on every start and will report that the
workspace already exists. That line is expected — it means the bootstrap
correctly refused to touch a live workspace.

## Email

Until you configure SMTP, `ORYH_EMAIL_BACKEND=console` prints outbound mail to
the API log instead of sending it. That is usable for a handful of
invitations:

```bash
docker compose logs api | grep -A6 "\[oryh email\]"
```

Before switching to SMTP, enable TLS for the shared deployment and set `ORYH_BASE_URL` to its canonical HTTPS origin. Invitations and password resets need that address. Treat console email logs as sensitive because they contain working links.

## Run the Flow Runner

**Optional.** New developers should [try their own agent first](https://docs.oryh.ai/concepts/flow-runner/#use-your-own-agent).
If you call it yourself or use your own scheduler, skip this section.
Use Flow Runner when you want ORYH to check subscribed queues and start an
agent for you. The agent interprets rules and can assign tasks, advance
documents or create authorized follow-up records. Keep only one driver per queue.

The `flow-runner` Compose profile starts it as a fifth service. Its Docker
image already includes the Pi agent runtime. Start the
[core stack](install.md#get-it-running) first so you have a workspace.

### 1. Configure workspace and model access

Use the `workspace id` from [first boot](first-boot.md) as `tenant_id`.
Issue a dedicated service key in **Access credentials** or use the first-boot
`agent key`. If you do not have the ID, call `GET /api/v1/tenant` with the
service key in the `X-API-Key` header and use the returned `data.id`.

Copy `flow-runner-credentials.example.json` and `flow-runner-provider.example.json`
to a private directory outside the checkout, removing `.example` from the
filenames. If your checkout has no templates, create the files as shown below.
Only edit the copies. The runner container must be able to read them as UID 10001.

`flow-runner-credentials.json`:

```json
[{"tenant_id": "<workspace id>", "api_key": "<workspace service key>"}]
```

`flow-runner-provider.json`, shown here with an Anthropic provider key:

```json
{"ANTHROPIC_API_KEY": "<your key>"}
```

In the checkout's `.env`, point Compose to those files and select a model
available to your provider account:

```dotenv
ORYH_RUNNER_CREDENTIALS_HOST_FILE=/absolute/path/to/flow-runner-credentials.json
ORYH_RUNNER_PROVIDER_HOST_FILE=/absolute/path/to/flow-runner-provider.json
ORYH_RUNNER_PI_BINARY=pi
ORYH_RUNNER_PI_PROVIDER=anthropic
ORYH_RUNNER_PI_MODEL=<your-model-id>
```

Set the provider, model ID and key variable together if you use another
provider. For a polling-only check, leave `ORYH_RUNNER_PI_BINARY` empty and use
`{}` in the provider file. The stub adapter polls and can record run
information without making model calls or advancing documents.

### 2. Set up one workflow

Pick a document family, such as sales quotations, and set up an approver with
an employee record. Use [business rules](../business-rules.md) to publish an
`approval_flow` rule for that family. The rule must be in force for the date
of the test and name approvers the agent can resolve in the workspace.

The public checkout requires an installed driver skill. In a disposable
workspace, you can [import the example](https://docs.oryh.ai/concepts/flow-runner/#run-with-pi).
For your own workflow, use
`oryh-skill-author` with an administrator's connected agent, or import a skill
directory that you already maintain. The skill needs the matching advance
capability in its frontmatter, such as `required_capability: quotation.advance`,
and instructions to read the approval rule and route eligible documents through
the ORYH API. Use the workspace's rule for approver selection.

To import a local skill directory, replace the example path and set
`TENANT_ID` to your workspace ID:

```bash
docker compose exec api mkdir -p /tmp/oryh-workflow-skill
docker compose cp ./my-flow-skill/. api:/tmp/oryh-workflow-skill/
docker compose exec api python scripts/import_skill.py /tmp/oryh-workflow-skill --tenant-id "$TENANT_ID"
```

After creating or importing the skill, sync the workspace defaults:

```bash
docker compose exec api python scripts/sync_tenant_defaults.py
```

The sync creates missing subscriptions for built-in document families with a
matching active skill. It preserves existing subscriptions. Check **Flow agent**
in the console, or `GET /api/v1/flow-subscriptions?enabled=true`, for an enabled
subscription with the expected `entity_type` and `driver_skill`.

### 3. Start the service and verify a document advances

For the **prebuilt trial**, set `ORYH_RUNNER_IMAGE=ghcr.io/aie-enginehub/oryh-flow-runner`
and `ORYH_RUNNER_TAG=${ORYH_API_TAG}` after `ORYH_API_TAG` in the existing `.env`.
With the core services already running, start just the runner:

```bash
docker compose --profile flow-runner up -d --pull always --no-build --no-deps flow-runner
```

For a [source build](install.md#build-from-source), omit the prebuilt image
settings and use the build command instead:

```bash
docker compose --profile flow-runner up -d --build --wait
```

For either installation, check the service and its log:

```bash
docker compose --profile flow-runner ps
docker compose --profile flow-runner logs --tail=100 flow-runner
```

Look for `adapter=pi` and a message that the workspace is being driven. Submit
a test document that matches the subscription and has no open approval task.
Check the run under **Flow agent**, then verify the expected task, assignment
or state change on the document itself. A running container only confirms that
the process started.

If the runner remains idle, verify the workspace ID and service key, the
subscription and its queue filter, and the effective date and document family
of the published approval rule. If a run fails, inspect its recorded error and
the runner log for a missing skill or provider authentication failure.

Stop automated routing while leaving the core stack running with
`docker compose --profile flow-runner stop flow-runner`.

## Troubleshooting

**A service is not healthy.**

```bash
docker compose ps
docker compose logs api
docker compose logs gateway
```

The API's own health endpoint is `/healthz`. The gateway's is `/_health`.

**The console loads but nothing works.** Usually the API is still running
migrations, or failed them. `docker compose logs api` says which.

**Links in emails point at the wrong host.** Set `ORYH_BASE_URL` and restart
the API.

**An agent gets `401 invalid API key`.** The credential is gone or disabled.
Reconnect with `oryh-connect`; check the key's state under *Access
credentials*.

**An agent has skills for the wrong deployment.** A bundle carries the address
of the deployment that issued it. Download `oryh-connect` from the deployment
you actually mean and connect again.

**A skill reaches nobody.** The skills screen shows *targeted · nobody* for a
skill aimed at named people with none named. Name someone. *Runner only* is
different: the approval-flow skills ship that way on purpose.

**The port is taken.** Set `ORYH_CONSOLE_PORT` and restart.

## Deleting things

```bash
docker compose down            # stop; the data volume survives
docker compose down -v         # stop AND permanently delete the database
```

The second one is unrecoverable. There is no soft delete and no second copy.

## Reporting a problem

For ordinary bugs, give the release, minimal reproduction and sanitized error in a [GitHub issue](https://github.com/AIE-enginehub/Oryh/issues). Remove credentials, invitation and reset links, personal details and customer data from excerpts. Never post raw startup logs.

For a suspected vulnerability, follow the [security policy](https://github.com/AIE-enginehub/Oryh/blob/main/SECURITY.md) and choose **Security → Report a vulnerability** on GitHub. Keep the report private and use synthetic data.

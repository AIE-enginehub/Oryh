# First boot

Just started Docker? Open your local agent and paste the [connection
prompt](connect-agent.md#copy-prompt). Wait for the device link before
looking up the password in your own terminal. Personal device approval
does not use the workspace service key.

## What happens on the first start

Before the API serves anything, its container runs a fixed chain:

```text
alembic upgrade head          # create or update the schema
bootstrap_db_roles.py         # create/refresh the restricted runtime role
sync_tenant_defaults.py       # install the provisioned defaults
ensure_standalone_tenant.py    # create the workspace and load demo records on first boot
```

The last step is the one that matters to you. A standalone deployment has
exactly one workspace, so there is no registration flow to complete: the first
boot creates the company, its first administrator and a service key for
connecting agents, and prints all three.

It prints them **once**, on the boot that created them, and never again. The
check is deliberately blunt — if any workspace already exists, the script says
so and exits without touching it. It will not "fix" a live workspace on
restart.

## Get the credentials

They land in the `api` service log, after a hundred lines of migration output:

```bash
docker compose logs api | grep -A6 "standalone workspace created"
```

```text
================================================================
  oryh standalone workspace created
  company:   Northwind Instruments
  workspace id: <workspace-id>
  console:   sign in as admin@oryh.local
  password:  <generated password>   (change it after first sign-in)
  agent key: <workspace-service-key>   (service key for connecting agents)
  This is printed ONCE. Store it now.
================================================================
```

The `password:` line appears only when the password was generated here. If you
set `ORYH_STANDALONE_ADMIN_PASSWORD` yourself, it is presumed you already know
it and it is not echoed.

For [Flow Runner](operations.md#run-the-flow-runner), `workspace id` is
`tenant_id`. The `agent key` is an ORYH service key, not a model provider
key. If an older image did not print the ID, use the lookup in that guide.

**Store the generated credentials privately.** The workspace service key has broad access. Use a personal [device authorization](connect-agent.md) for everyday work. Keep the startup log, invitation and password reset links out of chat and issue reports.

## Sign in

Open the device link from your agent, sign in and compare the device name
and code before authorizing. Return to chat to check the workspace and invoice.
After your first sign-in, select **Change password** on the
[dashboard](http://127.0.0.1:8080/), enter the current password and confirm
the new one. Other browser sessions will need to sign in again. Older releases
without this action can use the reset link described below.

The default Northwind Instruments workspace contains fictional employees,
customers, documents and published rules. If you set
`ORYH_STANDALONE_SEED_SAMPLE=false` before first boot, it starts without those
records. [Connect your agent](connect-agent.md) to work with the records in
either workspace.

## If you lost the credentials

There is no second printing, and re-running the script will not help: the
workspace exists, so it exits without doing anything. Recovery depends on what
you still have.

**You know the administrator's email address.** Use the console's password
reset. With the default `ORYH_EMAIL_BACKEND=console`, the reset email is not
sent anywhere — it is printed to the API log, link and all:

```bash
docker compose logs api | grep -A6 "\[oryh email\]"
```

Open the link it contains and set a new password.

**You need another agent key.** Issue one from the console under **Access
credentials**; you do not need the bootstrap key back. See
[administration](administration.md).

**You have nothing and the workspace is empty anyway.** Starting over is
cheap while there is no real data in it — but understand exactly what it
destroys:

```bash
docker compose down -v      # -v DELETES the database volume, permanently
docker compose up -d
```

Never run that against a deployment that holds records you care about.

## Next

[Connect your agent](connect-agent.md).

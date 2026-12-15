# Device sign-in and bundle credentials {#device-sign-in-and-credential-free-skills}

<a id="agent-self-connect-the-browser-device-flow"></a>
<a id="the-problem"></a>
<a id="testing"></a>
<a id="api-contract"></a>
<a id="key-model-two-mint-paths-different-semantics"></a>

## Check your version

Start with [Connect your agent](manual/connect-agent.md). For hosted MCP, use browser OAuth. For a downloaded skill, inspect the bootstrap with `unzip -l oryh-connect.zip` before choosing a procedure.

| Action | [Public v2026.12.12](https://github.com/AIE-enginehub/Oryh/blob/v2026.12.12/docs/device-flow.md) | Public v2026.12.15.1 with `scripts/oryh_connect.py` |
|---|---|---|
| Public bootstrap | No personal key | No personal key |
| Personal bundle | May contain a device key. Protect the entire directory. | Credentials live in a separate private profile. |
| Device downloads its own bundle | Keeps the existing key | Keeps the existing key |
| Administrator issues a personal bundle | Invalidates the user's previous active keys | Download alone leaves credentials unchanged |

## Legacy procedure (v2026.12.12)

Install the issuing deployment's `oryh-connect` skill. Ask it to connect this device. The skill starts `POST /api/v1/auth/device/start` and keeps the device code private. Verify the issuer, device and short code in your browser before approving. The approved `POST /api/v1/auth/device/token` response is delivered once. Check the signed-in company after `GET /api/v1/my/skill-bundle`. Use `oryh-skill-sync` to refresh existing skills.

A new device authorization adds a device. Explicitly revoke a lost device in **Settings & automation → Access credentials**. For older installations, use the migration procedure below with a fresh v2026.12.15.1 bootstrap.

<a id="distribution-how-people-get-the-bootstrap-skill"></a>

## Connect a device on v2026.12.15.1 {#the-flow}

The rest of this page applies only when the issuing server supplies `scripts/oryh_connect.py`. Confirm that file exists before running any helper command.

Download the bootstrap from the issuing site's `/web/connect` page or
`GET /api/v1/connect-skill`. Extract it under the runtime's skills folder.
Run `python3 scripts/oryh_connect.py` from the extracted connect directory.
Only this local process handles authorization responses. The agent relays
the verification link and user code and waits for completion.

<a id="the-approval-page"></a>

1. The helper reads the API address from `connection.json`, starts
   `POST /auth/device/start` and keeps the device code private.
2. Open the displayed link in your own browser. Verify the device and short
   code, sign in, and approve. Denying the request or letting it expire
   leaves the installation unchanged.
3. The helper polls `POST /auth/device/token`. An approved poll consumes the
   authorization once and clears both server-side handoff fields. If this
   response is lost, start a new sign-in and revoke the unused device.
4. The helper checks `GET /auth/me` and `GET /my/skill-bundle`, extracts the
   matching company into a staging directory, saves and verifies the private
   record, then replaces the installation. It refuses redirects and mismatched
   profiles. The bootstrap stays independent of the company directory.

API paths are relative to the configured API root. Pin `ORYH_BASE_URL` to
the canonical HTTPS site in production. Personal profiles require HTTPS outside loopback. Install scripts only from a trusted
deployment. A bundle still contains private workplace information, including
names, permissions and tenant-authored instructions.

## Two employers on a helper installation {#two-employers-one-agent}

The public manifest identifies the company, deployment and principal.
Format 2 records `credential_file` and uses `credential_profile` as the file stem. It is the hex SHA-256
digest of Python's default `json.dumps` serialization of the array
`[api_base_url, environment_id, tenant.id, principal_id]`, encoded as UTF-8.
The API root has no trailing slash. The deployment ID may be null.
The principal is `user:<user-id>` for personal devices or `service:<key-id>`
for unattended jobs. A key ID is a public row identifier.

A company installs under `oryh-skills-<slug>/` using the deployment brand.
When two installations would occupy the same directory, pass a different
skills parent with `--install-dir <directory>`. Do not rename or merge them.

<a id="after-connecting"></a>

## Local credentials with the helper {#local-credentials}

The four helpers (`oryh_request.py`, `bulk_import.py`, `upload_attachment.py`
and `import_documents.py`) share `oryh_credentials.py`. The path is
`~/.oryh/credentials/<credential_profile>.json`. Personal records hold
`api_base_url`, `environment_id`, `tenant_id`, `tenant_slug`, `principal_id`,
`credential_profile`, `api_key`, `refresh_token` and `expires_at`. Never open
these files in an agent, attach them, sync them, or put them in source control.

- Installed helpers resolve the manifest next to the skill, independent of
  the working directory. They use `--credentials <path>` first, followed by
  `ORYH_CREDENTIALS` and then the profile path. `--profile <id>` must match
  the installation. A URL override may only repeat the same API root.
- Standalone automation outside an installation supports `--api-key`, then
  `ORYH_API_KEY`, then private files. Raw keys require an explicit server
  (`--base-url` or `ORYH_BASE_URL`) and are rejected with a bound profile.
  Prefer the file interface. Command arguments and environment variables
  can be observed by other processes. Only migration reads legacy skill text.
- Service automation provisions a private record with the service bundle's
  public binding fields and its separately issued API key. Omit expiry and
  refresh fields. The hosted runner passes only the path to a per-run file
  and pins its internal transport address separately. It removes the file on
  exit, including error and timeout paths. Personal sign-in is never used.
- A personal helper renews a nearly expired pair or handles an explicit
  expired-key 401. A file lock serializes re-reading, POST to
  `/auth/token/refresh` and atomic replacement with a new pair and expiry.
  After a concurrent rotation it uses the winner's pair. At most one
  business request retry is allowed. A revoked device needs a new sign-in.

<a id="security-properties"></a>

### Permissions and limits

On POSIX, the credential directory is mode `0700` and private files are
`0600`. The helpers reject shared or linked files. On Windows the path is
`%USERPROFILE%\.oryh\credentials\<credential_profile>.json`. Creation uses
[icacls](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/icacls)
to remove inheritance and grant the current account full control. An ACL
setup error aborts the write. Check existing directories and externally
provisioned files for extra grants before use. Use a local ACL-capable volume.

These records are plaintext accessible to their owner. This design keeps
secrets out of skill context, model-visible commands, and normal helper
output. A process with arbitrary access as the same OS user can still read
them. Shared machines need separate OS accounts or a sandbox. MCP continues
to use its own OAuth client.

<a id="migration-and-revocation"></a>

## Helper migration and revocation {#migration-and-revocation}

Use a fresh copy of the issuing site's bootstrap. From its directory run

```sh
python3 scripts/oryh_connect.py --migrate /path/to/oryh-skills-company
```

A valid old device key can migrate without another browser sign-in. The
helper checks the selected installation's server, tenant and environment.
The same command supports an unprefixed `oryh-skills/` with a matching
manifest. A bad download or failed private write keeps the previous
installation. Never unzip over a live legacy tree. For an expired or revoked
key, use `--migrate <old-directory> --reconnect` to sign in via the browser.

If you know the matching private refresh file, append
`--legacy-refresh-file /path/to/company.refresh-token`. The server checks
both halves before rotating this device. A slug alone cannot identify the
issuer. The helper removes the old refresh file after verifying the replacement.
Otherwise the original key remains valid until expiry or revocation. Sign in
again and explicitly revoke the old device under **Access credentials**.
Do this for all exposed copies, including archives, backups and agent history.

On these helper installations, the admin download `POST /users/{id}/skill-bundle` and self-service download
`GET /my/skill-bundle` issue no credentials and revoke no devices. Existing
devices keep working. Use `GET /my/skills/manifest` to check for changes,
then run `python3 scripts/oryh_connect.py --sync` from the installed sync skill.

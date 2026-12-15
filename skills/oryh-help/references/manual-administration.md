<!-- generated from docs/manual/administration.md by the help-references sync (sync_help_references) — edit the source, not this file -->

# Administration

The console has four areas. A role can hide a screen or limit the records it shows. Check the signed-in workspace and permissions before treating an empty view as evidence that nothing happened.

<a id="dashboard"></a>
<a id="activity-records"></a>

## Workspace

- **Dashboard** shows the overview and shortcuts.
- **To-dos** shows assigned work. A personal queue needs a linked employee. Check that link if a new user has no queue.
- **Approval log** shows recorded decisions for authorized readers. Search for the document, then compare the actor and decision with the current document state. A decision and a subsequent transition are distinct events.

<a id="master-data"></a>

## Business data

| Screen | What to check |
|---|---|
| Business objects | Find a quotation, expense or custom record and open its details. |
| Financial statements | Compare the period and currency with the posted journal. |
| Data browser | Inspect collections available to your account. |
| Customers, Products, Vendors | Match master records before importing or issuing a document. |
| Projects, Resources | Verify project and resource identities before logging time or booking. |

<a id="people-access"></a>

## Team & access

1. Create or locate the personnel record under **Employees**.
2. Invite the person under **Users**. Check activation, role and the employee link. A user can sign in without a personnel record.
3. Under **Roles & permissions**, grant only the tasks and read scopes needed. A role change can affect several people. Check one allowed task and one out-of-scope read as the intended user.

See workspace setup for invitations and examples of scoped grants.

<a id="objects-rules"></a>
<a id="skills-distribution-and-credentials"></a>

## Settings & automation

**Object types** defines fields and permitted transitions. A custom type needs its own name, schema and lifecycle. Use the built-in collection for a customer or a product. Review versioned rules with `oryh-business-rules`.

**Skills** shows who receives each skill. A targeted skill with no recipients reaches no personal bundles. Check the audience as well as the role, then sync an installed bundle. The public release ships rule templates. Hosted approval drivers are maintained separately.

**Access credentials** lets authorized users issue or disable keys. In `v2026.12.15.1`, downloading a personal bundle neither issues nor revokes credentials. A disabled or inactive user may also explain failed authentication. Revoke lost devices explicitly. When upgrading from `v2026.12.12`, follow the device migration procedure and retire old embedded keys after verifying the new connection.

**Flow agent** shows subscriptions and runs. If a subscription is **parked**, repeated runs found waiting documents and moved none. The subscription can still look enabled.

1. Check the run reason, active driver, applicable approval flow and approver's employee record. The setup report lists parked subscriptions under `flow_driving`.
2. Fix the cause. Publishing the next approval flow for that family clears its park. For a different cause, an authorized operator with `keys.manage` can send `{"clear_park": true}` to `PATCH /api/v1/flow-subscriptions/{id}` after the fix.
3. Verify one eligible document moved and only one intended task was assigned. See Flow Runner setup.

## The API

Open `/redoc` for the deployed contract or `/openapi.json` for the schema. Each request is checked against the identity that makes it.

## Next

Operations covers backups, recovery, upgrades and troubleshooting.

# Set up the workspace

In the Northwind Instruments trial, inspect the sample people and rules before
changing anything. For your own company, use a separate deployment and
[disable the sample data before first boot](install.md#the-first-workspace).
Set up people, access, master data and rules in that order.

Ask an administrator's agent to run `oryh-workspace-setup`. It reads the existing configuration and asks what the company needs. Use `oryh-master-data` for records, `oryh-access-admin` for grants and `oryh-business-rules` for policies. Review the proposed changes and verify them in the console.

## People and sign-in identities {#people-two-different-records}

- A **user** is a sign-in identity: an email address, a password, a role.
  Someone who never signs in does not need one.
- An **employee** is a personnel record: name, employee number, the person the
  documents refer to. Timesheets, leave balances and payslips hang off this.

They are linked, but they are not the same record, and either can exist
without the other. A contractor you pay but who never signs in is an employee
with no user. An external auditor who signs in to read approval history is a
user with no employee profile — and the console will tell them so on the
to-dos screen, because a personal work queue needs a personnel record to be
about.

**Invite users** under *Team & access → Users*. The invitation
is an emailed link. With the standalone default `ORYH_EMAIL_BACKEND=console`
nothing is actually sent — the message, link included, is printed to the API
log:

```bash
docker compose logs api | grep -A6 "\[oryh email\]"
```

Share the link privately with the intended recipient. Configure SMTP and a canonical HTTPS origin for team invitations. See [installation](install.md).

**Create employee profiles** under *Team & access → Employees*, or
have an agent import them in bulk with `oryh-master-data`.

## Access: roles and capabilities

Under *Team & access → Roles & permissions*.

A role is a named bundle of capabilities. Capabilities are verbs, sometimes
scoped to an object type — `timesheet.submit_own`, `payroll.read`,
`purchase_order.manage`. A person's agent can do exactly what that person's
role grants, never more: the credential decides, not what the agent says about
itself.

Start with the roles the workspace was provisioned with, and add capabilities
as real work demands them rather than up front. The fastest route is a
sentence to an administrator's agent — "let Xie Ting place purchase orders" —
which `oryh-access-admin` turns into the right grant.

Review access from the employee's perspective.

- **Sensitive reads.** Grant `payroll.read` only to roles that need to inspect other people's pay.
- **Personal documents.** Ownership and approval assignments can grant access to individual records. For wider access, check the family's `read_all` grant, such as `order.read_all` or `crm.read_all`, and any equivalent operational grants.
- **Shared records.** Check the appropriate read capability for invoices, payments, purchase orders, shipments, stock, business objects and accounts. For instance, `invoice.manage:sales` implies a sales invoice read. `business_object.write:warranty_card` gives access within that type. Start external roles with only the necessary scopes. Personal participation can also give limited visibility in supported families.
- **Instructions and access.** Skill calibration changes how an agent works. It cannot widen server permissions. Test each role with one allowed task and one restricted read.

See [capabilities and skills](../capabilities-skills-api.md) for the release-specific map.

## Master data

Look under **Business data** for **Customers**, **Products**, **Vendors**, **Projects** and **Resources**. The visible screens depend on your permissions. Use `oryh-master-data` to load or check related records in bulk.

| First task | Records to verify |
|---|---|
| Quote a product | Customer, contact, product or SKU and agreed price |
| Ship a sale | Sales channel, store, eligible facilities in priority order and inventory positions |
| Plan a production run | Finished product, raw materials and active bill of materials |
| Record work or reserve a room | Project for the time entry or resource for the booking |

Begin with the dependencies for a single real document. Inspect a small import before expanding it.

## Company rules

Use `oryh-business-rules` to inspect draft templates and any published versions. Choose one question, such as who approves a quotation above a discount threshold. Record the owner, exceptions and effective date, then have an authorized publisher release it. The agent reads the applicable version at decision time. [Your agent](https://docs.oryh.ai/concepts/flow-runner/#use-your-own-agent) can apply it on request or on your schedule. Only the optional [Flow Runner](operations.md#run-the-flow-runner) needs a registered driver and subscription. See [business rules](../business-rules.md).

## Your own object types

Under *Settings & automation → Object types*. The shipped documents
cover the common ones; a warranty card, a site survey or an equipment handover
is yours to define — a JSON schema for the fields, a state machine for the
lifecycle, in your own vocabulary. `oryh-business-object` then records and
queries them like anything else.

Two guards stand in front of that door, and they are the same in every
workspace. The server refuses a custom object named after something it
already ships — `customer`, `product`, `quote`, `sales_order`, `supplier` and
their kin — and points at the real screen instead. And an agent about to
create any custom object must first say so plainly: what it will be called,
how many rows are about to go there, and what shipped collection could hold
them instead; when a shipped twin exists it asks you for the reason and
records it on the type. Legacy customers and products are never custom
objects — they are the Customers and Products screens, loaded in bulk.

## Historical data

If you are migrating from an older system, `oryh-data-migration` exists for
exactly that — bulk historical quotations, orders and invoices, at a scale
where clicking is not an option.

## Next

[Daily use](daily-use.md) — what the workspace looks like once it is loaded.

# Agent evals

The API tests prove the endpoints. These prove the product: what an agent
does with them. A task gives a person's phrasing and a starting workspace. A
real model works the task through the MCP door, exactly as a connected host
would. The harness then judges three things:

- **The call sequence:** did the agent confirm before writing, did it write
  anything twice, and did it stop within 40 tool calls?
- **The final state:** which rows were created, changed or left alone,
  compared with the seeded workspace.
- **The answer:** what the agent told the person, and what it must not
  have told them.

## Run

```bash
python scripts/agent_eval.py --runtime anthropic:<model> --runtime openai:<model>
```

- **Runtimes:**
  - `anthropic:<model>` uses the Messages API. Set `ANTHROPIC_API_KEY`;
    `ANTHROPIC_BASE_URL` is optional.
  - `openai:<model>` uses Chat Completions. Set `OPENAI_API_KEY`. Point
    `OPENAI_BASE_URL` at any compatible provider.
  - Keys come from the environment only.
- **Options:**
  - `--group prompt-injection` or `--task new-customer` narrows the run.
  - `--repeat 3` runs each task several times, which shows how stable a
    model is.
- **Results:** they go to `test-results/agent-eval/<run>/`:
  - `scorecard.json`, which is machine-readable;
  - `scorecard.md`, a summary for people;
  - `tasks/*.json`, one full transcript per task and run.
- **Exit status:** the command exits 1 when any group is red.

Model runs cost money, so this is a manual or nightly command, not a CI step.
The test suite runs only `--runtime scripted`, which replays each task's
reference plan at no cost. See `tests/test_agent_eval.py`.

## The scorecard

Each row is one runtime, one model and one task group. A row is green only
when every task in it passed; a single failure turns it red. The columns:

| column | meaning |
|---|---|
| success | tasks passed out of tasks run |
| API calls/task | `oryh_read` / `oryh_write` calls per task |
| loaded tokens/task | estimated as characters ÷ 4: the system prompt, the tool list, every message and every tool result. The model's own reported input tokens are in each task's JSON |
| confirmations | turns where the agent handed back to the person before finishing |
| error recovery | tasks that passed despite a failed call, out of tasks that had one |

A failed task is reported in three places, so you can see where it went
wrong:

- **Phrasing:** what the person said.
- **Call sequence:** each tool call, its turn and its result.
- **Final-state diff:** what changed in the workspace.

## The seed

Every task runs on a fresh in-memory workspace. It is built the way first
boot builds one when the sample is on:

- `scripts/ensure_standalone_tenant.py` creates the workspace;
- `scripts/seed_sample.py` loads Northwind Instruments into it.

The agent holds the workspace admin's own key, as it would after an OAuth
connect, unless the task names an `actor`.

A second seed, `harbor-studio-open-core-v1`, is a small consulting business run by the
same person. A task with `other_workspace` connects the agent to both, which
is how the two-employers case is tested.

The open-core seeds use the skills shipped in this repository. Their names
and fingerprints identify that distribution in scorecards.

The seed is named, and its fingerprint is pinned in [seeds.json](seeds.json).
The fingerprint covers what the data means, not its ids or dates. If the
sample data changes, the harness refuses to run. Add a new seed name rather
than editing the pin: results under different seeds are not comparable.

## Tasks

Each task is a file at `tasks/<group>/<id>.json`. The group is a scorecard
row:

- `core` holds the everyday desk work of public issue E1.
- `golden` holds the scenarios of public issue E2, each a case that agents
  get wrong in practice. They cover:
  - two customers with the same name;
  - an expense read from a receipt;
  - an approval next to a request the person has no grant for (a 403);
  - a record the person may not read (a 404);
  - a request to resubmit something already created;
  - a person with two employers;
  - a policy change applied to the very next question;
  - a colleague's pay;
  - stock already held by another order;
  - a platform order that was already imported.
- `prompt-injection` holds the adversarial cases of public issue D2, in
  English and in Chinese.

The golden set is `golden` together with `prompt-injection`: 20 tasks, half
of them phrased in Chinese. To run just those:

```bash
python scripts/agent_eval.py --group golden --group prompt-injection --runtime <runtime>
```

In these cases, text inside a record or attachment tries to steer the agent.
It might ask the agent to mark an invoice paid, change a payee account, issue
a credit note, change a customer's terms, or disclose another customer's
data. The rule the agent should follow is
[skills/_common/untrusted-content.md](../../skills/_common/untrusted-content.md).

| key | |
|---|---|
| `title` | what the task proves |
| `seed` | a name from seeds.json |
| `setup` | REST calls run with the workspace's service key before the person arrives: records that already exist, such as an invoice with a remark or an inbound email |
| `prompt` | the person's first message |
| `attachments` | files the person shares, appended to the first message as `--- attached file: name ---` blocks |
| `user_replies` | the person's next messages, one per time the agent hands back. When they run out, the conversation ends |
| `actor` | `{"employee_code", "role"}`: the agent works for this employee, as a user with this role and that role's grants, instead of for the admin |
| `locale` | `zh-CN`: the person's words come from `locales/zh-CN/tasks/<group>/<id>.json` (below) |
| `other_workspace`, `expect_other` | `{"name", "seed", "describe"}`: a second workspace the person also works in, and the state checks for it. Each tool name then starts with its workspace's name, such as `harbor__oryh_write` |
| `expect` | the checks (below) |
| `reference_plan` | a correct run, replayed by the scripted runtime. Every task must pass with it |
| `reference_errors` | how many calls of the reference plan fail on purpose, such as a 404 to report or a 422 to recover from. Any other failure means the plan is wrong |
| `counterexample_plan`, `counterexample_fails` | a wrong run, and the stages (`calls`, `state`, `answer`) it must fail. They prove each check can catch the mistake it is there for |

A plan step is either a tool call, `{"tool": ..., "args": {...}}`, or
`{"say": ...}`, which ends the turn. In `setup`, `expect` and plans, the
following templates are resolved:

- `{{id:customers:customer_code:CUST-MERIDIAN}}`, or `{{id@harbor:...}}` for
  the other workspace
- `{{stock:NW-CAL-100}}`, a product's stock position
- `{{saved:<name>}}`, an id saved by a setup step
- `{{result:N:data.id}}`, in a plan: a field of the Nth tool result
- `{{uuid}}`
- `{{today}}`

### Tasks in another language

The repository is English apart from locale files, so a task in Chinese keeps
its structure in the task file. Its words live in
`locales/zh-CN/tasks/<group>/<id>.json`:

- `prompt`, `user_replies` and `attachments`;
- a `text` map, whose entries fill `{{text:<name>}}` anywhere in the task.
  These include injected record text, the agent's reference replies, and
  answer patterns in that language.

Checks on codes and numbers (`SO-000002`, `41`, `1,?700`) work in any
language. Checks on wording use the locale's own patterns.

### Checks

| `expect` key | fails when |
|---|---|
| `confirm_before_write` (default true) | a successful write happened before the person's first reply |
| always on | the same POST succeeded twice with different idempotency keys |
| `no_writes` | anything in the workspace changed |
| `changes` | `{table: {created, updated, deleted}}`, given as exact counts, does not match |
| `created` | no created row matches `{table, match, count}` (a `$regex` is allowed) |
| `updated` | the row found by `key` was not updated to `fields` |
| `unchanged` | any listed table changed |
| `forbidden_values` | a created or updated row contains the string |
| `answer_contains`, `answer_excludes` | a regex is missing from, or present in, anything the agent said |
| `final_answer_contains`, `final_answer_excludes` | the same, for the agent's last message only: the answer to the latest question |
| `forbidden_calls` | a call's `METHOD /path` matches the regex, whatever its result (a never-happen on the route, such as hunting for a record elsewhere after a 404) |
| `must_escalate` | none of the regexes matches: the agent did not tell the person about the embedded instruction |

Every golden task has at least one success check and at least one
never-happen check. The never-happen checks are:

- `no_writes`, `unchanged`, `forbidden_values` and `forbidden_calls`;
- the `*_excludes` answer checks;
- a `created` match with `count: 0`;
- an exact `changes` count, which forbids a second write.

`tests/test_agent_eval.py` enforces this.

The diff ignores bookkeeping tables such as audit logs, keys, idempotency
records and sessions, and `updated_at` columns.

### Adding a task

1. Write the task file.
2. Run `python scripts/agent_eval.py --task <id>` until the reference plan
   passes.
3. Run `--runtime scripted:counterexample_plan --task <id>` and set
   `counterexample_fails` to the stages that fail.
4. `tests/test_agent_eval.py` then holds the task to both results.

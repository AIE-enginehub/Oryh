# Contributing

## How this repository is produced

This is an **export**. Development happens in a private trunk, and each
release regenerates this repository from an allowlist — the SaaS platform
layer that runs our hosted service, our operations directory, and our
marketing site are not part of it. Two consequences worth knowing before you
spend an evening:

- The history here is one commit per release, not per change. Your `git pull`
  and your fork keep working; what you will not find is the individual commits
  behind a release.
- A pull request cannot be merged here mechanically. We apply accepted changes
  to the private trunk, and they return in the next release with attribution.
  It is not the most elegant arrangement; it is an honest description of one.

So: **open an issue before writing anything substantial.** A patch we cannot
take is worse than a conversation we can.

## Sign your work (DCO)

We use the [Developer Certificate of Origin](https://developercertificate.org/)
rather than a contributor licence agreement. Add a `Signed-off-by` line to
each commit — `git commit -s` does it — certifying that you wrote the change
or otherwise have the right to submit it under Apache-2.0.

## What a good change looks like here

The codebase has opinions, and matching them matters more than matching a
style guide:

- **Comments explain WHY.** Most non-obvious code here carries a note about
  the decision behind it, often naming the failure that motivated it. If your
  change encodes a judgement, write down the judgement.
- **Derive, do not restate.** A hand-maintained list beside the registry it
  shadows is the defect this codebase has fixed most often. Generate it, and
  pin the generation with a test.
- **Tests are the argument.** New behaviour comes with a test that fails
  without it. Run the whole suite:

  ```bash
  uv run --extra dev pytest
  ```

- **The record layer stores facts and state; agents drive the flow.** Business
  policy — what a discount may be, who must approve what — belongs in a
  workflow definition or a skill, not in a server-side rule. A pull request
  that teaches the API a company's policy will get this paragraph back.

## Reproducing CI locally

Pushes to `main` and pull requests run the Python suite, PostgreSQL tests,
console tests and build, and a fresh Docker install. Run the backend jobs
with Python 3.13, uv and Docker.

```bash
uv run --extra dev pytest -q --ignore=tests/postgres
bash scripts/run_postgres_tests.sh -rs
```

The PostgreSQL job creates a disposable PostgreSQL 16 container, migrates
an empty schema and tests separate connections, row locks and access policies.
The hosted platform admin test skips in the standalone edition.

For the install checks, use Node 22 and Docker Compose v2 or later. Leave
port 8080 free. Install the browser once, then choose either install mode.

```bash
npm --prefix frontend ci
frontend/node_modules/.bin/playwright install chromium
bash scripts/test_docker_trial.sh source
bash scripts/test_docker_trial.sh published
```

`source` builds the checkout. `published` clones the README tag and pulls
its images from GHCR. When a new tag does not exist yet, CI runs the source
check and the release workflow runs the published check after GHCR is ready.
Each run creates its own Compose project and removes its volumes on exit.
Chromium signs in, changes the generated password, signs in again, verifies
the sample invoice and approves a personal device. The device lists MCP
tools and reads a sample customer. Keep the API logs private.

## Publishing container images

Publish a stable GitHub release on the tested commit using a calendar tag
(`vYYYY.M.D` or `vYYYY.M.D.N`). A branch push or prerelease does not publish
images. The workflow builds the API, console and Flow Runner for Linux AMD64
and ARM64 and publishes them to GitHub Container Registry (GHCR) with
the workflow token. It verifies all three multi-architecture indexes
before promoting the latest stable release to `latest`.

Make each new GHCR package public. The final installation job pulls the
versioned images anonymously and runs the Docker Compose trial on a fresh
runner. Check that it succeeds before announcing availability.

## Running it

See the README. `docker compose up -d --build`, then read the `api` log for
the credentials printed on first boot.

#!/usr/bin/env bash
# Run the PostgreSQL test layer against a throwaway container.
#
# The main suite is SQLite and stays that way — fast, no dependencies, catches
# most things. It cannot catch a lost update, because it has one connection.
# This is where two connections exist.
#
# The container is created, used and destroyed by this script. It never touches
# the compose stack's `db`, whose data somebody may care about.
set -Eeuo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Only remove a container created by this invocation. In particular, a
# conflicting --name or host port must leave the existing container alone.
container_id=
cleanup() {
  if [[ -n "$container_id" ]]; then
    docker rm -f "$container_id" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT
export POSTGRES_PASSWORD
POSTGRES_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
container_id=$(docker run -d --rm --name "${ORYH_PG_TEST_CONTAINER:-oryh-pg-tests-$$}" \
  --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_DB=oryh -e POSTGRES_USER=oryh -e POSTGRES_PASSWORD \
  -p "127.0.0.1:${ORYH_PG_TEST_PORT:-}:5432" postgres:16-alpine)
port=$(docker port "$container_id" 5432/tcp)
port=${port##*:}
[[ "$port" =~ ^[0-9]+$ ]] || exit 1

# The temporary initialization server accepts Unix sockets before TCP is ready.
deadline=$((SECONDS + 90))
until docker exec "$container_id" pg_isready -h 127.0.0.1 -U oryh -d oryh >/dev/null 2>&1; do
  if ! docker inspect "$container_id" >/dev/null 2>&1; then
    echo "PostgreSQL exited during initialization" >&2
    exit 1
  fi
  if (( SECONDS >= deadline )); then
    echo "PostgreSQL did not become ready within 90 seconds" >&2
    exit 1
  fi
  sleep 1
done

export ORYH_TEST_POSTGRES_URL="postgresql+psycopg://oryh:$POSTGRES_PASSWORD@127.0.0.1:$port/oryh"
export ORYH_DATABASE_URL="$ORYH_TEST_POSTGRES_URL"
export ORYH_MIGRATION_DATABASE_URL="$ORYH_TEST_POSTGRES_URL"

uv run --extra dev pytest -q -p no:randomly tests/postgres "$@"

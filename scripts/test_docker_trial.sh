#!/usr/bin/env bash
# Exercise a fresh standalone install in the public checkout. Never consume
# the developer's .env, reuse a workspace, or print the first-boot credentials.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[[ -f trial.env && -f docker-compose.yml ]] || {
  echo "Run this in an exported open-core checkout" >&2
  exit 1
}
for name in "${!ORYH_@}" "${!COMPOSE_@}"; do unset "$name"; done
tag=$(sed -n 's/^ORYH_API_TAG=//p' trial.env)
[[ "$tag" =~ ^v[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,2}(\.[0-9]+)?$ ]]
grep -Fxq "ORYH_CONSOLE_TAG=$tag" trial.env
grep -Fxq 'ORYH_CONSOLE_PORT=127.0.0.1:8080' trial.env
grep -Fq -- "--branch $tag " README.md
# Read the documented snippet as data. Never execute commands from Markdown.
sed -n "/^cat > \\.env <<'EOF'$/,/^EOF$/p" README.md | sed '1d;$d' | diff -q trial.env -
grep -Fxq 'docker compose up -d --pull always --no-build --wait' README.md

project="oryh-trial-$(node -p 'crypto.randomUUID()')"
compose=(docker compose --project-name "$project")
clone=
started=
cleanup() {
  if [[ -n "$started" ]]; then
    "${compose[@]}" down --volumes --remove-orphans --timeout 10
  fi
  if [[ -n "$clone" ]]; then
    rm -rf -- "$clone"
  elif [[ "${1:-}" == source ]]; then
    docker image rm "$project-api:$tag" "$project-console:$tag" >/dev/null 2>&1 || true
  fi
}
trap 'cleanup "${1:-}"' EXIT
case "${1:-}" in
  source)
    # Never tag a local build as a published GHCR image.
    export ORYH_API_IMAGE="$project-api" ORYH_CONSOLE_IMAGE="$project-console" ORYH_APP_VERSION="$tag"
    compose+=(--env-file trial.env -f docker-compose.yml)
    options=(--build)
    ;;
  published)
    # The released tag supplies Compose and nginx, even when main has moved on.
    clone=$(mktemp -d "$PWD/.oryh-trial.XXXXXXXX")
    git clone --quiet --depth 1 --branch "$tag" https://github.com/AIE-enginehub/Oryh.git "$clone"
    cp trial.env "$clone/.env"
    compose+=(--env-file "$clone/.env" -f "$clone/docker-compose.yml")
    options=(--pull always --no-build)
    ;;
  *) echo "Usage: $0 source|published" >&2; exit 2 ;;
esac

started=1
"${compose[@]}" up -d "${options[@]}" --wait --wait-timeout 240
"${compose[@]}" ps --format '{{.Service}} {{.Health}}' | sort | diff -u <(
  printf '%s healthy\n' api console db gateway
) -
# Only the browser test consumes the private log. Never attach logs or traces.
"${compose[@]}" logs --no-color --no-log-prefix api | node frontend/scripts/docker-trial.mjs "${tag#v}"

#!/usr/bin/env bash
# Install the three Imported Records modules into a new database, in the image just built, against a throwaway
# PostgreSQL: the Jenkinsfile's Test stage. Usage: ci/install_check.sh <image>
#
# The image's config/odoo.conf points at host "db" with user and password "odoo", so PostgreSQL runs on a private
# Docker network under that name. Odoo exits non-zero when a module fails to load; the check then also reads the
# modules' state from the database. Everything it starts is removed on exit.
set -euo pipefail
image=${1:?usage: ci/install_check.sh <image>}
name="oan-ci-ier-$(od -An -N6 -tx1 /dev/urandom | tr -d '[:space:]')"
modules="g2p_draft_publish g2p_ati_integrations g2p_ati_gen2_publish"

cleanup() {
  docker rm -f "$name-db" >/dev/null 2>&1 || true
  docker network rm "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker network create "$name" >/dev/null
docker run -d --name "$name-db" --network "$name" --network-alias db \
  -e POSTGRES_DB=postgres -e POSTGRES_USER=odoo -e POSTGRES_PASSWORD=odoo postgres:16 >/dev/null
for _ in $(seq 1 60); do
  if docker exec "$name-db" pg_isready -U odoo -d postgres >/dev/null 2>&1; then break; fi
  sleep 2
done
docker exec "$name-db" pg_isready -U odoo -d postgres

# Installing g2p_ati_gen2_publish installs the other two.
docker run --rm --network "$name" "$image" \
  odoo -d ci -i g2p_ati_gen2_publish --stop-after-init --log-level=warn

states=$(docker exec "$name-db" psql -U odoo -d ci -tA -c \
  "SELECT name || '=' || state FROM ir_module_module WHERE name LIKE 'g2p\_%' ORDER BY name")
echo "$states"
for module in $modules; do
  if ! grep -qx "$module=installed" <<<"$states"; then
    echo "$module is not installed" >&2
    exit 1
  fi
done
echo "all modules installed"

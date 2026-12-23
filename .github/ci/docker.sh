#!/usr/bin/env bash
set -euo pipefail

# This script owns only a fresh hosted runner's disposable Compose project.
[[ "${GITHUB_ACTIONS:-}" == true && ! -e backend/.env ]] || exit 1
export CI_DB_PASSWORD="$(openssl rand -hex 20)"
export GRAFANA_ADMIN_PASSWORD="$(openssl rand -hex 20)"
key=$(openssl rand -hex 24)
export INTERNAL_API_KEY="$key"
for value in "$key" "$CI_DB_PASSWORD" "$GRAFANA_ADMIN_PASSWORD"; do echo "::add-mask::$value"; done
compose() {
  docker compose --env-file backend/.env -p eve-ci -f docker-compose.yml -f .github/ci/compose.yml "$@"
}
cleanup() {
  if [[ $? != 0 ]]; then compose logs --tail=80 || true; fi
  compose down --volumes --remove-orphans
}
trap cleanup EXIT

cat > backend/.env <<EOF
ENV=development
DEV_DB_HOST=ci-db
DEV_DB_PORT=5432
DEV_DB_USER=postgres
DEV_DB_NAME=eve_ci
DEV_DB_PASSWORD=$CI_DB_PASSWORD
SECRET_KEY=$(openssl rand -hex 32)
INTERNAL_API_KEY=$key
GROQ_API_KEY=unused-ci-placeholder
EVE_ROLE=master
MASTER_ADVERTISE_HOST=eve-master
MASTER_HOST=eve-master
EVE_MASTER_URL=http://eve-master:8001
WORKER_HOST=eve-worker
EOF
compose config --quiet
compose build eve-master eve-worker
wait_http() {
  curl -fsS --max-time 5 --retry 40 --retry-delay 2 --retry-all-errors "$@"
}
# Start with all three workers inside the master container, like a single PC.
EVE_ROLE=all compose up -d ci-db eve-master
wait_http http://127.0.0.1:8001/health
for port in 5001 5002 5003; do
  compose exec -T eve-master curl -fsS --max-time 5 --retry 35 --retry-delay 2 --retry-all-errors \
    "http://127.0.0.1:$port/health" | jq -e '.status == "healthy" and .agent_id != null'
done

# Replace the single-PC container with a master and three separate worker containers.
compose up -d --force-recreate --no-deps eve-master
compose up -d eve-nginx prometheus grafana
wait_http http://127.0.0.1/health | jq -e '.status == "healthy"'
wait_http http://127.0.0.1:8001/health
wait_http -H "X-Internal-Key: $key" http://127.0.0.1:8001/metrics | grep '^eve_jobs_queued '
compose up -d --wait --wait-timeout 120 --pull never eve-worker coding documentation
for port in 5001 5002 5003; do
  wait_http "http://127.0.0.1:$port/health" | jq -e '.status == "healthy" and .agent_id != null'
done
wait_http http://127.0.0.1:3001/api/health | jq -e '.database == "ok"'
wait_http http://127.0.0.1:9090/-/ready
for attempt in {1..20}; do
  if curl -fsSG --data-urlencode 'query=eve_jobs_queued{job="eve-master"}' http://127.0.0.1:9090/api/v1/query |
      jq -e '.data.result | length > 0'; then
    exit 0
  fi
  sleep 3
done
echo "Prometheus did not collect EVE queue metrics" >&2
exit 1

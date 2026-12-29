#!/usr/bin/env bash
set -euo pipefail

# End-to-end smoke test for the 001-skeleton Docker Compose stack (T012).
# Prerequisites: `.env` exists (e.g. `cp .env.example .env`) and stack is running via
# `docker compose up --build -d`.

BACKEND_URL="${BACKEND_URL:-http://127.0.0.1:8000}"
FRONTEND_URL="${FRONTEND_URL:-http://127.0.0.1:5173}"
WAIT_SECONDS="${WAIT_SECONDS:-60}"

if [[ ! -f .env ]]; then
  echo "ERROR: .env not found. Run: cp .env.example .env" >&2
  exit 1
fi

TMP_BODY="$(mktemp)"
TMP_HEADERS="$(mktemp)"
cleanup() {
  rm -f "$TMP_BODY" "$TMP_HEADERS"
}
trap cleanup EXIT

wait_for_status() {
  local url="$1"
  local expected="$2"
  local label="$3"
  local elapsed=0
  local code="000"

  while (( elapsed < WAIT_SECONDS )); do
    code="$(curl -sS -D "$TMP_HEADERS" -o "$TMP_BODY" -w '%{http_code}' "$url" || true)"
    if [[ "$code" == "$expected" ]]; then
      echo "PASS: ${label} (HTTP ${code})"
      return 0
    fi
    sleep 2
    elapsed=$((elapsed + 2))
  done

  echo "FAIL: ${label} — expected HTTP ${expected}, last got HTTP ${code}" >&2
  cat "$TMP_BODY" >&2 || true
  return 1
}

echo "1) Checking backend /health returns 200 ok + X-Request-ID..."
wait_for_status "${BACKEND_URL}/health" "200" "backend /health up"
grep -q '"status":"ok"' "$TMP_BODY"
grep -q '"database":"ok"' "$TMP_BODY"
grep -iq '^x-request-id:' "$TMP_HEADERS"

echo "2) Checking frontend serves HTTP 200..."
wait_for_status "${FRONTEND_URL}/" "200" "frontend HTTP 200"
grep -q 'VoiceOfCustomer' "$TMP_BODY"

echo "3) Stopping postgres to verify /health reports 503 degraded..."
docker compose stop postgres >/dev/null
wait_for_status "${BACKEND_URL}/health" "503" "backend /health degraded during DB outage"
grep -q '"status":"degraded"' "$TMP_BODY"
grep -q '"database":"unavailable"' "$TMP_BODY"

echo "4) Starting postgres to verify /health recovers to 200..."
docker compose start postgres >/dev/null
wait_for_status "${BACKEND_URL}/health" "200" "backend /health recovered"

echo "5) Verifying pgvector extension and pgdata persistence across compose restart..."
# shellcheck disable=SC2016
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c "
  SELECT extname FROM pg_extension WHERE extname = '\''vector'\'';
  DROP TABLE IF EXISTS _smoke_marker;
  CREATE TABLE _smoke_marker (id integer PRIMARY KEY, label text NOT NULL);
  INSERT INTO _smoke_marker (id, label) VALUES (1, '\''persisted'\'');
"' | grep -q 'vector'

docker compose down >/dev/null
docker compose up -d >/dev/null
wait_for_status "${BACKEND_URL}/health" "200" "backend /health after restart"

# shellcheck disable=SC2016
PERSISTED="$(docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT label FROM _smoke_marker WHERE id = 1;"' | tr -d '[:space:]')"
if [[ "$PERSISTED" != "persisted" ]]; then
  echo "FAIL: pgdata persistence check expected 'persisted', got '${PERSISTED}'" >&2
  exit 1
fi
# shellcheck disable=SC2016
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c "DROP TABLE IF EXISTS _smoke_marker;"' >/dev/null
echo "PASS: pgvector enabled and pgdata preserved across restart"

echo "ALL SMOKE CHECKS PASSED."

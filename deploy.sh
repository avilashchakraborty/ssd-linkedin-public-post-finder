#!/usr/bin/env bash
# Installs or updates the lead finder. Safe to run again. Touches only its own folder and containers.
set -euo pipefail
main() {
REPO=${REPO:-https://github.com/avilashchakraborty/ssd-linkedin-public-post-finder.git}
BRANCH=${BRANCH:-claude/dreamy-johnson-do8938}
DIR=${DIR:-/opt/ssd-public-post-finder}
KEY=credentials/google-service-account.json
step() { printf '\n=== %s\n' "$*"; }
put() { # put NAME VALUE: set a line in .env
  if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else printf '%s=%s\n' "$1" "$2" >> .env; fi
}
put_if_empty() { grep -q "^$1=." .env || put "$1" "$2"; }

step "A. Server"
. /etc/os-release; echo "$PRETTY_NAME, $(nproc) CPU"; free -h | sed -n 1,2p; df -h / | tail -1

step "B. Docker"
if ! docker compose version >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com -o /tmp/get-docker.sh && sh /tmp/get-docker.sh
fi
docker --version; docker compose version

step "C. Code"
if [ -d "$DIR/.git" ]; then
  git -C "$DIR" fetch -q origin "$BRANCH" && git -C "$DIR" merge -q --ff-only FETCH_HEAD
else git clone -q -b "$BRANCH" "$REPO" "$DIR"; fi
cd "$DIR"; git log -1 --format='%h %s'

step "D. Settings"
mkdir -p credentials; chmod 700 credentials
if [ -f .env ]; then cp -p .env ".env.backup-$(date +%Y%m%d-%H%M%S)"
else
  P=$(openssl rand -hex 32)
  sed -e "s/REPLACE_WITH_LONG_RANDOM/$P/g" -e "s/REPLACE_WITH_DIFFERENT_LONG_RANDOM/$(openssl rand -hex 32)/" \
      -e "s/REPLACE_WITH_ANOTHER_LONG_RANDOM/$(openssl rand -hex 32)/" -e 's/^WEB_PORT=.*/WEB_PORT=8090/' .env.example > .env
fi
chmod 600 .env
put POLL_SECONDS 60; put MAX_POST_AGE_SECONDS 300; put ENABLE_SEARXNG true
put_if_empty ENABLE_HACKERNEWS true
put_if_empty GREENHOUSE_BOARDS "$(sed -n 's/^GREENHOUSE_BOARDS=//p' .env.example)"
put_if_empty ASHBY_BOARDS "$(sed -n 's/^ASHBY_BOARDS=//p' .env.example)"
[ -z "${SHEET_ID:-}" ] || put GOOGLE_SHEET_ID "$SHEET_ID"  # otherwise keep the saved one
put GOOGLE_WORKSHEET "Auto LinkedIn Leads"
if [ -s "$KEY" ]; then chmod 600 "$KEY"; put SYNC_TO_GOOGLE_SHEETS true; else put SYNC_TO_GOOGLE_SHEETS false; fi

step "D. Build and start database"
docker compose build -q app worker
docker compose up -d --wait db

step "F-H. Tests (separate throwaway database, no live data)"
docker compose run --rm --no-deps -T worker python -m pytest -q tests </dev/null

step "I. Start public search and run real discovery"
docker compose --profile searxng up -d --wait searxng
docker compose --profile searxng up -d app worker
for _ in $(seq 60); do docker compose logs --since 3m worker </dev/null 2>/dev/null | grep -q CYCLE && break; sleep 2; done
docker compose ps
docker compose logs --tail 15 worker </dev/null

step "J. Google Sheet"
if [ -s "$KEY" ]; then
  if docker compose exec -T worker python -m app.sheets </dev/null; then echo "SHEET OK"
  else echo "SHEET NOT WORKING, see the error above. If it says PermissionError, share the spreadsheet as Editor with:"; sed -n 's/.*"client_email": *"\([^"]*\)".*/\1/p' "$KEY"; fi
else echo "NOT CONNECTED: $DIR/$KEY is missing. Leads are saved in the database until it is added."; fi
step "DONE"
}
main "$@"

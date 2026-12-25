#!/usr/bin/env bash
# Installs a Chromium desktop with the Save Lead extension. Needs SAVE_KEY. Safe to run again; keeps the profile.
set -euo pipefail
main() {
DIR=${DIR:-/opt/ssd-public-post-finder}
[[ "${SAVE_KEY:-}" =~ ^[0-9a-f]{32}$ ]] || { echo "SAVE_KEY missing or wrong"; exit 1; }
if [ -z "${SKIP_UPDATE:-}" ]; then
  git -C "$DIR" fetch -q origin claude/dreamy-johnson-do8938 && git -C "$DIR" merge -q --ff-only FETCH_HEAD
fi
cd "$DIR/browser"
mkdir -p data/ssd-save-lead
cp ../extension/save-lead/* data/ssd-save-lead/
echo "const KEY = '$SAVE_KEY';" > data/ssd-save-lead/key.js
chown -R 1000:1000 data; chmod 700 data
docker compose pull -q
docker compose up -d
for _ in $(seq 60); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:3010/ || true)
  [ "$code" = 200 ] && docker compose exec -T chromium pgrep -f load-extension >/dev/null </dev/null && break; sleep 2
done
docker compose ps; docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' $(docker compose ps -q)
[ "$code" = 200 ] && echo "CHROME OK" || { docker compose logs --tail 20; echo "CHROME NOT WORKING"; exit 1; }
}
main "$@"

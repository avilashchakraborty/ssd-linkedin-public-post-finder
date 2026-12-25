#!/usr/bin/env bash
# Installs or updates a Chromium desktop whose Save Lead extension writes to the Google Sheet through a local service.
# Needs SAVE_KEY and SHEET_ID, and the service account key at browser/key.json. Keeps the browser profile.
set -euo pipefail
main() {
local code=000 url=${SRC_URL:-https://codeload.github.com/avilashchakraborty/ssd-linkedin-public-post-finder/tar.gz/refs/heads/claude/dreamy-johnson-do8938}
DIR=${DIR:-/opt/ssd-public-post-finder}
[[ "${SAVE_KEY:-}" =~ ^[0-9a-f]{32}$ ]] || { echo "SAVE_KEY missing or wrong"; exit 1; }
[[ "${SHEET_ID:-}" =~ ^[A-Za-z0-9_-]{30,}$ ]] || { echo "SHEET_ID missing or wrong"; exit 1; }
mkdir -p "$DIR/browser/data/ssd-save-lead"
curl -fsSL "$url" | tar xz --strip-components=1 -C "$DIR" --wildcards '*/browser/*' '*/extension/save-lead/*'
cd "$DIR/browser"
[ -s key.json ] || cp ../credentials/google-service-account.json key.json 2>/dev/null || { echo "GOOGLE KEY MISSING: $DIR/browser/key.json"; exit 1; }
chown 1000:1000 key.json; chmod 400 key.json
(umask 077; printf 'SAVE_KEY=%s\nSHEET_ID=%s\n' "$SAVE_KEY" "$SHEET_ID" > .env)
cp ../extension/save-lead/* data/ssd-save-lead/
printf "const KEY = '%s';\nconst SERVER_URL = 'http://saver:8080/';\n" "$SAVE_KEY" > data/ssd-save-lead/key.js
chown -R 1000:1000 data; chmod 700 data
docker compose pull -q chromium
[ -n "${SKIP_BUILD:-}" ] || docker compose build -q saver
docker compose up -d
docker compose restart
for _ in $(seq 40); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:3010/ || true)
  [ "$code" = 200 ] && docker compose exec -T chromium pgrep -x chromium >/dev/null </dev/null && break; sleep 2
done
docker compose ps
[ "$code" = 200 ] && echo "CHROME OK" || { docker compose logs --tail 20; echo "CHROME NOT WORKING"; exit 1; }
# From the browser container, so this is the path the extension uses.
post() { docker compose exec -T chromium curl -s -m 60 --retry 5 --retry-connrefused -d "$1" http://saver:8080/ </dev/null; }
reply=$(post "{\"key\":\"$SAVE_KEY\",\"test\":true}"); [ "$reply" = '{"ok": true}' ] || { echo "SHEET NOT WORKING: $reply"; exit 1; }
if [ -n "${TEST_LEAD:-}" ]; then
  id=$(( ($(date +%s%3N) - 540000) << 22 ))
  reply=$(post "{\"key\":\"$SAVE_KEY\",\"name\":\"TEST - delete this row\",\"text\":\"TEST LEAD: looking for a digital marketing agency. Mail test@example.com\",\"url\":\"https://www.linkedin.com/posts/test-lead_x-activity-$id-test?utm_source=share\"}")
  echo "Test lead: $reply"
fi
echo "SHEET OK"
}
main "$@"

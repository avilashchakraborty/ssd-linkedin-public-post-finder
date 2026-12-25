#!/usr/bin/env bash
# Installs or updates a Chromium desktop with the Save Lead extension. Needs SAVE_KEY. Keeps the browser profile.
set -euo pipefail
main() {
local code=000 url=${SRC_URL:-https://codeload.github.com/avilashchakraborty/ssd-linkedin-public-post-finder/tar.gz/refs/heads/claude/dreamy-johnson-do8938}
DIR=${DIR:-/opt/ssd-public-post-finder}
[[ "${SAVE_KEY:-}" =~ ^[0-9a-f]{32}$ ]] || { echo "SAVE_KEY missing or wrong"; exit 1; }
mkdir -p "$DIR/browser/data/ssd-save-lead"
curl -fsSL "$url" | tar xz --strip-components=1 -C "$DIR" --wildcards '*/browser/docker-compose.yml' '*/extension/save-lead/*'
cd "$DIR/browser"
cp ../extension/save-lead/* data/ssd-save-lead/
echo "const KEY = '$SAVE_KEY';" > data/ssd-save-lead/key.js
chown -R 1000:1000 data; chmod 700 data
docker compose pull -q
docker compose up -d
docker compose restart
for _ in $(seq 40); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:3010/ || true)
  [ "$code" = 200 ] && docker compose exec -T chromium pgrep -x chromium >/dev/null </dev/null && break; sleep 2
done
docker compose ps
[ "$code" = 200 ] && echo "CHROME OK" || { docker compose logs --tail 20; echo "CHROME NOT WORKING"; exit 1; }
}
main "$@"

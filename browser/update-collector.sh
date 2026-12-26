#!/usr/bin/env bash
# Selectively update the existing collector; keep .env, key.js, key.json and browser profile.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
REF="${1:-FETCH_HEAD}"
git rev-parse --verify "$REF^{commit}" >/dev/null
files=(auto-collector.js background.js manifest.json popup.html popup.js)
installed="$ROOT/browser/data/ssd-save-lead"
[ -d "$installed" ] && [ -s "$ROOT/browser/.env" ] && [ -s "$ROOT/browser/key.json" ] && [ -s "$installed/key.js" ] || { echo "Existing browser installation or credentials missing; no changes made."; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
backup=$(mktemp -d /root/ssd-browser-backup.XXXXXX)
cp -a browser/saver.py "$backup/"
for f in "${files[@]}"; do
  if [ -f "$installed/$f" ]; then cp -a "$installed/$f" "$backup/$f"; fi
done
git archive "$REF" browser/saver.py extension/save-lead/{auto-collector.js,background.js,manifest.json,popup.html,popup.js} | tar -xf - -C "$tmp"
grep -q '"version": "1.5.1"' "$tmp/extension/save-lead/manifest.json"
grep -q AUTO_SCAN_STATUS "$tmp/browser/saver.py"
cp "$tmp/browser/saver.py" browser/saver.py
for f in "${files[@]}"; do
  install -o 1000 -g 1000 -m 644 "$tmp/extension/save-lead/$f" "$installed/$f"
done
cd "$ROOT/browser"
docker compose build saver
docker compose up -d saver chromium
docker compose restart chromium
docker compose ps
grep '"version"' "$installed/manifest.json"
docker compose exec -T saver python -c 'from pathlib import Path; assert "AUTO_SCAN_STATUS" in Path("/saver.py").read_text(); print("SAVER UPDATE OK")'
echo "Collector files updated; backup: $backup"
echo "Live scan still requires an eligible open page and enabled auto mode, with permitted access."
echo "Check: docker compose logs --tail=30 saver"

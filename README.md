# SSD LinkedIn Public Post Finder — Independent / No Apify

Self-hosted public-search monitor for Ubuntu 22.04/24.04 on Contabo. It does not log into LinkedIn, use LinkedIn cookies, scrape restricted pages, or automate LinkedIn accounts.

## What it does
- Runs a private SearXNG metasearch instance in Docker.
- Searches public web indexes for LinkedIn public post URLs using buying-intent and hiring keywords.
- Optionally monitors RSS feeds and public Greenhouse / Lever job boards.
- Classifies snippets into contract staffing, digital marketing, recruitment, website development and corporate wellness.
- Accepts a record only when the source returns a timezone-aware original publication timestamp no more than `MAX_POST_AGE_SECONDS` old (default 300).
- Deduplicates by URL; stores accepted records in PostgreSQL; optionally syncs to Google Sheets and exports XLSX.

## Critical limitations
- **This cannot guarantee minute-old LinkedIn posts.** SearXNG queries upstream search engines; it is not LinkedIn's internal index. Search engines may index posts late or not at all.
- Search results often omit original publication timestamps. This system intentionally rejects those records; zero accepted leads is possible.
- Polling every 60 seconds checks the configured search source every minute; it cannot force upstream indexes to refresh.
- 500 leads/day is a target, not a promise. Run a pilot and measure.
- Contact details and follower counts are not guessed.
- ₹0 means no additional paid software licence; your existing VPS/internet costs remain. Upstream search engines can rate-limit or change availability.
- LinkedIn says third-party crawlers, bots and scraping software accessing LinkedIn are prohibited. This project queries public search providers only and does not automate LinkedIn access. Policy: https://www.linkedin.com/help/linkedin/answer/a1341387/prohibited-software-and-extensions

## Architecture
SearXNG public search -> timestamp validation (0–300s) -> intent classifier -> PostgreSQL -> Google Sheets / XLSX.

## VPS requirements
Recommended pilot: Ubuntu 22.04/24.04, 4 vCPU, 8 GB RAM, 40 GB free disk, Docker Engine + Compose. Smaller VPS can run a light test.

## Deploy
1. SSH: `ssh root@YOUR_VPS_IP`
2. Install Docker using: https://docs.docker.com/engine/install/ubuntu/
3. Install unzip: `apt update && apt install -y unzip`
4. Upload ZIP, then:
   `mkdir -p /opt/ssd-public-post-finder && cd /opt/ssd-public-post-finder`
   `unzip ssd-linkedin-public-post-finder.zip`
5. Generate three different secrets: `openssl rand -hex 32`
6. Configure:
   `cp .env.example .env && nano .env`
   Put unique values into POSTGRES_PASSWORD, APP_API_KEY and SEARXNG_SECRET. DATABASE_URL must contain the same password as POSTGRES_PASSWORD. Replace the placeholder secret_key in searxng/settings.yml with the SEARXNG_SECRET value.
7. Start:
   `docker compose up -d --build`
8. Check:
   `docker compose ps`
   `docker compose logs -f worker`

## SearXNG API
This project enables JSON in `searxng/settings.yml`. SearXNG API endpoint is `/search?q=...&format=json`; documentation: https://docs.searxng.org/dev/search_api.html. Upstream engines vary in syntax, timestamp metadata, time-range support and rate limits.

## Google Sheets (optional)
- Enable Google Sheets API in Google Cloud Console.
- Create a service account JSON key.
- Put it at `credentials/google-service-account.json`.
- Share the target spreadsheet with the service account `client_email` as Editor.
- Set `SYNC_TO_GOOGLE_SHEETS=true`, `GOOGLE_SHEET_ID`, `GOOGLE_WORKSHEET=SSD Post Finder`. The tab is created if missing; the worker refuses to write to a tab that holds other data.
- Restart worker: `docker compose up -d --build worker`.

## Dashboard / API / Excel
App binds to 127.0.0.1:8080. SSH tunnel:
`ssh -L 8080:127.0.0.1:8080 root@YOUR_VPS_IP`
API and export require header `X-API-Key: YOUR_APP_API_KEY`:
`curl -H "X-API-Key: YOUR_APP_API_KEY" http://127.0.0.1:8080/api/leads`
`curl -H "X-API-Key: YOUR_APP_API_KEY" -o fresh.xlsx http://127.0.0.1:8080/export.xlsx`
Use HTTPS and authentication before remote access; do not expose plain HTTP.

## Add query keywords
Edit `QUERIES` in `app/adapters/searxng.py`, then rebuild worker:
`docker compose up -d --build worker`

## Google Alerts as a source
Create an alert at https://www.google.com/alerts with "Deliver to: RSS feed", then put the feed URLs (comma-separated) in `RSS_FEED_URLS`. Set `ENABLE_SEARXNG=false` if upstream search engines block the server. The alert's own time is never used as the post time.

## Timestamp policy
For LinkedIn URLs without a source timestamp, the creation time is read from the post ID in the URL. This is widely observed but not documented by LinkedIn. LinkedIn URLs without an ID are rejected.
Only explicit timezone-aware source publication timestamps are trusted. Never substitute search crawl time, first_discovered_at, or a human-readable relative age unless it is a documented original-publication field. Missing, ambiguous, stale and implausibly future timestamps are rejected.

## Maintenance
`docker compose logs -f worker`
`docker compose restart worker`
`docker compose down`
`docker compose exec -T db pg_dump -U ssd_leads ssd_leads > backup.sql`

# SSD Automatic Public Lead Finder

Self-hosted lead monitor for Ubuntu 22.04/24.04. Checks public sources every 60 seconds, keeps only posts with a trustworthy original publication time no more than 300 seconds old, and appends them to a Google Sheet. No paid API, no Apify, no LinkedIn login or scraping.

## Sources and the timestamp each one is trusted for
| Source | Setting | Publication time used |
|---|---|---|
| Hacker News (official search API) | `ENABLE_HACKERNEWS` | `created_at_i` |
| Greenhouse job boards | `GREENHOUSE_BOARDS` | `first_published` (never `updated_at`) |
| Ashby job boards | `ASHBY_BOARDS` | `publishedAt` |
| RSS feeds | `RSS_FEED_URLS` | `published`, only with a timezone |
| Google Alerts feeds | `RSS_FEED_URLS` | the time inside the LinkedIn post ID; the alert's own time is never used |
| SearXNG (off by default) | `ENABLE_SEARXNG` | the time inside the LinkedIn post ID |

The time inside a LinkedIn post ID is widely observed but not documented by LinkedIn. Records without a trusted time are rejected. `MAX_POST_AGE_SECONDS` cannot be raised above 300.

## Limits
- **Expect few or no LinkedIn leads.** Google usually indexes LinkedIn posts hours or days late, so nearly all fail the 300-second rule. Polling faster does not change that.
- Job boards give contract roles at the listed companies only. There is no free worldwide job-board firehose here.
- Author, company and country are filled only when the source states them.

## Install or update
Run on the server as root. It is safe to run again; it keeps the database and backs up `.env`.
```
bash deploy.sh
```

## Google Sheets
1. In Google Cloud, enable the Google Sheets API and create a service account with a JSON key.
2. Save the key as `credentials/google-service-account.json`.
3. Share the spreadsheet with the key's `client_email` as Editor.
4. Run `SHEET_ID=your_spreadsheet_id bash deploy.sh`. Later runs keep that ID. It creates the `Auto LinkedIn Leads` tab and checks that saved leads are in it.

The worker writes only to a tab with its own headers and refuses any other. Failed writes are retried every cycle without duplicates.

## Maintenance (in the install folder)
```
docker compose ps                                       # status
docker compose logs --tail 50 worker                    # recent cycles
docker compose exec worker python -m app.sheets         # check the sheet
docker compose run --rm --no-deps worker python -m pytest -q tests
docker compose restart worker
docker compose down                                     # stop, keeps data
docker compose exec -T db pg_dump -U ssd_leads ssd_leads > backup.sql
```
After editing `.env`: `docker compose up -d app worker`.

The API is at 127.0.0.1:`WEB_PORT` and needs an `X-API-Key` header (`/api/leads`, `/export.xlsx`).

## Save Lead Chrome extension
`extension/save-lead` saves text you select (right-click > Save Lead) to a `SSD Post Finder Leads` tab through the Apps Script web app in `extension/SaveLead.gs`. It opens searches only when clicked and never reads or refreshes pages. Put the same private random key in `key.js` and `SaveLead.gs`; do not commit it.

## Chromium on the server (optional)
`browser/install.sh` runs a Chromium desktop with the Save Lead extension loaded, limited to 2 GB RAM and 2 CPUs. It listens on 127.0.0.1 only. Open it with `ssh -N -L 3010:127.0.0.1:3010 root@YOUR_VPS_IP`, then http://localhost:3010. Stop it with `docker compose down` in `browser/`.

There the extension saves through a small local service (`browser/saver.py`) and a Google service account key at `browser/key.json`, so no Apps Script web app is needed. The spreadsheet must be shared with the key's `client_email` as Editor. The installer needs `SAVE_KEY` (32 hex characters) and `SHEET_ID`.


## Automatic LinkedIn feed collector (experimental)
The same Chromium profile can now load an automatic collector alongside the manual Save Lead feature.

- Open LinkedIn Feed or a LinkedIn content-search results tab in the Chromium desktop.
- Click the SSD extension and choose **Enable automatic scan**.
- It reads post cards already rendered in that page, sends visible post text/author/company/post URL to the local saver, then reloads that LinkedIn tab on a best-effort 60-second cycle.
- The saver accepts auto-collected records only when a LinkedIn post ID is present and its embedded creation-time estimate is no more than 300 seconds old. It rejects unknown or stale timestamps and duplicates.
- No CAPTCHA bypass, stealth, proxy rotation, private API calls, or cookie extraction is included.
- This is experimental: LinkedIn DOM changes can break selectors, browser challenges can stop it, and automated collection/refresh may violate LinkedIn terms or trigger account restrictions. Use at your own discretion. Do not use this on an account you cannot afford to lose.
- The Chrome extension does not create leads from content it cannot see. Keep the LinkedIn feed/search tab open in the Chromium session.


## Broad hiring and opportunity classification (updated)
The VPS saver now classifies visible post text using a broad, zero-cost rule engine rather than requiring exact phrases such as "contract staffing":
- Company hiring: hiring announcements, join-our-team, open positions, vacancies, role-specific searches.
- Contract staffing: contract roles, staff augmentation, technical capacity, dedicated/offshore resources and related language.
- Buying intent: requests for agencies, vendors, service providers, external teams, recommendations, RFPs and outsourcing support.
- Indirect signals: expansion, new projects, workload/capacity pressure and resource needs. These are labelled as potential opportunities with lower confidence, not confirmed buyers.
- Job-seeker posts such as "open to work" or "looking for a job" are excluded.
- Lead Type includes a heuristic confidence estimate. This is a rules-based classifier, not an AI model and not a guarantee of buying intent.

The browser collector still only sees post cards LinkedIn has rendered in the currently open feed/content-search tab. It does not discover every LinkedIn post on the platform. Automatic refresh/collection may conflict with LinkedIn terms and can trigger account checks. The five-minute gate uses a timestamp estimate encoded in a post ID; that encoding is not officially documented, so treat it as best-effort rather than an authoritative publication timestamp.


## Apify-style public search adapter (self-hosted, no Apify)
The deployment enables the bundled SearXNG adapter by default. It runs a private SearXNG metasearch instance in Docker and submits six targeted public-web queries for LinkedIn post URLs covering staffing, agencies, recruitment partners, contract developers, marketing services and RFP/vendor requirements. Results are filtered to public LinkedIn post URLs, deduplicated, classified and written to the existing `Auto LinkedIn Leads` worksheet when Google Sheets credentials are configured.

This is an **Apify-inspired public-search workflow**, not a clone of Apify's proprietary Actors or proxy infrastructure:
- It does not log in to LinkedIn, use cookies, bypass CAPTCHAs, rotate proxies, or scrape authenticated pages.
- Search engines may delay indexing LinkedIn posts by hours or days, omit posts, rate-limit or block the VPS IP. A 60-second polling interval means the search is checked every minute; it does **not** mean newly published posts will appear within one minute.
- The LinkedIn post-ID timestamp is an undocumented estimate, not an authoritative original publication timestamp. If strict proof of original publication time is required, these LinkedIn search results cannot be certified as under five minutes old; records without trusted timestamps are rejected.
- The worker logs per-cycle `seen`, `accepted`, `stale`, `untrusted_time`, `duplicate` and `errors` counters. Check with `docker compose logs -f worker`.
- SearXNG uses public search engines according to their availability and terms. Do not increase query volume to evade rate limits.

No paid API or Apify account is required. Search-result availability and freshness are not guaranteed.

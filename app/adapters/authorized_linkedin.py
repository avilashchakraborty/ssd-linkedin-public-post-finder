"""Poll a user-configured, permitted, original-timestamp feed; not LinkedIn itself."""
import logging
import os
from urllib.parse import urlparse
from app.adapters.common import get, failed
from app.strict_linkedin import parse_item

def fetch():
    url = os.getenv("AUTHORIZED_LINKEDIN_FEED_URL", "").strip()
    confirmed = os.getenv("AUTHORIZED_LINKEDIN_FEED_CONFIRMED", "").lower() == "true"
    if not url or not confirmed:
        logging.warning("SOURCE authorized_linkedin NOT_CONFIGURED: permitted feed URL and confirmation required")
        return []
    try:
        p = urlparse(url)
        host = (p.hostname or "").lower()
        if p.scheme != "https" or not host or p.username or p.password or host == "linkedin.com" or host.endswith(".linkedin.com"):
            raise ValueError("Feed must be an independent permitted HTTPS endpoint")
        token = os.getenv("AUTHORIZED_LINKEDIN_FEED_TOKEN", "").strip()
        headers = {"Authorization": "Bearer " + token} if token else {}
        response = get(url, extra_headers=headers, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError("Feed did not return HTTP 200")
        data = response.json()
        entries = data.get("items") if isinstance(data, dict) else None
        if not isinstance(entries, list):
            raise ValueError("Expected a JSON object containing items array")
        records = [r for item in entries if (r := parse_item(item)) is not None]
        logging.info("SOURCE authorized_linkedin returned=%d valid_records=%d", len(entries), len(records))
        return records
    except Exception as e:
        failed("authorized_linkedin", e)
        return []

"""Strict provenance checks for LinkedIn post records from a permitted publisher/feed."""
import re
from datetime import datetime, timezone
from urllib.parse import urlparse, unquote

POST_ID = re.compile(r"(?:^|[-_:/])(activity|ugcPost|share)[-:](\d{19})(?=$|[-/?#])", re.I)
EXACT_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$")
EVIDENCE = "authorized_feed.original_published_at"

def canonical_post(url):
    if not isinstance(url, str):
        return None
    try:
        p = urlparse(url)
        host = (p.hostname or "").lower()
        if p.scheme != "https" or p.username or p.password or p.port not in (None, 443):
            return None
        if host != "linkedin.com" and not host.endswith(".linkedin.com"):
            return None
        path = unquote(p.path)
        if not path.startswith(("/posts/", "/feed/update/")):
            return None
        m = POST_ID.search(path)
        if not m:
            return None
        kind = {"activity": "activity", "ugcpost": "ugcPost", "share": "share"}[m[1].lower()]
        return f"https://www.linkedin.com/feed/update/urn:li:{kind}:{m[2]}/"
    except (ValueError, UnicodeError):
        return None

def original_time(value):
    """Reject date-only, naive, relative and otherwise ambiguous timestamps."""
    if not isinstance(value, str) or not EXACT_TIME.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None

def text_field(item, key, limit=5000):
    value = item.get(key)
    return value.strip()[:limit] if isinstance(value, str) else ""

def parse_item(item):
    """Caller must have verified permission and publication-field semantics."""
    if not isinstance(item, dict):
        return None
    url = canonical_post(item.get("post_url"))
    title = text_field(item, "title", 300) or text_field(item, "text", 300)
    if not url or not title:
        return None
    published = original_time(item.get("original_published_at"))
    followers = item.get("followers")
    if type(followers) is not int or followers < 0:
        followers = None
    return dict(
        source="Authorized LinkedIn feed", source_type="authorized_linkedin",
        source_record_id=url, title=title, post_url=url,
        snippet=text_field(item, "text"), author_name=text_field(item, "author", 300),
        company_name=text_field(item, "company", 300), country=text_field(item, "country", 100),
        contact_email=text_field(item, "business_email", 320),
        contact_phone=text_field(item, "business_phone", 80),
        raw={"followers": followers, "employment_type": text_field(item, "employment_type", 100)},
        published_at=published, published_at_trusted=published is not None,
        timestamp_evidence=EVIDENCE if published else "",
    )

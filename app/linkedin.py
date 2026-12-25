import re
from datetime import datetime, timezone
from urllib.parse import urlparse, parse_qs, unquote
_ID=re.compile(r"(?:activity|ugcPost|share)[-:](\d{19})(?!\d)")
def is_linkedin(url):
    host=(urlparse(url).hostname or "").lower()
    return host=="linkedin.com" or host.endswith(".linkedin.com")
def unwrap(url):
    """Google Alerts links are google.com/url?...&url=<target>; return the target."""
    p=urlparse(url)
    if (p.hostname or "").lower() in ("google.com","www.google.com") and p.path=="/url":
        return (parse_qs(p.query).get("url") or [url])[0]
    return url
def canonical(url):
    """Drop tracking parameters so the same post is stored once."""
    return url.split("?")[0].split("#")[0] if is_linkedin(url) else url
def post_time(url):
    """Creation time held in the top bits of a LinkedIn post ID (ms since epoch).
    Widely observed but not documented by LinkedIn."""
    if not is_linkedin(url): return None
    m=_ID.search(unquote(url))
    return datetime.fromtimestamp((int(m[1])>>22)/1000,timezone.utc) if m else None

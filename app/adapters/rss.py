import feedparser
from dateutil import parser
from datetime import timezone
from app.config import csv_env
from app.adapters.common import get
def fetch():
    out=[]
    for url in csv_env("RSS_FEED_URLS"):
        try:
            feed=feedparser.parse(get(url).text)
            for e in feed.entries:
                link=(e.get("link") or "").strip(); title=(e.get("title") or "").strip()
                if not link or not title: continue
                pub=None; trusted=False; raw=e.get("published") or e.get("updated")
                if raw:
                    try:
                        dt=parser.parse(raw)
                        if dt.tzinfo: pub=dt.astimezone(timezone.utc); trusted=True
                    except Exception: pass
                out.append({"source":"Configured RSS","source_type":"rss","source_record_id":e.get("id",link),
                  "title":title,"post_url":link,"snippet":e.get("summary","") or "",
                  "author_name":e.get("author","") or "","company_name":"","country":"",
                  "published_at":pub,"published_at_trusted":trusted,"raw":{"feed_url":url}})
        except Exception as e: print("[RSS]",type(e).__name__,str(e)[:240],flush=True)
    return out

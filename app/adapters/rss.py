import feedparser
from dateutil import parser
from datetime import timezone
from app.config import csv_env
from app.adapters.common import get,clean
from app.linkedin import unwrap,canonical,is_linkedin,post_time
def fetch():
    out=[]
    for url in csv_env("RSS_FEED_URLS"):
        try:
            feed=feedparser.parse(get(url,accept="application/atom+xml,application/rss+xml,*/*").content)
            for e in feed.entries:
                link=canonical(unwrap((e.get("link") or "").strip())); title=clean(e.get("title"))
                if not link or not title: continue
                pub=None; trusted=False; raw=e.get("published") or e.get("updated")
                if is_linkedin(link):
                    # Feed time is when the alert fired, not when the post was written.
                    pub=post_time(link); trusted=pub is not None
                elif raw and "google.com/alerts/" not in url:
                    try:
                        dt=parser.parse(raw)
                        if dt.tzinfo: pub=dt.astimezone(timezone.utc); trusted=True
                    except Exception: pass
                out.append({"source":"Configured RSS","source_type":"rss","source_record_id":e.get("id",link),
                  "title":title,"post_url":link,"snippet":clean(e.get("summary")),
                  "author_name":e.get("author","") or "","company_name":"","country":"",
                  "published_at":pub,"published_at_trusted":trusted,"raw":{"feed_url":url}})
        except Exception as e: print("[RSS]",type(e).__name__,str(e)[:240],flush=True)
    return out

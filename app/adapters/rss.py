import re
import feedparser
from app.config import csv_env
from app.adapters.common import get,clean,aware,failed,record
from app.linkedin import unwrap,canonical,is_linkedin,post_time
def fetch():
    out=[]
    for url in csv_env("RSS_FEED_URLS"):
        alerts="google.com/alerts/" in url
        try:
            feed=feedparser.parse(get(url,accept="application/atom+xml,application/rss+xml,*/*").content)
            for e in feed.entries:
                link=canonical(unwrap((e.get("link") or "").strip())); title=clean(e.get("title"))
                if not link or not title: continue
                # An alert's own date is when it fired, and "updated" is an edit: neither is publication time.
                if is_linkedin(link): published,evidence=post_time(link),"linkedin.post_id"
                elif alerts: published,evidence=None,""
                else: published,evidence=aware(e.get("published")),"rss.published"
                author=re.match(r"(.+?)['’]s? Post\b",title)
                out.append(record("Google Alerts" if alerts else "RSS","public_search" if alerts else "rss",title,link,
                  published,evidence,snippet=clean(e.get("summary")),
                  author_name=author[1] if author else e.get("author") or ""))
        except Exception as e: failed("RSS",e)
    return out

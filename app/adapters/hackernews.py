import time
from datetime import datetime,timezone
from app.config import ENABLE_HACKERNEWS,MAX_POST_AGE_SECONDS
from app.adapters.common import get,clean,failed,record
URL="https://hn.algolia.com/api/v1/search_by_date"
def fetch():
    if not ENABLE_HACKERNEWS: return []
    out=[]
    try:
        since=int(time.time())-MAX_POST_AGE_SECONDS-60
        data=get(URL,{"tags":"(story,comment)","numericFilters":f"created_at_i>{since}","hitsPerPage":"200"}).json()
        for h in data.get("hits",[]):
            text=clean(h.get("story_text") or h.get("comment_text"))
            ts=h.get("created_at_i")
            out.append(record("Hacker News","forum",h.get("title") or text[:120],
              f"https://news.ycombinator.com/item?id={h['objectID']}",
              datetime.fromtimestamp(ts,timezone.utc) if ts else None,"hackernews.created_at_i",
              snippet=text[:5000],author_name=h.get("author") or ""))
    except Exception as e: failed("Hacker News",e)
    return out

import os
from app.config import ENABLE_SEARXNG
from app.adapters.common import get,failed,record
from app.linkedin import canonical,is_linkedin,post_time
QUERIES = [
 'site:linkedin.com/posts ("looking for" OR "need" OR "seeking") ("contract staffing" OR "staff augmentation" OR "IT staffing")',
 'site:linkedin.com/posts ("looking for" OR "need") ("digital marketing agency" OR "SEO agency" OR "lead generation agency")',
 'site:linkedin.com/posts ("looking for" OR "need" OR "seeking") ("recruitment partner" OR "staffing vendor" OR "manpower supplier")',
 'site:linkedin.com/posts ("hiring" OR "we are hiring") ("contract developers" OR "Java developers" OR "Python developers")',
 'site:linkedin.com/posts ("looking for" OR "need") ("social media agency" OR "Google Ads agency" OR "performance marketing")',
 'site:linkedin.com/posts ("RFP" OR "vendor empanelment") (staffing OR recruitment OR manpower)'
]
def fetch():
    if not ENABLE_SEARXNG: return []
    base=os.getenv("SEARXNG_BASE_URL","http://searxng:8080").rstrip("/")
    out=[]
    for q in QUERIES:
        try:
            data=get(base+"/search",{"q":q,"format":"json","categories":"general","time_range":"day","language":"all"}).json()
            for r in data.get("results",[]):
                url=canonical((r.get("url") or "").strip())
                if not is_linkedin(url) or not ("/posts/" in url or "/feed/update/" in url): continue
                # publishedDate from a search engine may be an index date, so it is ignored.
                out.append(record("SearXNG public search","public_search",(r.get("title") or "").strip(),url,
                  post_time(url),"linkedin.post_id",snippet=r.get("content") or "",raw={"engine":r.get("engine","")}))
        except Exception as e: failed("SearXNG",e)
    return out

import os
from dateutil import parser
from datetime import timezone
from app.adapters.common import get
from app.linkedin import canonical,is_linkedin,post_time
QUERIES = [
 'site:linkedin.com/posts ("looking for" OR "need" OR "seeking") ("contract staffing" OR "staff augmentation" OR "IT staffing")',
 'site:linkedin.com/posts ("looking for" OR "need") ("digital marketing agency" OR "SEO agency" OR "lead generation agency")',
 'site:linkedin.com/posts ("looking for" OR "need" OR "seeking") ("recruitment partner" OR "staffing vendor" OR "manpower supplier")',
 'site:linkedin.com/posts ("hiring" OR "we are hiring") ("contract developers" OR "Java developers" OR "Python developers")',
 'site:linkedin.com/posts ("looking for" OR "need") ("social media agency" OR "Google Ads agency" OR "performance marketing")',
 'site:linkedin.com/posts ("RFP" OR "vendor empanelment") (staffing OR recruitment OR manpower)'
]
def parse_date(value):
    if not value: return None,False
    try:
        dt=parser.parse(str(value))
        if dt.tzinfo is None: return None,False
        return dt.astimezone(timezone.utc),True
    except Exception: return None,False
def fetch():
    base=os.getenv("SEARXNG_BASE_URL","http://searxng:8080").rstrip("/")
    out=[]
    for q in QUERIES:
        try:
            data=get(base+"/search",{"q":q,"format":"json","categories":"general","time_range":"day","language":"all"}).json()
            for r in data.get("results",[]):
                url=(r.get("url") or "").strip(); title=(r.get("title") or "").strip()
                if not url or not title: continue
                if not is_linkedin(url) or not ("/posts/" in url or "/feed/update/" in url): continue
                url=canonical(url)
                pub,trusted=parse_date(r.get("publishedDate") or r.get("published_date"))
                if not trusted: pub=post_time(url); trusted=pub is not None
                out.append({"source":"SearXNG public search","source_type":"public_search","source_record_id":url,
                  "title":title,"post_url":url,"snippet":r.get("content","") or "",
                  "author_name":"","company_name":"","country":"","published_at":pub,
                  "published_at_trusted":trusted,"raw":{"query":q,"engine":r.get("engine",""),"publishedDate":r.get("publishedDate")}})
        except Exception as e: print("[SearXNG]",type(e).__name__,str(e)[:240],flush=True)
    return out

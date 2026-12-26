import logging,time
from datetime import datetime,timezone
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from dateutil import parser
from app.config import REQUEST_TIMEOUT, USER_AGENT
BACKOFF_SECONDS=900
_paused={}
_errors=[]
class Paused(Exception): pass
def get(url, params=None, accept="application/json", extra_headers=None, allow_redirects=True):
    """GET that stops calling a host for 15 minutes once it says no."""
    host=urlparse(url).netloc
    if time.time()<_paused.get(host,0): raise Paused(host)
    r=requests.get(url,params=params,timeout=REQUEST_TIMEOUT,headers={"User-Agent":USER_AGENT,"Accept":accept,**(extra_headers or {})},allow_redirects=allow_redirects)
    if r.status_code in (401,403,429,503): _paused[host]=time.time()+BACKOFF_SECONDS
    r.raise_for_status()
    return r
def failed(source, e):
    if isinstance(e,Paused):
        logging.info("SOURCE %s paused due to prior access/rate-limit response",source); return
    _errors.append(source)
    logging.warning("SOURCE %s failed: %s status=%s",source,type(e).__name__,getattr(getattr(e,"response",None),"status_code",None))
def take_errors():
    n=len(_errors); _errors.clear(); return n
def aware(value):
    """Parse a timestamp; None unless it states its own timezone."""
    try: dt=parser.parse(str(value)) if value else None
    except (ValueError,OverflowError): return None
    return dt.astimezone(timezone.utc) if dt and dt.tzinfo else None
def clean(s):
    return BeautifulSoup(s or "", "html.parser").get_text(" ",strip=True)
def record(source, source_type, title, url, published, evidence, **extra):
    """published must be the source's own publication time; evidence names the field it came from."""
    return {"source":source,"source_type":source_type,"source_record_id":url,"title":title,"post_url":url,
      "snippet":"","author_name":"","company_name":"","country":"","raw":{},**extra,
      "published_at":published,"published_at_trusted":published is not None and evidence != "linkedin.post_id",
      "timestamp_evidence":evidence if published else ""}

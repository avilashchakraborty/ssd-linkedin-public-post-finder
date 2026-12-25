import os,time,logging,json
from app.db import init_db,connect
from app.config import POLL_SECONDS,MAX_POST_AGE_SECONDS,ENABLE_SEARXNG
from app.classify import classify
from app.freshness import validate
from app.adapters import searxng,rss,greenhouse,lever
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),format="%(asctime)s %(levelname)s %(message)s")
ADAPTERS=([searxng.fetch] if ENABLE_SEARXNG else [])+[rss.fetch,greenhouse.fetch,lever.fetch]
SKIPPED=set()
def process(item):
    title=(item.get("title") or "").strip(); url=(item.get("post_url") or "").strip()
    if not title or not url: return "invalid"
    ok,age,reason=validate(item.get("published_at"),item.get("published_at_trusted",False),max_age_seconds=MAX_POST_AGE_SECONDS)
    if not ok:
        if url not in SKIPPED:
            SKIPPED.add(url)
            logging.info("SKIP %s age=%s title=%s url=%s",reason,f"{age/3600:.1f}h" if age is not None else "unknown",title[:80],url)
        return reason
    category,intent,score=classify(title,item.get("snippet",""))
    payload={**item,"service_category":category,"intent_type":intent,"intent_score":score,
      "post_age_seconds_at_discovery":age,"raw_json":json.dumps(item.get("raw",{}))}
    with connect() as c:
        cur=c.execute("""
        INSERT INTO leads(source,source_type,source_record_id,title,post_url,snippet,author_name,company_name,country,
        service_category,intent_type,intent_score,published_at,published_at_trusted,post_age_seconds_at_discovery,raw)
        VALUES(%(source)s,%(source_type)s,%(source_record_id)s,%(title)s,%(post_url)s,%(snippet)s,%(author_name)s,
        %(company_name)s,%(country)s,%(service_category)s,%(intent_type)s,%(intent_score)s,%(published_at)s,
        %(published_at_trusted)s,%(post_age_seconds_at_discovery)s,%(raw_json)s)
        ON CONFLICT(post_url) DO NOTHING RETURNING *
        """,payload)
        lead=cur.fetchone()
    if not lead: return "duplicate"
    logging.info("FRESH id=%s age=%ss intent=%s category=%s url=%s",lead["id"],age,intent,category,url)
    if os.getenv("SYNC_TO_GOOGLE_SHEETS","false").lower()=="true":
        try:
            from app.sheets import append
            append(lead)
        except Exception: logging.exception("Sheets sync failed")
    return "accepted"
def cycle():
    stats={"seen":0,"accepted":0,"stale":0,"untimestamped":0,"errors":0}
    for adapter in ADAPTERS:
        try:
            items=adapter(); stats["seen"]+=len(items)
            for item in items:
                try:
                    result=process(item)
                    if result=="accepted": stats["accepted"]+=1
                    elif result=="too_old": stats["stale"]+=1
                    elif "timestamp" in result or "timezone" in result: stats["untimestamped"]+=1
                except Exception: stats["errors"]+=1; logging.exception("Record failed")
        except Exception: stats["errors"]+=1; logging.exception("Adapter failed: %s",adapter.__module__)
    logging.info("CYCLE %s",stats)
def main():
    init_db(); logging.info("SSD Finder online: poll=%ss max_age=%ss",POLL_SECONDS,MAX_POST_AGE_SECONDS)
    while True:
        start=time.time(); cycle(); time.sleep(max(1,POLL_SECONDS-(time.time()-start)))
if __name__=="__main__": main()

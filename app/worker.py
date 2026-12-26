import os,time,logging,json
from pathlib import Path
from app import sheets, exports
from app.db import init_db,connect
from app.config import POLL_SECONDS,MAX_POST_AGE_SECONDS,HEARTBEAT_FILE,LINKEDIN_ONLY
from app.classify import classify
from app.freshness import validate
from app.adapters import searxng,rss,greenhouse,ashby,hackernews,common,authorized_linkedin
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),format="%(asctime)s %(levelname)s %(message)s")
ADAPTERS=[authorized_linkedin.fetch] if LINKEDIN_ONLY else [authorized_linkedin.fetch,rss.fetch,hackernews.fetch,greenhouse.fetch,ashby.fetch,searxng.fetch]
STALE_LOGGED=set()
def process(conn,item):
    title=(item.get("title") or "").strip(); url=(item.get("post_url") or "").strip()
    if not title or not url: return "invalid"
    if LINKEDIN_ONLY and item.get("source_type") != "authorized_linkedin": return "invalid"
    category,intent,score,qualified=classify(title,item["snippet"],item["source_type"],item["raw"].get("employment_type",""))
    ok,age,reason=validate(item["published_at"],item["published_at_trusted"],max_age_seconds=MAX_POST_AGE_SECONDS)
    if not ok:
        if qualified and url not in STALE_LOGGED:
            if len(STALE_LOGGED)>=10000: STALE_LOGGED.clear()
            STALE_LOGGED.add(url)
            logging.info("REJECT %s age=%s title=%s url=%s",reason,f"{age}s" if age is not None else "unknown",title[:80],url)
        return "stale" if reason=="too_old" else "untrusted_time"
    if not qualified: return "not_relevant"
    lead=conn.execute("""
        INSERT INTO leads(source,source_type,source_record_id,title,post_url,snippet,author_name,company_name,country,
          service_category,intent_type,intent_score,published_at,published_at_trusted,timestamp_evidence,
          post_age_seconds_at_discovery,contact_email,contact_phone,raw)
        VALUES(%(source)s,%(source_type)s,%(source_record_id)s,%(title)s,%(post_url)s,%(snippet)s,%(author_name)s,
          %(company_name)s,%(country)s,%(category)s,%(intent)s,%(score)s,%(published_at)s,TRUE,%(timestamp_evidence)s,
          %(age)s,%(contact_email)s,%(contact_phone)s,%(raw_json)s)
        ON CONFLICT(post_url) DO NOTHING RETURNING id""",
        {**item,"title":title,"post_url":url,"category":category,"intent":intent,"score":score,"age":age,
         "contact_email":item.get("contact_email",""),"contact_phone":item.get("contact_phone",""),"raw_json":json.dumps(item["raw"])}).fetchone()
    if not lead: return "duplicate"
    logging.info("FRESH id=%s age=%ss intent=%s category=%s evidence=%s url=%s",lead["id"],age,intent,category,item["timestamp_evidence"],url)
    return "accepted"
def cycle():
    stats=dict.fromkeys(["seen","accepted","duplicate","stale","untrusted_time","not_relevant","invalid","sheet_rows_added","errors"],0)
    for adapter in ADAPTERS:
        try: items=adapter()
        except Exception: stats["errors"]+=1; logging.exception("Adapter failed: %s",adapter.__module__); continue
        logging.info("SOURCE %s candidates=%d",adapter.__module__,len(items))
        stats["seen"]+=len(items)
        with connect() as conn:
            for item in items:
                try:
                    with conn.transaction(): stats[process(conn,item)]+=1
                except Exception: stats["errors"]+=1; logging.exception("Record failed")
    stats["errors"]+=common.take_errors()
    if sheets.enabled():
        try: stats["sheet_rows_added"]=sheets.sync()
        except Exception: stats["errors"]+=1; logging.exception("Sheets sync failed; will retry next cycle")
    try: exports.write_today()
    except Exception: stats["errors"]+=1; logging.exception("Daily export failed")
    with connect() as conn: conn.execute("INSERT INTO run_log(stats) VALUES(%s)",(json.dumps(stats),))
    logging.info("CYCLE %s",stats)
    return stats
def main():
    init_db(); logging.info("SSD Finder online: poll=%ss max_age=%ss sheets=%s",POLL_SECONDS,MAX_POST_AGE_SECONDS,sheets.enabled())
    while True:
        start=time.time()
        try: cycle(); Path(HEARTBEAT_FILE).touch()
        except Exception: logging.exception("Cycle failed; retrying")
        time.sleep(max(1,POLL_SECONDS-(time.time()-start)))
if __name__=="__main__": main()

import html
from app.config import csv_env
from app.adapters.common import get,clean,aware,failed,record
def fetch():
    out=[]
    for board in csv_env("GREENHOUSE_BOARDS"):
        try:
            for j in get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs").json().get("jobs",[]):
                # updated_at changes on every edit, so only first_published counts.
                out.append(record(f"Greenhouse:{board}","job_board",j.get("title") or "",j.get("absolute_url") or "",
                  aware(j.get("first_published")),"greenhouse.first_published",
                  snippet=clean(html.unescape(j.get("content") or "")),company_name=j.get("company_name") or board,
                  country=(j.get("location") or {}).get("name") or ""))
        except Exception as e: failed(f"Greenhouse:{board}",e)
    return out

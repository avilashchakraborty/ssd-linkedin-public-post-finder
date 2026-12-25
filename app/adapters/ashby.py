from app.config import csv_env
from app.adapters.common import get,aware,failed,record
def fetch():
    out=[]
    for board in csv_env("ASHBY_BOARDS"):
        try:
            for j in get(f"https://api.ashbyhq.com/posting-api/job-board/{board}").json().get("jobs",[]):
                if j.get("isListed") is False: continue
                address=((j.get("address") or {}).get("postalAddress") or {})
                out.append(record(f"Ashby:{board}","job_board",j.get("title") or "",j.get("jobUrl") or "",
                  aware(j.get("publishedAt")),"ashby.publishedAt",
                  snippet=(j.get("descriptionPlain") or "")[:5000],company_name=board,
                  country=address.get("addressCountry") or j.get("location") or "",
                  raw={"employment_type":j.get("employmentType") or ""}))
        except Exception as e: failed(f"Ashby:{board}",e)
    return out

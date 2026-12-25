from app.config import csv_env
from app.adapters.common import get,clean
def fetch():
    out=[]
    for board in csv_env("GREENHOUSE_BOARDS"):
        try:
            data=get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs",{"content":"true"}).json()
            for j in data.get("jobs",[]):
                out.append({"source":f"Greenhouse:{board}","source_type":"job_board","source_record_id":str(j.get("id","")),
                  "title":j.get("title","Job opening"),"post_url":j.get("absolute_url",""),
                  "snippet":clean(j.get("content","")),"author_name":"","company_name":board,"country":"",
                  "published_at":None,"published_at_trusted":False,"raw":{"location":(j.get("location") or {}).get("name","")}})
        except Exception as e: print("[Greenhouse]",board,str(e)[:200],flush=True)
    return out

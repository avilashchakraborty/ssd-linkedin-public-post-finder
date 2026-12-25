from app.config import csv_env
from app.adapters.common import get,clean
def fetch():
    out=[]
    for site in csv_env("LEVER_SITES"):
        try:
            data=get(f"https://api.lever.co/v0/postings/{site}",{"mode":"json"}).json()
            for j in data if isinstance(data,list) else []:
                out.append({"source":f"Lever:{site}","source_type":"job_board","source_record_id":str(j.get("id","")),
                  "title":j.get("text","Job opening"),"post_url":j.get("hostedUrl",""),
                  "snippet":clean(j.get("descriptionPlain","")),"author_name":"","company_name":site,"country":"",
                  "published_at":None,"published_at_trusted":False,"raw":{"location":(j.get("categories") or {}).get("location","")}})
        except Exception as e: print("[Lever]",site,str(e)[:200],flush=True)
    return out

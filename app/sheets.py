import os
from pathlib import Path
import gspread
from google.oauth2.service_account import Credentials
from app.db import connect
HEADERS=["ID","First discovered UTC","Original published UTC","Age seconds","Source","Intent","Category","Score","Author","Company","Country","Title","Snippet","Post URL","Email","Phone"]
FIELDS=["id","first_discovered_at","published_at","post_age_seconds_at_discovery","source","intent_type","service_category","intent_score","author_name","company_name","country","title","snippet","post_url","contact_email","contact_phone"]
def enabled(): return os.getenv("SYNC_TO_GOOGLE_SHEETS","false").lower()=="true"
def worksheet(sh,name):
    """Return our own tab, creating it if missing. Never write to a tab we did not create."""
    ws=next((w for w in sh.worksheets() if w.title==name),None)
    if ws is None: ws=sh.add_worksheet(title=name,rows=2000,cols=len(HEADERS))
    values=ws.get_all_values()
    if not values: ws.append_row(HEADERS,value_input_option="RAW")
    elif values[0][:len(HEADERS)]!=HEADERS:
        raise RuntimeError(f"Tab '{name}' holds other data; refusing to write. Set GOOGLE_WORKSHEET to a new name.")
    return ws
def sync():
    """Append leads not yet in the sheet; unsent ones are retried next cycle."""
    with connect() as c:
        rows=c.execute("SELECT * FROM leads WHERE sheet_synced_at IS NULL ORDER BY id LIMIT 200").fetchall()
        if not rows: return 0
        f=os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE","")
        if not f or not Path(f).exists(): raise RuntimeError("Google service account JSON missing")
        name=os.getenv("GOOGLE_WORKSHEET","").strip()
        if not name: raise RuntimeError("GOOGLE_WORKSHEET is empty")
        creds=Credentials.from_service_account_file(f,scopes=["https://www.googleapis.com/auth/spreadsheets"])
        ws=worksheet(gspread.authorize(creds).open_by_key(os.environ["GOOGLE_SHEET_ID"]),name)
        ws.append_rows([[v if isinstance(v,int) else str(v or "") for v in (r[k] for k in FIELDS)] for r in rows],value_input_option="RAW")
        c.execute("UPDATE leads SET sheet_synced_at=NOW() WHERE id=ANY(%s)",([r["id"] for r in rows],))
    return len(rows)

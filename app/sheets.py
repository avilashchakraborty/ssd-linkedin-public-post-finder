import os,sys
from pathlib import Path
import gspread
from google.oauth2.service_account import Credentials
from app.config import MAX_POST_AGE_SECONDS,flag,LINKEDIN_ONLY
from app.db import connect
from app.strict_linkedin import EVIDENCE
LEGACY_HEADERS=["Lead ID","Discovered UTC","Original published UTC","Minutes since posting","Author","Company","Country","Post text","Intent","Category","Score","Source","Timestamp evidence","Post URL"]
HEADERS=LEGACY_HEADERS+["Followers","Business email","Business phone"]
URL_COL=HEADERS.index("Post URL")
def enabled(): return flag("SYNC_TO_GOOGLE_SHEETS","false")
def open_book():
    f=os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE","")
    if not f or not Path(f).exists(): raise RuntimeError("Google service account JSON missing: put it in credentials/google-service-account.json")
    creds=Credentials.from_service_account_file(f,scopes=["https://www.googleapis.com/auth/spreadsheets"])
    return gspread.authorize(creds).open_by_key(os.environ["GOOGLE_SHEET_ID"])
def worksheet(book):
    """Return our own tab and its rows, creating it if missing. Never write to a tab we did not create."""
    name=os.getenv("GOOGLE_WORKSHEET","").strip()
    if not name: raise RuntimeError("GOOGLE_WORKSHEET is empty")
    ws=next((w for w in book.worksheets() if w.title==name),None)
    if ws is None: ws=book.add_worksheet(title=name,rows=1000,cols=len(HEADERS))
    values=ws.get_all_values()
    if not any(any(row) for row in values):  # gspread returns [[]] for an empty tab
        ws.append_row(HEADERS,value_input_option="RAW"); values=[HEADERS]
    elif values[0]==LEGACY_HEADERS and not any(any(r[len(LEGACY_HEADERS):]) for r in values[1:]):
        # Preserve every existing cell; only add the three missing header cells.
        if ws.col_count < len(HEADERS): ws.resize(cols=len(HEADERS))
        ws.update(range_name="O1:Q1",values=[HEADERS[len(LEGACY_HEADERS):]],value_input_option="RAW")
        values[0]=HEADERS
    elif values[0][:len(HEADERS)]!=HEADERS:
        raise RuntimeError(f"Tab '{name}' holds other data; refusing to write. Set GOOGLE_WORKSHEET to a new name.")
    return ws,values
def to_row(r):
    text=r["title"] if r["title"] in (r["snippet"] or "") or not r["snippet"] else f"{r['title']}\n{r['snippet']}"
    return [r["id"],r["first_discovered_at"].strftime("%Y-%m-%d %H:%M:%S"),r["published_at"].strftime("%Y-%m-%d %H:%M:%S"),
      round(r["post_age_seconds_at_discovery"]/60,1),r["author_name"],r["company_name"],r["country"],text[:5000],
      r["intent_type"],r["service_category"],r["intent_score"],r["source"],r["timestamp_evidence"],r["post_url"],
      (r.get("raw") or {}).get("followers") if (r.get("raw") or {}).get("followers") is not None else "",
      r.get("contact_email") or "",r.get("contact_phone") or ""]
def sync():
    """Append leads not yet in the sheet; anything unsent is retried next cycle."""
    with connect() as c:
        rows=c.execute("""SELECT * FROM leads WHERE sheet_synced_at IS NULL AND timestamp_evidence<>''
          AND published_at_trusted IS TRUE AND timestamp_evidence<>'linkedin.post_id'
          AND post_age_seconds_at_discovery BETWEEN 0 AND %s
          AND (%s=FALSE OR (source_type='authorized_linkedin' AND timestamp_evidence=%s)) ORDER BY id LIMIT 200""",(MAX_POST_AGE_SECONDS,LINKEDIN_ONLY,EVIDENCE)).fetchall()
        if not rows: return 0
        ws,values=worksheet(open_book())
        present={v[URL_COL] for v in values if len(v)>URL_COL}
        new=[to_row(r) for r in rows if r["post_url"] not in present]
        if new: ws.append_rows(new,value_input_option="RAW",table_range="A1")
        c.execute("UPDATE leads SET sheet_synced_at=NOW() WHERE id=ANY(%s)",([r["id"] for r in rows],))
    return len(new)
def verify():
    """Create the tab if needed, then confirm every synced lead really is in the sheet."""
    book=open_book(); others=[w.title for w in book.worksheets()]
    ws,values=worksheet(book)
    present={v[URL_COL] for v in values[1:] if len(v)>URL_COL}
    with connect() as c: synced={r["post_url"] for r in c.execute("SELECT post_url FROM leads WHERE sheet_synced_at IS NOT NULL AND timestamp_evidence<>'linkedin.post_id' AND (%s=FALSE OR (source_type='authorized_linkedin' AND timestamp_evidence=%s))",(LINKEDIN_ONLY,EVIDENCE)).fetchall()}
    print(f"Spreadsheet: {book.title}\nTabs before this check: {others}\nOur tab: {ws.title}, {len(values)-1} lead rows")
    print(f"Synced leads in database: {len(synced)}, missing from sheet: {len(synced-present)}")
    return not synced-present
if __name__=="__main__": sys.exit(0 if verify() else 1)

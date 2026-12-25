import os
from pathlib import Path
import gspread
from google.oauth2.service_account import Credentials
HEADERS=["ID","First discovered UTC","Original published UTC","Age seconds","Source","Intent","Category","Score","Author","Company","Country","Title","Snippet","Post URL","Email","Phone"]
def append(row):
    f=os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE","")
    if not f or not Path(f).exists(): raise RuntimeError("Google service account JSON missing")
    creds=Credentials.from_service_account_file(f,scopes=["https://www.googleapis.com/auth/spreadsheets"])
    gc=gspread.authorize(creds); sh=gc.open_by_key(os.environ["GOOGLE_SHEET_ID"])
    name=os.getenv("GOOGLE_WORKSHEET","Fresh Leads")
    try: ws=sh.worksheet(name)
    except gspread.WorksheetNotFound: ws=sh.add_worksheet(title=name,rows=2000,cols=len(HEADERS))
    if not ws.get_all_values(): ws.append_row(HEADERS,value_input_option="RAW")
    ws.append_row([row["id"],str(row["first_discovered_at"]),str(row["published_at"]),
      row["post_age_seconds_at_discovery"],row["source"],row["intent_type"],row["service_category"],
      row["intent_score"],row["author_name"],row["company_name"],row["country"],row["title"],
      row["snippet"],row["post_url"],row["contact_email"],row["contact_phone"]],value_input_option="RAW")

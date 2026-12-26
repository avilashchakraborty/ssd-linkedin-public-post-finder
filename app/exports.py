"""Daily snapshots from durable PostgreSQL storage; same strict eligibility as Sheets."""
import csv
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from openpyxl import Workbook
from app.config import EXPORT_DIR, LINKEDIN_ONLY, MAX_POST_AGE_SECONDS
from app.db import connect
from app.strict_linkedin import EVIDENCE

COLUMNS = ["id","first_discovered_at","published_at","post_age_seconds_at_discovery",
           "author_name","company_name","country","intent_type","service_category",
           "intent_score","title","snippet","post_url","source","timestamp_evidence",
           "followers","contact_email","contact_phone"]

def safe_cell(value):
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return value
    value = str(value)
    # Prevent spreadsheet formula interpretation of untrusted text (also in CSV).
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t","\r","\n")) else value

def row_values(row):
    return [safe_cell((row.get("raw") or {}).get("followers") if k == "followers" else row.get(k)) for k in COLUMNS]

def write_today(now=None):
    now = now or datetime.now(timezone.utc)
    start = now.astimezone(timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0)
    with connect() as conn:
        rows = conn.execute("""
            SELECT * FROM leads WHERE first_discovered_at >= %s AND first_discovered_at < %s
            AND published_at_trusted IS TRUE AND post_age_seconds_at_discovery BETWEEN 0 AND %s
            AND timestamp_evidence <> '' AND timestamp_evidence <> 'linkedin.post_id'
            AND (%s = FALSE OR (source_type='authorized_linkedin' AND timestamp_evidence=%s))
            ORDER BY id
        """, (start,start+timedelta(days=1),MAX_POST_AGE_SECONDS,LINKEDIN_ONLY,EVIDENCE)).fetchall()
    out = Path(EXPORT_DIR); out.mkdir(parents=True,exist_ok=True)
    base = out / ("linkedin_leads_" + start.date().isoformat())
    temp_csv = base.with_suffix(".csv.tmp")
    with temp_csv.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f); w.writerow(COLUMNS)
        w.writerows(row_values(row) for row in rows)
    os.replace(temp_csv,base.with_suffix(".csv"))
    wb=Workbook(write_only=True); ws=wb.create_sheet("Fresh Leads")
    ws.append(COLUMNS)
    for row in rows: ws.append(row_values(row))
    tmp_xlsx=base.with_suffix(".xlsx.tmp")
    wb.save(tmp_xlsx)
    os.replace(tmp_xlsx,base.with_suffix(".xlsx"))
    return len(rows)

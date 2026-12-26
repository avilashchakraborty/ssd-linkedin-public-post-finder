import os,io,secrets
from flask import Flask,request,jsonify,send_file,abort
from openpyxl import Workbook
from app.db import connect
from app.config import MAX_POST_AGE_SECONDS,LINKEDIN_ONLY
from app.exports import safe_cell
app=Flask(__name__)
FILTER=" WHERE published_at_trusted IS TRUE AND timestamp_evidence<>'linkedin.post_id' AND post_age_seconds_at_discovery BETWEEN 0 AND "+str(MAX_POST_AGE_SECONDS)
if LINKEDIN_ONLY: FILTER+=" AND source_type='authorized_linkedin' AND timestamp_evidence='authorized_feed.original_published_at'"
def auth():
    expected=os.getenv("APP_API_KEY","")
    supplied=request.headers.get("X-API-Key","")
    return bool(expected) and secrets.compare_digest(expected,supplied)
@app.before_request
def protect():
    if request.path!="/health" and not auth(): abort(401)
@app.get("/health")
def health(): return jsonify(status="ok",service="SSD LinkedIn Public Post Finder")
@app.get("/")
def home():
    with connect() as c:
        rows=c.execute("SELECT id,title,post_url,post_age_seconds_at_discovery,intent_type,service_category,intent_score,source FROM leads"+FILTER+" ORDER BY first_discovered_at DESC LIMIT 200").fetchall()
        total=c.execute("SELECT COUNT(*) n FROM leads"+FILTER).fetchone()["n"]
    esc=lambda x:str(x or "").replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")
    html=["<!doctype html><meta name='viewport' content='width=device-width'><title>SSD Finder</title>",
      "<style>body{font:14px system-ui;max-width:1200px;margin:30px auto;padding:0 16px;color:#17251d}table{border-collapse:collapse;width:100%;font-size:12px}td,th{padding:8px;border-bottom:1px solid #ddd;text-align:left}a{color:#08794d}</style>",
      f"<h1>SSD LinkedIn Public Post Finder</h1><p>Qualified fresh posts: <b>{total}</b></p><p>Strict rule: trusted original timestamp, age 0–{MAX_POST_AGE_SECONDS} seconds.</p>",
      "<table><tr><th>ID</th><th>Post</th><th>Age sec</th><th>Intent</th><th>Category</th><th>Score</th><th>Source</th></tr>"]
    for r in rows: html.append(f"<tr><td>{r['id']}</td><td><a target='_blank' rel='noreferrer' href='{esc(r['post_url'])}'>{esc(r['title'][:160])}</a></td><td>{r['post_age_seconds_at_discovery']}</td><td>{esc(r['intent_type'])}</td><td>{esc(r['service_category'])}</td><td>{r['intent_score']}</td><td>{esc(r['source'])}</td></tr>")
    html.append("</table><p>Undated or untrusted search results are rejected, not labelled fresh.</p>")
    return "".join(html)
@app.get("/api/leads")
def api():
    limit=min(max(int(request.args.get("limit",100)),1),2000)
    with connect() as c: rows=c.execute("SELECT * FROM leads"+FILTER+" ORDER BY first_discovered_at DESC LIMIT %s",(limit,)).fetchall()
    return jsonify([{k:str(v) if v is not None else None for k,v in r.items()} for r in rows])
@app.get("/api/status")
def status():
    with connect() as c: row=c.execute("SELECT finished_at,stats FROM run_log ORDER BY id DESC LIMIT 1").fetchone()
    configured=bool(os.getenv("AUTHORIZED_LINKEDIN_FEED_URL","").strip()) and os.getenv("AUTHORIZED_LINKEDIN_FEED_CONFIRMED","").lower()=="true"
    return jsonify(linkedin_only=LINKEDIN_ONLY,source_configured=configured,last_cycle=row)

@app.get("/export.xlsx")
def export():
    cols=["id","first_discovered_at","published_at","post_age_seconds_at_discovery","source","intent_type","service_category","intent_score","author_name","company_name","country","title","snippet","post_url","contact_email","contact_phone"]
    wb=Workbook(); ws=wb.active; ws.title="Fresh Leads"; ws.append(cols)
    with connect() as c: rows=c.execute("SELECT * FROM leads"+FILTER+" ORDER BY first_discovered_at DESC").fetchall()
    for r in rows: ws.append([safe_cell(r.get(k)) for k in cols])
    ws.freeze_panes="A2"; ws.auto_filter.ref=ws.dimensions
    out=io.BytesIO(); wb.save(out); out.seek(0)
    return send_file(out,as_attachment=True,download_name="ssd_fresh_leads.xlsx",mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

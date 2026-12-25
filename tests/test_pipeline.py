"""End-to-end checks against a throwaway database and a fake spreadsheet. Live data is never touched."""
import json,os,time
from datetime import datetime,timezone,timedelta
from urllib.parse import quote
import psycopg,pytest
LIVE=os.environ["DATABASE_URL"]; TEST=LIVE.rsplit("/",1)[0]+"/ssd_selftest"
os.environ.update(DATABASE_URL=TEST,SYNC_TO_GOOGLE_SHEETS="true",GOOGLE_WORKSHEET="Auto LinkedIn Leads",ENABLE_SEARXNG="false",
  ENABLE_HACKERNEWS="true",MAX_POST_AGE_SECONDS="259200",RSS_FEED_URLS="https://www.google.com/alerts/feeds/1/2,https://feed.example/rss",
  GREENHOUSE_BOARDS="acme",ASHBY_BOARDS="beta")
from app import worker,sheets,config
from app.adapters import common
from app.db import init_db,connect
from app.classify import classify
def ago(s): return datetime.now(timezone.utc)-timedelta(seconds=s)
def linkedin(s,slug="buyer"): return f"https://www.linkedin.com/posts/{slug}_x-activity-{int(ago(s).timestamp()*1000)<<22}-ab"
class Tab:
    def __init__(self,title,rows): self.title=title; self.rows=rows
    def get_all_values(self): return [[str(c) for c in r] for r in self.rows] or [[]]   # as real gspread does
    def append_row(self,r,**k): self.rows.append(r)
    def append_rows(self,r,**k): self.rows+=r
class Book:
    title="Fake"
    def __init__(self): self.tabs=[Tab("shivohamshiv",[["Name"],["keep me"]])]
    def worksheets(self): return list(self.tabs)
    def add_worksheet(self,title,**k): self.tabs.append(Tab(title,[])); return self.tabs[-1]
@pytest.fixture
def world(monkeypatch):
    with psycopg.connect(LIVE,autocommit=True) as c:
        c.execute("DROP DATABASE IF EXISTS ssd_selftest WITH (FORCE)"); c.execute("CREATE DATABASE ssd_selftest")
    init_db()
    book=Book(); monkeypatch.setattr(sheets,"open_book",lambda:book)
    entry=lambda u,t:f'<entry><title type="html">{t}</title><link href="https://www.google.com/url?url={quote(u)}&amp;ct=ga"/><published>{ago(5).isoformat()}</published></entry>'
    item=lambda n,d:f"<item><title>Looking for an SEO agency {n}</title><link>https://feed.example/{n}</link>{d}</item>"
    pub=lambda d:f"<pubDate>{d}</pubDate>"
    rfc="%a, %d %b %Y %H:%M:%S"
    gh=lambda n,s,**k:{"title":"Python Developer (Contract)","absolute_url":f"https://gh/{n}","location":{"name":"India"},"updated_at":ago(5).isoformat(),**({"first_published":ago(s).isoformat()} if s else {}),**k}
    pages={"alerts":'<feed xmlns="http://www.w3.org/2005/Atom">'+entry(linkedin(100),"Looking for a &lt;b&gt;staffing agency&lt;/b&gt;")+entry(linkedin(400,"old"),"Looking for an SEO agency")+entry("https://www.linkedin.com/posts/noid","Looking for an SEO agency")+"</feed>",
      "feed.example":"<rss version='2.0'><channel>"+item("fresh",pub(ago(60).strftime(rfc+" +0000")))+item("old",pub(ago(360).strftime(rfc+" +0000")))+item("naive",pub(ago(60).strftime("%Y-%m-%d %H:%M:%S")))+item("undated","")+item("future",pub(ago(-600).strftime(rfc+" +0000")))+"</channel></rss>",
      "greenhouse":json.dumps({"jobs":[gh("fresh",30),gh("old",90000),gh("no-first-published",None),gh("fulltime",30,title="Python Developer")]}),
      "ashby":json.dumps({"jobs":[{"title":"Data Engineer","employmentType":"Contract","publishedAt":ago(20).isoformat(),"jobUrl":"https://ashby/1","location":"Berlin"}]}),
      "algolia":json.dumps({"hits":[{"objectID":"1","created_at_i":int(ago(40).timestamp()),"author":"bob","comment_text":"We need a lead generation agency asap"},{"objectID":"2","created_at_i":int(ago(40).timestamp()),"author":"x","comment_text":"Nice article"}]})}
    class R:
        def __init__(s,t): s.content=t.encode(); s.text=t
        def json(s): return json.loads(s.text)
    import app.adapters as A
    fake=lambda url,*a,**k:R(next(v for k2,v in pages.items() if k2 in url))
    for m in ("rss","greenhouse","ashby","hackernews"): monkeypatch.setattr(getattr(A,m),"get",fake)
    yield book
    with psycopg.connect(LIVE,autocommit=True) as c: c.execute("DROP DATABASE IF EXISTS ssd_selftest WITH (FORCE)")
def test_age_limit_cannot_be_raised(): assert config.MAX_POST_AGE_SECONDS==300
def test_full_pipeline(world):
    s=worker.cycle()
    assert s["accepted"]==5 and s["errors"]==0 and s["sheet_rows_added"]==5
    with connect() as c: rows=c.execute("SELECT * FROM leads").fetchall()
    assert {r["timestamp_evidence"] for r in rows}=={"linkedin.post_id","rss.published","greenhouse.first_published","ashby.publishedAt","hackernews.created_at_i"}
    assert all(r["post_age_seconds_at_discovery"]<=300 for r in rows)
    tab=world.tabs[1]
    assert tab.title=="Auto LinkedIn Leads" and tab.rows[0]==sheets.HEADERS and len(tab.rows)==6
    assert world.tabs[0].rows==[["Name"],["keep me"]]
    assert sheets.verify()
def test_stale_and_untrusted_rejected(world):
    s=worker.cycle()
    assert s["stale"]==3            # LinkedIn 400s, RSS 360s, Greenhouse 25h
    assert s["untrusted_time"]==5   # no ID, naive, undated, future, no first_published
    with connect() as c: urls=" ".join(r["post_url"] for r in c.execute("SELECT post_url FROM leads").fetchall())
    assert not any(x in urls for x in ("old","naive","undated","future","noid","no-first"))
def test_duplicates_prevented(world):
    worker.cycle(); s=worker.cycle()
    assert s["accepted"]==0 and s["duplicate"]==5 and s["sheet_rows_added"]==0 and len(world.tabs[1].rows)==6
def test_sheet_retry_adds_no_duplicates(world):
    worker.cycle()
    with connect() as c: c.execute("UPDATE leads SET sheet_synced_at=NULL")   # crash after append, before marking
    assert sheets.sync()==0 and len(world.tabs[1].rows)==6
def test_sheet_failure_is_retried(world,monkeypatch):
    def down(): raise RuntimeError("down")
    ok=sheets.open_book; monkeypatch.setattr(sheets,"open_book",down)
    assert worker.cycle()["errors"]==1
    monkeypatch.setattr(sheets,"open_book",ok); assert sheets.sync()==5
def test_refuses_foreign_tab(world,monkeypatch):
    monkeypatch.setenv("GOOGLE_WORKSHEET","shivohamshiv")
    with pytest.raises(RuntimeError,match="refusing"): sheets.worksheet(world)
def test_empty_tab_with_real_gspread():
    import gspread
    from gspread.http_client import HTTPClient
    sent=[]
    class Client(HTTPClient):
        def __init__(self): pass
        def values_get(self,*a,**k): return {"range":"x","majorDimension":"ROWS"}
        def values_append(self,*a,**k): sent.append(a); return {}
    meta={"sheetId":1,"title":"Auto LinkedIn Leads","index":0,"gridProperties":{"rowCount":1000,"columnCount":14}}
    ws=gspread.Worksheet(None,meta,"id",Client())
    assert ws.get_all_values()==[[]]
    class One: worksheets=lambda self:[ws]
    assert sheets.worksheet(One())[1]==[sheets.HEADERS] and len(sent)==1
def test_backoff_after_429(monkeypatch):
    calls=[]
    class R:
        status_code=429
        def raise_for_status(self): raise RuntimeError("429")
    monkeypatch.setattr(common.requests,"get",lambda *a,**k:calls.append(1) or R())
    with pytest.raises(RuntimeError): common.get("https://busy.example/a")
    with pytest.raises(common.Paused): common.get("https://busy.example/b")
    assert len(calls)==1
@pytest.mark.parametrize("text,category,ok",[
 ("We're looking for a digital marketing agency","Digital marketing",True),("Seeking staff augmentation partner","Contract staffing",True),
 ("We are hiring contract Java developers","Contract developers",True),("Need an SEO agency","SEO",True),
 ("Looking for a recruitment partner","Recruitment",True),("Our digital marketing agency is looking for clients","Digital marketing",False),
 ("Nice weather today","Other",False)])
def test_classify(text,category,ok):
    c,_,_,q=classify(text,""); assert (c,q)==(category,ok)
@pytest.mark.parametrize("title,ok",[("Senior Engineer (Contract)",True),("Data Scientist, Contractor",True),
 ("Data Annotation Specialist, Contract",False),("Technical Sourcer | Engineering (Contract)",False),("Contracts Manager",False)])
def test_classify_jobs(title,ok): assert classify(title,"contract developer","job_board")[3]==ok

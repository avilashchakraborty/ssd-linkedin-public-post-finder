"""Receives leads from the Save Lead extension and writes them to our own tab in the Google Sheet."""
import hmac,json,os,re,sys,threading
from datetime import datetime,timezone
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from zoneinfo import ZoneInfo
import gspread
HEADERS=["ID","Captured At","Lead Type","Name","Headline","Company","Location","Post Age","Requirement","Post URL","Profile URL","Contact In Post","Founder","Founder Email","Founder Phone"]
TAB="SSD Post Finder Leads"
NONE="Not captured"
LOCK=threading.Lock()
def open_book(): return gspread.service_account(filename="/run/key.json").open_by_key(os.environ["SHEET_ID"])
def tab(book):
    ws=next((w for w in book.worksheets() if w.title==TAB),None) or book.add_worksheet(title=TAB,rows=1000,cols=len(HEADERS))
    values=ws.get_all_values()
    if not any(any(r) for r in values):
        ws.append_row(HEADERS,value_input_option="RAW"); ws.format("A1:O1",{"textFormat":{"bold":True}}); ws.freeze(rows=1)
        values=[HEADERS]
    elif values[0][:len(HEADERS)]!=HEADERS: raise RuntimeError(f"Tab '{TAB}' mein kisi aur ka data hai.")
    return ws,values
def lead_type(s):
    if re.search(r"(looking for|need|seeking|recommend|require|searching for)[^.!?]{0,60}(agency|agencies|vendor|firm)",s,re.I): return "Agency hiring"
    if re.search(r"partner|white.?label|collaborat",s,re.I): return "Partner needed"
    if re.search(r"hiring|vacancy|job opening|apply now",s,re.I): return "Company hiring"
    return "Check post"
def contact(s):
    email=re.search(r"[\w.+-]+@[\w-]+(\.[\w-]+)+",s); phone=re.search(r"\+\d[\d\s-]{8,15}\d|\b[6-9]\d{9}\b",s)
    return "; ".join(filter(None,[email and "Email "+email[0],phone and "Phone "+phone[0]])) or "None in post"
def post_age_label(age_seconds):
    m=re.match(r"https?://([a-z0-9-]+\.)*linkedin\.com/.*(?:activity|ugcPost|share)[-:](\d{19})(?!\d)",url,re.I)
    if not m: return NONE
    minutes=max(0,round((now.timestamp()-(int(m[2])>>22)/1000)/60))
    return f"{minutes}m" if minutes<60 else f"{round(minutes/60)}h" if minutes<2880 else f"{round(minutes/1440)}d"
def save(d):
    with LOCK:
        ws,values=tab(open_book())
        if d.get("test"): return {"ok":True}
        text=str(d.get("text") or "").strip()[:5000]; url=re.split(r"[?#]",str(d.get("url") or "").strip())[0]
        if not text: return {"ok":False,"error":"Post ka text khaali hai."}
        now=datetime.now(timezone.utc)
        age_seconds=post_age_seconds(url,now)
        if d.get("auto_scan"):
            if age_seconds is None:
                return {"ok":False,"rejected":"missing_trustworthy_timestamp"}
            if age_seconds < -30 or age_seconds > 300:
                return {"ok":False,"rejected":"outside_5_minute_window","age_seconds":age_seconds}
        rows=[r+[""]*15 for r in values[1:]]
        if any(r[9]==url if url else r[8]==text for r in rows): return {"ok":True,"duplicate":True}
        ws.insert_row([max([int(r[0]) for r in rows if r[0].isdigit()],default=0)+1,
          now.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y %H:%M IST"),lead_type(text),str(d.get("name") or "").strip() or NONE,
          NONE,NONE,NONE,post_age(url,now),text,url or NONE,NONE,contact(text),"","",""],2,value_input_option="RAW")
        return {"ok":True}
class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            size=int(self.headers.get("Content-Length") or 0)
            d=json.loads(self.rfile.read(size)) if 0<size<100_000 else {}
            ok=hmac.compare_digest(str(d.get("key") or "").encode(),os.environ["SAVE_KEY"].encode())
            reply=save(d) if ok else {"ok":False,"error":"Key galat hai."}
        except Exception as e:
            print("ERROR",type(e).__name__,e,flush=True); reply={"ok":False,"error":f"Sheet mein save nahi hua: {type(e).__name__} {e}"[:300]}
        body=json.dumps(reply).encode()
        self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(body)))
        self.end_headers(); self.wfile.write(body)
if __name__=="__main__": ThreadingHTTPServer(("0.0.0.0",8080),Handler).serve_forever()

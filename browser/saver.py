"""Receives manual and automatic rendered-post leads and appends them to Google Sheets."""
import hmac, json, os, re, threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit, urlunsplit
import gspread

HEADERS = ["ID","Captured At","Lead Type","Name","Headline","Company","Location","Post Age","Requirement","Post URL","Profile URL","Contact In Post","Founder","Founder Email","Founder Phone"]
TAB = "SSD Post Finder Leads"
NONE = "Not captured"
LOCK = threading.Lock()

def open_book():
    return gspread.service_account(filename="/run/key.json").open_by_key(os.environ["SHEET_ID"])

def tab(book):
    ws = next((w for w in book.worksheets() if w.title == TAB), None) or book.add_worksheet(title=TAB, rows=1000, cols=len(HEADERS))
    values = ws.get_all_values()
    if not any(any(r) for r in values):
        ws.append_row(HEADERS, value_input_option="RAW")
        ws.format("A1:O1", {"textFormat":{"bold":True}})
        ws.freeze(rows=1)
        values = [HEADERS]
    elif values[0][:len(HEADERS)] != HEADERS:
        raise RuntimeError(f"Tab '{TAB}' mein kisi aur ka data hai.")
    return ws, values

def canonical_url(url):
    p = urlsplit(url.strip())
    return urlunsplit((p.scheme, p.netloc, p.path.rstrip("/"), "", ""))

def post_age_seconds(url, now):
    # Best-effort timestamp estimate encoded in LinkedIn activity IDs; not an official LinkedIn timestamp.
    m = re.search(r"(?:activity|ugcPost|share)[-:](\d{19})(?!\d)", url, re.I)
    if not m:
        return None
    return int(now.timestamp() - ((int(m.group(1)) >> 22) / 1000))

def post_age_label(seconds):
    if seconds is None:
        return NONE
    seconds = max(0, seconds)
    if seconds < 3600:
        return f"{round(seconds / 60)}m"
    if seconds < 172800:
        return f"{round(seconds / 3600)}h"
    return f"{round(seconds / 86400)}d"

def lead_type(s):
    t = s.lower()
    staffing_terms = ("contract staffing", "staff augmentation", "it staffing", "contract developer",
                      "contract engineer", "resource augmentation", "manpower supplier", "staffing vendor")
    buying = re.search(r"\b(looking for|need|seeking|recommend|require|searching for|rfp|invite vendors)\b", t)
    hiring = re.search(r"\b(we are hiring|hiring for|hiring|vacancy|job opening|contract role|contract position)\b", t)
    if buying and any(term in t for term in staffing_terms):
        return "Contract staffing requirement"
    if buying and re.search(r"\b(agency|agencies|vendor|firm|partner)\b", t):
        return "Buying intent"
    if re.search(r"partner|white.?label|collaborat", t):
        return "Partner needed"
    if hiring and any(term in t for term in staffing_terms):
        return "Contract staffing hiring"
    if hiring:
        return "Company hiring"
    return "Check post"

def contact(s):
    email = re.search(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", s)
    phone = re.search(r"\+\d[\d\s-]{8,15}\d|\b[6-9]\d{9}\b", s)
    return "; ".join(filter(None, [email and "Email " + email[0], phone and "Phone " + phone[0]])) or "None in post"

def save(d):
    with LOCK:
        ws, values = tab(open_book())
        if d.get("test"):
            return {"ok": True}
        text = str(d.get("text") or "").strip()[:5000]
        url = canonical_url(str(d.get("url") or ""))
        if not text or not url or "linkedin.com" not in url.lower():
            return {"ok": False, "error": "LinkedIn post URL and text are required."}

        now = datetime.now(timezone.utc)
        age_seconds = post_age_seconds(url, now)
        kind = lead_type(text)

        # Auto-collected records fail closed: only keep a parseable LinkedIn post ID
        # whose embedded timestamp estimate is within the last five minutes.
        if d.get("auto_scan"):
            if age_seconds is None:
                return {"ok": False, "rejected": "missing_timestamp"}
            if age_seconds < -30 or age_seconds > 300:
                return {"ok": False, "rejected": "outside_5_minute_window", "age_seconds": age_seconds}
            if kind == "Check post":
                return {"ok": False, "rejected": "not_buying_intent_or_hiring"}

        rows = [r + [""] * (len(HEADERS) - len(r)) for r in values[1:]]
        if any(r[9] == url for r in rows):
            return {"ok": True, "duplicate": True}

        next_id = max([int(r[0]) for r in rows if r[0].isdigit()], default=0) + 1
        captured = now.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y %H:%M:%S IST")
        ws.insert_row([
            next_id, captured, kind, str(d.get("name") or "").strip() or NONE,
            str(d.get("headline") or "").strip() or NONE,
            str(d.get("company") or "").strip() or NONE,
            str(d.get("location") or "").strip() or NONE,
            post_age_label(age_seconds), text, url,
            NONE, contact(text), "", "", ""
        ], 2, value_input_option="RAW")
        return {"ok": True, "lead_type": kind, "age_seconds": age_seconds}

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
            d = json.loads(self.rfile.read(size)) if 0 < size < 100_000 else {}
            valid = hmac.compare_digest(str(d.get("key") or "").encode(), os.environ["SAVE_KEY"].encode())
            reply = save(d) if valid else {"ok": False, "error": "Invalid saver key."}
        except Exception as e:
            print("ERROR", type(e).__name__, e, flush=True)
            reply = {"ok": False, "error": f"Sheet save failed: {type(e).__name__} {e}"[:300]}
        body = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()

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
    try:
        p=urlsplit(url.strip())
        host=(p.hostname or "").lower()
        if p.scheme!="https" or (host!="linkedin.com" and not host.endswith(".linkedin.com")) or p.username or p.password:
            return ""
        if not p.path.startswith(("/posts/","/feed/update/")):
            return ""
        m=re.search(r"(?:activity|ugcPost|share)[-:](\d{19})(?!\d)",p.path,re.I)
        if m:
            kind=re.search(r"(activity|ugcPost|share)[-:]\d{19}",p.path,re.I).group(1).lower()
            return "https://www.linkedin.com/feed/update/urn:li:"+("ugcPost" if kind=="ugcpost" else kind)+":"+m[1]
        return urlunsplit(("https","www.linkedin.com",p.path.rstrip("/"),"",""))
    except ValueError:
        return ""

def verified_age(value,now):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})",value):
        return None
    try:
        d=datetime.fromisoformat(value.replace("Z","+00:00"))
        return (now-d).total_seconds()
    except (ValueError,OverflowError):
        return None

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

# Broad zero-cost intent rules. This deliberately recognises meaning patterns,
# not only exact phrases such as "contract staffing" or "looking for an agency".
HIRING_PATTERNS = [
    r"\bwe(?:'re| are) hiring\b", r"\bnow hiring\b", r"\bhiring for\b",
    r"\bjoin our team\b", r"\bjoin the team\b", r"\bopen positions?\b",
    r"\b(job|career) openings?\b", r"\b(vacancies|vacancy)\b",
    r"\bimmediate joiners?\b", r"\bapply now\b", r"\bwe are expanding our team\b",
    r"\blooking for (?:a |an )?(?:senior |junior |experienced )?(?:developer|engineer|designer|marketer|recruiter|consultant|manager|analyst|specialist)\b",
    r"\bseeking (?:a |an )?(?:developer|engineer|designer|marketer|recruiter|consultant|manager|analyst|specialist)\b",
]
BUYING_PATTERNS = [
    r"\blooking for\b", r"\bneed (?:help|support|a partner|an agency|a vendor|external|outside|additional)\b",
    r"\bseeking (?:a |an )?(?:agency|vendor|partner|provider|supplier|firm|team)\b",
    r"\brecommend (?:a |an )?(?:agency|vendor|partner|provider|supplier|firm)\b",
    r"\bany recommendations for\b", r"\bcan anyone recommend\b",
    r"\brequest for proposal\b", r"\brfp\b", r"\binvite vendors\b",
    r"\bvendor empanelment\b", r"\boutsourc(?:e|ing|ed)\b",
    r"\bexternal (?:team|resources|support|developers|engineers)\b",
    r"\bthird.party (?:team|provider|vendor|support)\b",
    r"\bservice provider\b", r"\bimplementation partner\b",
]
STAFFING_TERMS = [
    "contract staffing", "staff augmentation", "staff augmentation services",
    "it staffing", "contract developer", "contract engineer", "contract role",
    "contract position", "temporary staff", "temporary resource", "manpower",
    "resource augmentation", "additional resources", "technical resources",
    "engineering capacity", "development capacity", "project-based hiring",
    "dedicated developers", "dedicated team", "offshore developers",
    "nearshore developers", "on-demand talent", "flexible workforce",
    "staffing partner", "recruitment partner", "staffing vendor"
]
SERVICE_TERMS = [
    "agency", "agencies", "vendor", "supplier", "service provider", "partner",
    "digital marketing", "performance marketing", "seo", "google ads",
    "social media", "lead generation", "web development", "website",
    "software development", "app development", "it services", "outsourcing",
    "recruitment", "staffing", "consulting", "implementation"
]
EXPANSION_PATTERNS = [
    r"\b(scaling|scale up|ramping up|expanding|expansion)\b",
    r"\b(new project|multiple projects|upcoming projects|project pipeline)\b",
    r"\b(increase|increasing|growing) (?:our )?(?:workload|capacity|team|operations|delivery)\b",
    r"\b(cannot|can't|unable to) handle (?:the )?(?:workload|demand|projects|volume)\b",
    r"\b(need|require) (?:more|additional|extra) (?:capacity|resources|people|talent|hands)\b",
    r"\b(launching|launched) (?:a )?(?:new product|new service|new market)\b",
]
JOB_SEEKER_NEGATIVES = [
    r"\bopen to work\b", r"\blooking for (?:a )?job\b",
    r"\bseeking (?:a )?job\b", r"\blooking for new opportunities\b",
    r"\bplease refer me\b", r"\breferral needed\b"
]

def has_any(patterns, text):
    return any(re.search(p, text, re.I) for p in patterns)

def classify_intent(text):
    t = re.sub(r"\s+", " ", text or "").strip().lower()
    if not t:
        return None, 0.0
    if has_any(JOB_SEEKER_NEGATIVES, t) and not has_any([r"\bwe(?:'re| are) hiring\b", r"\bjoin our team\b"], t):
        return None, 0.0

    hiring = has_any(HIRING_PATTERNS, t)
    buying = has_any(BUYING_PATTERNS, t)
    staffing = any(term in t for term in STAFFING_TERMS)
    service = any(term in t for term in SERVICE_TERMS)
    expansion = has_any(EXPANSION_PATTERNS, t)

    if staffing and (buying or hiring):
        return ("Contract staffing – buying requirement" if buying else "Contract staffing – hiring"), 0.96
    if hiring:
        return "Company hiring", 0.93 if has_any(HIRING_PATTERNS[:8], t) else 0.82
    if buying and service:
        return "Buying intent – agency/vendor/service", 0.90
    if buying:
        return "Buying intent – external support", 0.78
    if expansion and staffing:
        return "Potential opportunity – staffing/capacity expansion", 0.76
    if expansion and service:
        return "Potential opportunity – business expansion", 0.70
    if expansion:
        return "Potential opportunity – expansion signal", 0.62
    if re.search(r"\b(partnership|strategic partner|white.label|collaboration|channel partner)\b", t):
        return "Partnership opportunity", 0.72
    return None, 0.0

def lead_type(s):
    kind, score = classify_intent(s)
    return kind or "Not a qualified lead", score

def contact(s):
    email = re.search(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", s)
    phone = re.search(r"\+\d[\d\s-]{8,15}\d|\b[6-9]\d{9}\b", s)
    return "; ".join(filter(None, [email and "Email " + email[0], phone and "Phone " + phone[0]])) or "None in post"

def save(d):
    if isinstance(d.get("scan_status"),dict):
        keys=("cards","candidates","unknownTime","stale","sent","saved","duplicates","rejected","errors")
        stats={k:d["scan_status"].get(k,0) for k in keys}
        stats={k:v if type(v) is int and 0<=v<=100000 else 0 for k,v in stats.items()}
        print("AUTO_SCAN_STATUS",json.dumps(stats),flush=True)
        return {"ok":True}
    with LOCK:
        if d.get("test"):
            tab(open_book())
            return {"ok": True}
        text = str(d.get("text") or "").strip()[:5000]
        url = canonical_url(str(d.get("url") or ""))
        if not text or not url:
            return {"ok": False, "error": "LinkedIn post URL and text are required."}

        now = datetime.now(timezone.utc)
        auto = d.get("auto_scan") is True
        age_seconds = verified_age(d.get("original_published_at"),now) if auto else post_age_seconds(url, now)
        kind, confidence = lead_type(text)

        if auto:
            if age_seconds is None:
                return {"ok": False, "rejected": "missing_timestamp"}
            if age_seconds < 0 or age_seconds > 300:
                return {"ok": False, "rejected": "outside_5_minute_window", "age_seconds": age_seconds}
            if kind == "Not a qualified lead":
                return {"ok": False, "rejected": "not_a_hiring_buying_or_opportunity_signal"}

        ws, values = tab(open_book())
        rows = [r + [""] * (len(HEADERS) - len(r)) for r in values[1:]]
        if any(canonical_url(r[9]) == url for r in rows):
            return {"ok": True, "duplicate": True}

        next_id = max([int(r[0]) for r in rows if r[0].isdigit()], default=0) + 1
        captured = now.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y %H:%M:%S IST")
        ws.insert_row([
            next_id, captured, f"{kind} ({confidence:.0%})", str(d.get("name") or "").strip() or NONE,
            str(d.get("headline") or "").strip() or NONE,
            str(d.get("company") or "").strip() or NONE,
            str(d.get("location") or "").strip() or NONE,
            (f"{age_seconds/60:.2f}m (post time)" if auto else ("~"+post_age_label(age_seconds) if age_seconds is not None else NONE)), text, url,
            NONE, contact(text), "", "", ""
        ], 2, value_input_option="RAW")
        return {"ok": True, "lead_type": kind, "confidence": confidence, "age_seconds": age_seconds}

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

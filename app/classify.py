import re
# First match wins, so the narrowest categories come first.
CATEGORIES=[
 ("Contract staffing",r"contract(?:-| )(?:staffing|recruitment|workforce|hiring|employees)|staff(?:ing)? augmentation|resource augmentation|\bit staffing|staffing (?:vendor|agency|partner|firm)|temp(?:orary)? staffing|manpower (?:supplier|supply)|third[ -]party payroll|workforce outsourcing"),
 ("Contract developers",r"(?:contract|contractor|freelance|temporary|c2c|corp[ -]to[ -]corp)\b[^.!?\n]{0,40}\b(?:developers?|engineers?|programmers?|designers?)|(?:developers?|engineers?|programmers?|designers?)\b[^.!?\n]{0,40}\b(?:contract|contractor|freelance|c2c)\b"),
 ("SEO",r"\bseo (?:agency|agencies|services?|company|expert|consultant|partner)"),
 ("Lead generation",r"lead[ -]gen(?:eration)? (?:agency|agencies|services?|company|partner|expert)"),
 ("Digital marketing",r"(?:marketing|google ads|ppc|social media|advertising) (?:agency|agencies|partner|firm)"),
 ("Recruitment",r"recruit(?:ment|ing) (?:agency|agencies|partner|firm|outsourcing)|talent acquisition partner|\brpo\b"),
]
BUY=r"\b(?:looking for|seeking|searching for|in need of|we need|need an?|requires?|recommend(?:ations)?|request for proposal|rfp|vendor empanelment|invit(?:e|ing) vendors)\b"
HIRE=r"\b(?:hiring|job opening|vacancy|apply now|join our team|open role)\b"
SELL=r"\b(?:looking for (?:work|clients|projects|a job|new opportunities|opportunities)|seeking work|we (?:offer|provide)|our services|available for hire|hire me|open to work)\b"
def classify(title, snippet, source_type="", employment_type=""):
    """Return category, intent, score, qualified."""
    text=f"{title or ''}. {snippet or ''}".lower()
    if source_type=="job_board":
        # Long job descriptions mention "contract" in passing: trust only the title and declared type.
        contract=re.search(r"\b(?:contract|contractor|freelance|temporary)\b",f"{title or ''} {employment_type}".lower())
        role=re.search(r"\b(?:developer|engineer|programmer|devops|designer|architect|data (?:scientist|analyst))s?\b",(title or "").lower())
        if contract and role: return "Contract developers","Hiring",80,True
        return "Other","Review",20,False
    category=next((name for name,p in CATEGORIES if re.search(p,text)),"Other")
    buy=re.search(BUY,text); hire=re.search(HIRE,text)
    if re.search(SELL,text): intent="Seller"
    elif buy: intent="Buying intent"
    elif hire: intent="Hiring"
    else: intent="Review"
    score=20+(40 if intent=="Buying intent" else 30 if intent=="Hiring" else 0)+(30 if category!="Other" else 0)
    score+=10 if re.search(r"\b(?:urgent|immediate|asap|rfp)\b",text) else 0
    if source_type=="authorized_linkedin" and category=="Other":
        if intent=="Hiring": category="General hiring"
        elif intent=="Buying intent" and re.search(r"\b(?:agency|agencies|vendor|supplier|service provider|outsourcing|website|web development|software development|marketing|external team|contract staff)\b",text): category="Business services"
    return category,intent,min(score,100),category!="Other" and intent in ("Buying intent","Hiring")

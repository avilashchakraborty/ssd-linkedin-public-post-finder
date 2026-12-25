import re
TERMS = {
 "Contract staffing": ["contract staffing","staff augmentation","staffing vendor","staffing agency","temporary staffing","contract workforce","manpower supplier","manpower supply","third party payroll","third-party payroll","contract recruitment","workforce outsourcing","rpo","resource augmentation","contract developers","it staffing","contract employees"],
 "Digital marketing": ["digital marketing agency","seo agency","seo services","google ads agency","social media agency","lead generation agency","performance marketing","marketing agency","ppc agency"],
 "Recruitment": ["recruitment agency","recruitment partner","recruitment outsourcing","hiring partner","talent acquisition partner"],
 "Website development": ["website development","web development agency","web design agency","app development"],
 "Corporate wellness": ["corporate wellness","employee wellness","workplace wellbeing","wellness provider"]
}
BUY = [r"\b(looking for|seeking|need|require|request for proposal|rfp|vendor empanelment|invite vendors)\b", r"\b(evaluating|searching for|in need of|want to engage|recommend a)\b"]
HIRE = [r"\b(we are hiring|now hiring|job opening|vacancy|apply now|join our team|hiring for|contract role|contract position)\b"]
def classify(title, snippet):
    t=f"{title or ''} {snippet or ''}".lower()
    cat=next((k for k,v in TERMS.items() if any(x in t for x in v)), "Other")
    buy=any(re.search(p,t) for p in BUY); hire=any(re.search(p,t) for p in HIRE)
    intent="Buying intent" if buy else ("Hiring" if hire else ("Potential opportunity" if cat!="Other" else "Review"))
    score=min(100,20+(35 if buy else 25 if hire else 0)+(20 if cat!="Other" else 0)+(10 if any(x in t for x in ["urgent","immediate","asap","rfp"]) else 0))
    return cat,intent,score

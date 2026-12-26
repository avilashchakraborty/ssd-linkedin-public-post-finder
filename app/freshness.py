from datetime import datetime, timezone

def validate(published_at, trusted, now=None, max_age_seconds=300):
    if not published_at or not trusted:
        return False,None,"missing_or_untrusted_publication_timestamp"
    if published_at.tzinfo is None or published_at.utcoffset() is None:
        return False,None,"timezone_missing"
    now=now or datetime.now(timezone.utc)
    seconds=(now-published_at.astimezone(timezone.utc)).total_seconds()
    if seconds < 0: return False,int(seconds),"future_timestamp"
    if seconds > min(300,max_age_seconds): return False,int(seconds),"too_old"
    return True,int(seconds),"fresh"

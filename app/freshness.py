from datetime import datetime, timezone
def validate(published_at, trusted, now=None, max_age_seconds=300):
    if not published_at or not trusted:
        return False,None,"missing_or_untrusted_publication_timestamp"
    if published_at.tzinfo is None:
        return False,None,"timezone_missing"
    now=now or datetime.now(timezone.utc)
    age=int((now-published_at.astimezone(timezone.utc)).total_seconds())
    if age < -60: return False,age,"future_timestamp"
    age=max(0,age)
    if age>max_age_seconds: return False,age,"older_than_five_minutes"
    return True,age,"fresh"

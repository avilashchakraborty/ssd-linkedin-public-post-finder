from datetime import datetime, timezone, timedelta
from app.strict_linkedin import canonical_post, original_time, parse_item
from app.freshness import validate
from app.classify import classify

NOW=datetime(2026,1,1,12,0,0,tzinfo=timezone.utc)
URL="https://www.linkedin.com/posts/example_activity-7350000000000000000-abcd/?tracking=1"

def test_url():
    expected="https://www.linkedin.com/feed/update/urn:li:activity:7350000000000000000/"
    assert canonical_post(URL)==expected
    assert canonical_post(expected)==expected
    assert canonical_post("https://linkedin.com.evil.test/posts/example_activity-7350000000000000000-abcd/") is None
    assert canonical_post("https://www.linkedin.com/jobs/view/123/") is None

def test_time():
    assert original_time("2026-01-01") is None
    assert original_time("2026-01-01T12:00:00") is None
    assert original_time("2026-01-01T12:00:00Z")==NOW
    assert validate(NOW-timedelta(seconds=300),True,NOW)[0]
    assert not validate(NOW-timedelta(seconds=300.001),True,NOW)[0]
    assert not validate(NOW+timedelta(milliseconds=1),True,NOW)[0]
    assert not validate(NOW,False,NOW)[0]

def test_feed():
    r=parse_item({"post_url":URL,"text":"We need a contract staffing vendor","original_published_at":"2026-01-01T12:00:00Z"})
    assert r["published_at_trusted"] and r["source_type"]=="authorized_linkedin"
    assert classify(r["title"],r["snippet"],r["source_type"])[3]
    missing=parse_item({"post_url":URL,"text":"We are hiring","updated_at":"2026-01-01T12:00:00Z"})
    assert not missing["published_at_trusted"]
    assert not validate(missing["published_at"],False,NOW)[0]
    assert classify("We are hiring software engineers","","authorized_linkedin")[3]
    assert not classify("Open to work, looking for a job","","authorized_linkedin")[3]

def test_estimates_are_not_trusted():
    from app.adapters.common import record
    r=record("Search","public_search","Hiring",URL,NOW,"linkedin.post_id")
    assert not r["published_at_trusted"]

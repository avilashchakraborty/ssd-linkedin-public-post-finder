import os
def csv_env(name):
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]
def flag(name, default):
    return os.getenv(name, default).strip().lower() == "true"
POLL_SECONDS = max(60, int(os.getenv("POLL_SECONDS", "60")))
# Hard ceiling: a lead may never be older than 300 seconds, whatever .env says.
MAX_POST_AGE_SECONDS = min(300, max(1, int(os.getenv("MAX_POST_AGE_SECONDS", "300"))))
ENABLE_SEARXNG = flag("ENABLE_SEARXNG", "false")
ENABLE_HACKERNEWS = flag("ENABLE_HACKERNEWS", "true")
REQUEST_TIMEOUT = max(5, int(os.getenv("REQUEST_TIMEOUT", "15")))
USER_AGENT = os.getenv("USER_AGENT", "SSDPublicPostFinder/2.0")
HEARTBEAT_FILE = "/tmp/worker-heartbeat"

LINKEDIN_ONLY = flag("LINKEDIN_ONLY", "true")
EXPORT_DIR = os.getenv("EXPORT_DIR", "/srv/exports")

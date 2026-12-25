import os
def csv_env(name):
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]
POLL_SECONDS = max(60, int(os.getenv("POLL_SECONDS", "60")))
MAX_POST_AGE_SECONDS = max(1, int(os.getenv("MAX_POST_AGE_SECONDS", "300")))
ENABLE_SEARXNG = os.getenv("ENABLE_SEARXNG", "true").lower() == "true"
REQUEST_TIMEOUT = max(5, int(os.getenv("REQUEST_TIMEOUT", "25")))
USER_AGENT = os.getenv("USER_AGENT", "SSDPublicPostFinder/1.0")

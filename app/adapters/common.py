import requests
from bs4 import BeautifulSoup
from app.config import REQUEST_TIMEOUT, USER_AGENT
def get(url, params=None, accept="application/json"):
    r=requests.get(url,params=params,timeout=REQUEST_TIMEOUT,headers={"User-Agent":USER_AGENT,"Accept":accept})
    r.raise_for_status()
    return r
def clean(s):
    return BeautifulSoup(s or "", "html.parser").get_text(" ",strip=True)

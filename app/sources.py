import os
from datetime import datetime, timezone
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; keyword-watch/1.0; +https://github.com/ArmandLenglet/keyword-watch)"}
TIMEOUT = 15
SEARXNG_URL = os.environ.get("SEARXNG_URL", "").rstrip("/")


def domain(url: str) -> str:
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def item(source, origin, title, url, author="", published=""):
    return {"source": source, "origin": origin or domain(url), "site": domain(url),
            "author": author or "", "title": (title or "").strip(), "url": url,
            "published": published or ""}


def ts(v):
    return datetime.fromtimestamp(v, tz=timezone.utc).isoformat(timespec="seconds")


def duckduckgo(kw):
    r = requests.post("https://html.duckduckgo.com/html/", data={"q": kw}, headers=HEADERS, timeout=TIMEOUT)
    soup = BeautifulSoup(r.text, "html.parser")
    for a in soup.select("a.result__a"):
        href = a.get("href", "")
        if "uddg=" in href:
            href = unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
        if href.startswith("http"):
            yield item("DuckDuckGo", domain(href), a.get_text(strip=True), href)


def searxng(kw):
    if not SEARXNG_URL:
        return
    r = requests.get(f"{SEARXNG_URL}/search", params={"q": kw, "format": "json"}, headers=HEADERS, timeout=TIMEOUT)
    for x in r.json().get("results", []):
        engines = ",".join(x.get("engines", []))
        yield item("SearXNG", domain(x["url"]), x.get("title"), x["url"], "", x.get("publishedDate") or engines)


def google_news(kw):
    f = feedparser.parse(f"https://news.google.com/rss/search?q={quote_plus(kw)}&hl=fr&gl=FR&ceid=FR:fr")
    for e in f.entries:
        yield item("Google News", e.get("source", {}).get("title"), e.title, e.link,
                   e.get("author", ""), e.get("published", ""))


def bing_news(kw):
    f = feedparser.parse(f"https://www.bing.com/news/search?q={quote_plus(kw)}&format=rss&setlang=fr")
    for e in f.entries:
        yield item("Bing News", domain(e.link), e.title, e.link, "", e.get("published", ""))


def reddit(kw):
    r = requests.get(f"https://www.reddit.com/search.json?q={quote_plus(kw)}&sort=new&limit=25",
                     headers=HEADERS, timeout=TIMEOUT)
    for p in r.json()["data"]["children"]:
        d = p["data"]
        yield item("Reddit", f"r/{d['subreddit']}", d["title"], "https://reddit.com" + d["permalink"],
                   d["author"], ts(d["created_utc"]))


def hackernews(kw):
    r = requests.get(f"https://hn.algolia.com/api/v1/search_by_date?query={quote_plus(kw)}&tags=story",
                     headers=HEADERS, timeout=TIMEOUT)
    for h in r.json().get("hits", []):
        link = h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}"
        yield item("Hacker News", domain(link), h.get("title"), link, h.get("author"), h.get("created_at"))


def mastodon(kw):
    tag = "".join(ch for ch in kw if ch.isalnum()).lower()
    if not tag:
        return
    r = requests.get(f"https://mastodon.social/api/v1/timelines/tag/{quote_plus(tag)}?limit=20",
                     headers=HEADERS, timeout=TIMEOUT)
    for t in r.json():
        text = BeautifulSoup(t["content"], "html.parser").get_text(" ", strip=True)[:160]
        yield item("Mastodon", "@" + t["account"]["acct"], text, t["url"], t["account"]["acct"], t["created_at"])


def wikipedia(kw):
    r = requests.get("https://fr.wikipedia.org/w/api.php", headers=HEADERS, timeout=TIMEOUT,
                     params={"action": "query", "list": "search", "srsearch": kw, "format": "json", "srlimit": 10})
    for s in r.json()["query"]["search"]:
        yield item("Wikipedia", "fr.wikipedia.org", s["title"],
                   "https://fr.wikipedia.org/wiki/" + quote_plus(s["title"].replace(" ", "_")),
                   "", s.get("timestamp"))


def stackoverflow(kw):
    r = requests.get("https://api.stackexchange.com/2.3/search/advanced", headers=HEADERS, timeout=TIMEOUT,
                     params={"q": kw, "site": "stackoverflow", "order": "desc", "sort": "creation", "pagesize": 15})
    for i in r.json().get("items", []):
        yield item("StackOverflow", "stackoverflow.com", i["title"], i["link"],
                   i.get("owner", {}).get("display_name"), ts(i["creation_date"]))


def github(kw):
    r = requests.get("https://api.github.com/search/issues", headers=HEADERS, timeout=TIMEOUT,
                     params={"q": kw, "sort": "created", "order": "desc", "per_page": 15})
    for i in r.json().get("items", []):
        repo = "/".join(i["repository_url"].split("/")[-2:])
        yield item("GitHub", repo, i["title"], i["html_url"], i["user"]["login"], i["created_at"])


SOURCES = [duckduckgo, searxng, google_news, bing_news, reddit, hackernews,
           mastodon, wikipedia, stackoverflow, github]

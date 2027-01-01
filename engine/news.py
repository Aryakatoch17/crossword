"""One calendar day of full-text news from The New Indian Express and its sister sites
Cinema Express and Indulge Express.

Why these: they publish one sitemap per calendar day, their robots.txt allows crawling
with no AI restriction, and every page carries headline, full text and publish time as
schema.org JSON-LD, so there is no HTML guesswork. No key needed.

An article is used only if its URL date and its datePublished both equal the day asked for.
"""
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / ".cache" / "news"  # git-ignored: the text isn't ours to republish
NIE, CINEMA, INDULGE = "https://www.newindianexpress.com", "https://www.cinemaexpress.com", "https://www.indulgexpress.com"

# Sections are read in turn, so the first ones matter most when a topic is crowded.
SECTIONS = {
    "sports": [NIE + "/sport/cricket/", NIE + "/sport/football/", NIE + "/sport/"],
    "entertainment": [CINEMA + "/hindi/", INDULGE + "/entertainment/celebs/", CINEMA + "/english/", NIE + "/entertainment/",
                      CINEMA + "/tamil/", INDULGE + "/entertainment/", CINEMA + "/"],
    "current_affairs": [NIE + "/india/", NIE + "/business/", NIE + "/world/", NIE + "/sci-tech/", INDULGE + "/gadgets/"],
    "other": [NIE + "/good-news/", NIE + "/lifestyle/", INDULGE + "/travel/", INDULGE + "/food/", INDULGE + "/msociety/",
              INDULGE + "/fashion/", INDULGE + "/", NIE + "/cities/"],
}
SKIP = re.compile(r"web-stories|/galleries/|/videos?/|photo|live-?(blog|updates)|horoscope|crossword|quiz|wrap-up", re.I)


class NewsError(RuntimeError):
    pass


def _get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "crossword-engine"}), timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except OSError as e:
            if isinstance(e, urllib.error.HTTPError) and e.code in (403, 404, 410) or i == 3:
                raise NewsError(f"{url}: {e}") from None
            time.sleep(2 * 2 ** i)


def queue(urls, day, topic):
    """That topic's URLs dated `day`, one section after another in turn."""
    stamp = date.fromisoformat(day).strftime("/%Y/%b/%d/").lower()
    left = [u for u in dict.fromkeys(urls) if stamp in u.lower() and not SKIP.search(u)]
    groups = []
    for prefix in SECTIONS[topic]:
        groups.append([u for u in left if u.startswith(prefix)])
        left = [u for u in left if not u.startswith(prefix)]
    return [g[i] for i in range(max(map(len, groups))) for g in groups if i < len(g)]


def parse(page, url, day, topic):
    """-> article dict, or None if it is the wrong day, too short or too long."""
    for block in re.findall(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", page, re.S):
        try:
            data = json.loads(block, strict=False)
        except ValueError:
            continue
        for o in data if isinstance(data, list) else [data]:
            if not isinstance(o, dict) or o.get("@type") != "NewsArticle":
                continue
            clean = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()
            title, body, when = clean(o.get("headline")), clean(o.get("articleBody")), str(o.get("datePublished"))[:10]
            if title and when == day and 110 <= len(body.split()) <= 1600:
                return {"topic": topic, "title": title, "body": body, "url": url, "published_date": when}
    return None


def fetch_day(day, per_topic=10, at_least=4):
    """-> list of articles: id, topic, title, body, url, published_date."""
    cached = CACHE / f"{day}-{per_topic}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    urls = []
    for site in (NIE, CINEMA, INDULGE):
        urls += [urllib.parse.quote(html.unescape(u), safe=":/%?=&") for u in re.findall(r"<loc>\s*([^<\s]+)", _get(f"{site}/sitemap/sitemap-daily-{day}.xml"))]

    def read(job):
        try:
            return parse(_get(job[0]), job[0], day, job[1])
        except NewsError:
            return None

    arts = []
    with ThreadPoolExecutor(4) as ex:  # four at a time is gentle on the sites
        for topic in SECTIONS:
            todo, got = queue(urls, day, topic), []
            while todo and len(got) < per_topic:
                batch, todo = todo[:per_topic - len(got)], todo[per_topic - len(got):]
                got += [a for a in ex.map(read, [(u, topic) for u in batch])
                        if a and a["title"] not in {x["title"] for x in got + arts}]
            if len(got) < at_least:
                raise NewsError(f"only {len(got)} usable {topic} articles on {day}")
            arts += got
    for i, a in enumerate(arts, 1):
        a["id"] = i
    CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(arts, ensure_ascii=False), encoding="utf-8")
    return arts

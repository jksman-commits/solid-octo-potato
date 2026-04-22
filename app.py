import html
import os
import re
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from threading import Lock

import feedparser
import requests
from flask import Flask, jsonify, render_template

app = Flask(__name__)

SOURCES = [
    {
        "name": "BBC News",
        "slug": "bbc",
        "url": os.environ.get("BBC_FEED", "https://feeds.bbci.co.uk/news/rss.xml"),
        "site": "https://www.bbc.co.uk/news",
    },
    {
        "name": "Financial Times",
        "slug": "ft",
        "url": os.environ.get("FT_FEED", "https://www.ft.com/rss/home"),
        "site": "https://www.ft.com",
    },
    {
        "name": "The Times",
        "slug": "times",
        "url": os.environ.get(
            "TIMES_FEED",
            "https://www.thetimes.com/au/rss",
        ),
        "site": "https://www.thetimes.com",
    },
]

MAX_ITEMS = int(os.environ.get("MAX_ITEMS_PER_SOURCE", "10"))
CACHE_TTL = int(os.environ.get("CACHE_TTL_SECONDS", "300"))
REQUEST_TIMEOUT = int(os.environ.get("FEED_TIMEOUT_SECONDS", "10"))
USER_AGENT = os.environ.get(
    "FEED_USER_AGENT",
    "Mozilla/5.0 (compatible; NewsSummaryBot/1.0; +https://example.com)",
)

_cache: dict = {"fetched_at": 0.0, "sources": []}
_cache_lock = Lock()


@dataclass
class Article:
    title: str
    link: str
    summary: str
    published: str
    published_iso: str | None


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _shorten(text: str, max_chars: int = 280) -> str:
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars].rsplit(" ", 1)[0]
    return cut.rstrip(",.;:") + "…"


def _parse_date(entry) -> tuple[str, str | None]:
    candidate = (
        entry.get("published")
        or entry.get("updated")
        or entry.get("pubDate")
    )
    if not candidate:
        return "", None
    try:
        dt = parsedate_to_datetime(candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%d %b %Y, %H:%M %Z"), dt.isoformat()
    except (TypeError, ValueError):
        return candidate, None


def _fetch_feed(url: str) -> feedparser.FeedParserDict:
    response = requests.get(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return feedparser.parse(response.content)


def _load_source(source: dict) -> dict:
    result = {
        "name": source["name"],
        "slug": source["slug"],
        "site": source["site"],
        "url": source["url"],
        "articles": [],
        "error": None,
    }
    try:
        parsed = _fetch_feed(source["url"])
    except requests.RequestException as exc:
        result["error"] = f"Could not reach feed: {exc}"
        return result

    if parsed.bozo and not parsed.entries:
        result["error"] = f"Feed could not be parsed: {parsed.bozo_exception}"
        return result

    articles = []
    for entry in parsed.entries[:MAX_ITEMS]:
        summary = _shorten(_strip_html(entry.get("summary") or entry.get("description") or ""))
        published, published_iso = _parse_date(entry)
        articles.append(
            asdict(
                Article(
                    title=_strip_html(entry.get("title", "Untitled")),
                    link=entry.get("link", source["site"]),
                    summary=summary,
                    published=published,
                    published_iso=published_iso,
                )
            )
        )
    result["articles"] = articles
    return result


def get_news(force_refresh: bool = False) -> dict:
    now = time.time()
    with _cache_lock:
        if (
            not force_refresh
            and _cache["sources"]
            and (now - _cache["fetched_at"]) < CACHE_TTL
        ):
            return {
                "fetched_at": _cache["fetched_at"],
                "sources": _cache["sources"],
                "cached": True,
            }

    sources = [_load_source(src) for src in SOURCES]

    with _cache_lock:
        _cache["fetched_at"] = now
        _cache["sources"] = sources

    return {"fetched_at": now, "sources": sources, "cached": False}


@app.route("/")
def index():
    data = get_news()
    fetched_dt = datetime.fromtimestamp(data["fetched_at"], tz=timezone.utc)
    return render_template(
        "index.html",
        sources=data["sources"],
        fetched_at=fetched_dt.strftime("%d %b %Y, %H:%M UTC"),
        cached=data["cached"],
    )


@app.route("/api/news")
def api_news():
    return jsonify(get_news())


@app.route("/api/refresh", methods=["POST"])
def api_refresh():
    return jsonify(get_news(force_refresh=True))


@app.route("/healthz")
def healthz():
    return {"status": "ok"}, 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), debug=False)

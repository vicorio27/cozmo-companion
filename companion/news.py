"""IT / technology news fetcher for Cozmo's news mode.

Stdlib only (urllib + ElementTree): reads public RSS/Atom feeds from the PC's
internet connection, merges and deduplicates the top headlines, and formats a
short spoken briefing. Results are cached in memory for a few minutes so
asking twice does not hammer the feeds (and a stale cache still works if the
network drops later).
"""
from __future__ import annotations

import html
import logging
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple

log = logging.getLogger("companion.news")

USER_AGENT = "CozmoCompanion/1.0 (+https://github.com/vicorio27/cozmo-companion)"
CACHE_TTL = 600.0
MAX_BYTES = 700_000

DEFAULT_FEEDS: Dict[str, List[Tuple[str, str]]] = {
    "es": [
        (
            "Google Noticias Tecnología",
            "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=es&gl=ES&ceid=ES:es",
        ),
        ("Xataka", "https://www.xataka.com/index.xml"),
        ("Hipertextual", "https://hipertextual.com/feed"),
        (
            "El País Tecnología",
            "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/tecnologia/portada",
        ),
    ],
    "en": [
        (
            "Google News Technology",
            "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-US&gl=US&ceid=US:en",
        ),
        ("Hacker News", "https://news.ycombinator.com/rss"),
        ("The Verge", "https://www.theverge.com/rss/index.xml"),
        ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/technology-lab"),
    ],
}

_CACHE: Dict[str, Tuple[float, List[dict]]] = {}


def _local(tag: object) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1].lower()


def _clean(text: Optional[str]) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _norm_title(title: str) -> str:
    raw = unicodedata.normalize("NFKD", (title or "").lower())
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", raw).strip()


def _child_text(el: ET.Element, name: str) -> str:
    for child in el:
        if _local(child.tag) == name:
            return _clean(child.text)
    return ""


def _atom_link(el: ET.Element) -> str:
    fallback = ""
    for child in el:
        if _local(child.tag) != "link":
            continue
        href = (child.attrib.get("href") or "").strip()
        rel = (child.attrib.get("rel") or "alternate").lower()
        if href and rel == "alternate":
            return href
        if href and not fallback:
            fallback = href
        if not href and child.text:
            return _clean(child.text)
    return fallback


def parse_feed_xml(data: bytes | str, feed_name: str, limit: int = 12) -> List[dict]:
    """Parse RSS 2.0 or Atom XML bytes into normalized item dicts."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return []
    items: List[dict] = []
    for el in root.iter():
        tag = _local(el.tag)
        if tag == "item":
            title = _child_text(el, "title")
            link = _child_text(el, "link")
            source = _child_text(el, "source") or feed_name
            published = _child_text(el, "pubdate") or _child_text(el, "date")
        elif tag == "entry":
            title = _child_text(el, "title")
            link = _atom_link(el)
            source = feed_name
            published = _child_text(el, "updated") or _child_text(el, "published")
        else:
            continue
        if not title:
            continue
        # Google News appends " - Source" to the title; avoid duplicating it.
        if source and title.endswith(f" - {source}"):
            title = title[: -len(f" - {source}")].strip()
        if not title:
            continue
        items.append({
            "title": title[:240],
            "source": source[:80],
            "link": link,
            "published": published,
        })
        if len(items) >= limit:
            break
    return items


def _resolve_feeds(lang: str, feeds_override: Optional[str]) -> List[Tuple[str, str]]:
    code = "en" if str(lang).lower().startswith("en") else "es"
    raw = (feeds_override if feeds_override is not None else os.environ.get("COZMO_NEWS_FEEDS", "")).strip()
    if not raw:
        return list(DEFAULT_FEEDS[code])
    feeds: List[Tuple[str, str]] = []
    for idx, part in enumerate(raw.split(","), 1):
        part = part.strip()
        if not part:
            continue
        if "|" in part:
            name, url = part.split("|", 1)
            name, url = name.strip(), url.strip()
        else:
            url = part
            name = urllib.parse.urlparse(url).netloc or f"Feed {idx}"
        if url.startswith(("http://", "https://")):
            feeds.append((name or f"Feed {idx}", url))
    return feeds or list(DEFAULT_FEEDS[code])


def _fetch_one(name: str, url: str, timeout: float) -> List[dict]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(MAX_BYTES)
    return parse_feed_xml(raw, name)


def fetch_it_news(
    lang: str = "es",
    feeds_override: Optional[str] = None,
    count: int = 5,
    timeout: float = 8.0,
    ttl: float = CACHE_TTL,
) -> List[dict]:
    """Fetch and merge the top IT news headlines for the given language.

    Feeds are fetched in parallel; headlines are interleaved across feeds
    (first from feed 1, first from feed 2, ...) and deduplicated by title.
    Returns up to ``count`` items, or the stale cache / [] if every feed fails.
    """
    code = "en" if str(lang).lower().startswith("en") else "es"
    feeds = _resolve_feeds(code, feeds_override)
    cache_key = f"{code}|{count}|" + ";".join(f"{n}={u}" for n, u in feeds)
    now = time.time()
    cached = _CACHE.get(cache_key)
    if cached and now - cached[0] < ttl:
        return [dict(it) for it in cached[1]]

    results: Dict[int, List[dict]] = {}
    if feeds:
        with ThreadPoolExecutor(max_workers=min(6, len(feeds))) as pool:
            futures = {
                pool.submit(_fetch_one, name, url, timeout): idx
                for idx, (name, url) in enumerate(feeds)
            }
            for fut in as_completed(futures):
                idx = futures[fut]
                try:
                    results[idx] = fut.result()
                except Exception as e:  # noqa: BLE001
                    log.warning("News feed failed (%s): %s", feeds[idx][0], e)
                    results[idx] = []

    merged: List[dict] = []
    seen = set()
    max_len = max((len(v) for v in results.values()), default=0)
    for round_idx in range(max_len):
        for idx in range(len(feeds)):
            items = results.get(idx) or []
            if round_idx >= len(items):
                continue
            item = dict(items[round_idx])
            key = _norm_title(item.get("title") or "")
            if not key or key in seen:
                continue
            seen.add(key)
            merged.append(item)
            if len(merged) >= max(1, int(count)):
                break
        if len(merged) >= max(1, int(count)):
            break

    if merged:
        _CACHE[cache_key] = (now, [dict(it) for it in merged])
        return merged
    if cached:
        return [dict(it) for it in cached[1]]
    return []


def format_news_briefing(items: List[dict], lang: str = "es", acid: bool = False) -> str:
    """Format fetched headlines as a short spoken/chat briefing."""
    es = not str(lang).lower().startswith("en")
    if es:
        intro = (
            "📰 Noticias IT de ahora mismo, para que no te pille el siglo XXI, cabrón:"
            if acid else
            "📰 Esto es lo más importante del mundo IT ahora mismo:"
        )
        outro = (
            "Ahí lo tienes. Ahora cierra un rato el portátil y haz algo útil, campeón."
            if acid else
            "¿Quieres que te cuente más de alguna?"
        )
    else:
        intro = (
            "📰 Here's the IT news that actually matters, so you don't get left behind, bastard:"
            if acid else
            "📰 Here's what matters most in the IT world right now:"
        )
        outro = (
            "There you go. Now go touch some grass for a bit, champ."
            if acid else
            "Want me to dig deeper into any of these?"
        )
    lines = [intro]
    for idx, item in enumerate(items, 1):
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        source = str(item.get("source") or "").strip()
        line = f"{idx}. {title}"
        if source and source.lower() not in title.lower():
            line += f" ({source})"
        lines.append(line + ".")
    lines.append(outro)
    return "\n".join(lines)

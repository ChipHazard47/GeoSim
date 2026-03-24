"""
Data Ingestion Layer — Enhanced
- Async RSS fetching (aiohttp, 5s timeout per feed, never blocks)
- RoBERTa sentiment (falls back to keyword if model unavailable)
- Source credibility weights + recency decay (articles > 72h dropped)
- Title deduplication (fuzzy match > 75% = same story, keep best source)
- FRED economic indicators (yield curve, VIX, jobless claims, fed funds)
- SEC Form 4 insider trade RSS (free, no key needed)
- Reddit WSB ticker mentions (public JSON API, no auth)
- Fixed: BBC no longer duplicated in both politics AND conflicts
"""

import asyncio
import threading
import logging
import re
import math
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from difflib import SequenceMatcher

import requests
import feedparser

from ...utils.sentiment import (
    score as sentiment_score,
    score_batch,
    preload as preload_sentiment,
)

logger = logging.getLogger("geosim.ingestion")

# ── RSS Feed catalog ──────────────────────────────────────────────────────────
# Each entry: (url, display_name, source_credibility_weight 0-1)
NEWS_FEEDS = {
    "politics": [
        ("https://feeds.bbci.co.uk/news/world/rss.xml", "BBC News", 0.90),
        ("https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "NYT World", 0.85),
        ("https://www.aljazeera.com/xml/rss/all.xml", "Al Jazeera", 0.80),
        ("https://feeds.reuters.com/reuters/worldNews", "Reuters World", 1.00),
    ],
    "conflicts": [
        (
            "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml",
            "Defense News",
            0.85,
        ),
        ("https://theintercept.com/feed/?rss", "The Intercept", 0.70),
        ("https://feeds.reuters.com/reuters/worldNews", "Reuters World", 1.00),
    ],
    "economics": [
        ("https://feeds.bbci.co.uk/news/business/rss.xml", "BBC Business", 0.88),
        ("https://feeds.reuters.com/reuters/businessNews", "Reuters Biz", 1.00),
        (
            "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml",
            "NYT Economy",
            0.85,
        ),
    ],
    "technology": [
        ("https://feeds.feedburner.com/TechCrunch", "TechCrunch", 0.75),
        ("https://www.wired.com/feed/rss", "Wired", 0.78),
        ("https://feeds.arstechnica.com/arstechnica/index", "Ars Technica", 0.80),
    ],
    "social": [
        ("https://www.reddit.com/r/worldnews/.rss", "Reddit/worldnews", 0.50),
        ("https://www.reddit.com/r/geopolitics/.rss", "Reddit/geopolitics", 0.55),
        ("https://www.reddit.com/r/economics/.rss", "Reddit/economics", 0.52),
    ],
}

CRYPTO_COINS = ["bitcoin", "ethereum", "solana", "ripple", "cardano"]

MARKET_TICKERS = {
    "equities": ["SPY", "QQQ", "EWJ", "EWZ", "FXI", "EWG", "EWU", "EWA"],
    "commodities": ["GC=F", "CL=F", "SI=F", "NG=F"],
    "fx": ["EURUSD=X", "GBPUSD=X", "JPYUSD=X", "CNYUSD=X", "RUBUSD=X"],
}

COUNTRY_MENTIONS = {
    "united states": "US",
    "america": "US",
    "usa": "US",
    "china": "CN",
    "chinese": "CN",
    "russia": "RU",
    "russian": "RU",
    "ukraine": "UA",
    "ukrainian": "UA",
    "germany": "DE",
    "german": "DE",
    "france": "FR",
    "french": "FR",
    "united kingdom": "GB",
    "british": "GB",
    "uk": "GB",
    "india": "IN",
    "indian": "IN",
    "japan": "JP",
    "japanese": "JP",
    "brazil": "BR",
    "brazilian": "BR",
    "israel": "IL",
    "israeli": "IL",
    "iran": "IR",
    "iranian": "IR",
    "north korea": "KP",
    "south korea": "KR",
    "korean": "KR",
    "turkey": "TR",
    "turkish": "TR",
    "saudi arabia": "SA",
    "saudi": "SA",
    "pakistan": "PK",
    "taiwan": "TW",
    "venezuela": "VE",
    "mexico": "MX",
    "mexican": "MX",
    "canada": "CA",
    "canadian": "CA",
    "australia": "AU",
    "australian": "AU",
    "poland": "PL",
    "polish": "PL",
    "hungary": "HU",
    "belarus": "BY",
    "syria": "SY",
    "syrian": "SY",
    "ethiopia": "ET",
    "sudan": "SD",
    "myanmar": "MM",
    "afghanistan": "AF",
    "nigeria": "NG",
    "nigerian": "NG",
    "egypt": "EG",
    "egyptian": "EG",
    "south africa": "ZA",
    "argentina": "AR",
    "italy": "IT",
    "italian": "IT",
    "spain": "ES",
    "spanish": "ES",
    "iraq": "IQ",
    "iraqi": "IQ",
    "libya": "LY",
    "libyan": "LY",
    "yemen": "YE",
    "yemeni": "YE",
}

# ── Shared state ──────────────────────────────────────────────────────────────
_lock = threading.Lock()
_state: Dict[str, Any] = {
    "news": [],
    "market": {},
    "crypto": {},
    "sentiment_map": {},
    "trends": [],
    "macro_indicators": {},
    "insider_trades": {},
    "reddit_mentions": {},
    "last_updated": None,
    "ingestion_errors": [],
}


def get_state() -> Dict[str, Any]:
    with _lock:
        return dict(_state)


def _update(key: str, value: Any):
    with _lock:
        _state[key] = value
        _state["last_updated"] = datetime.now(timezone.utc).isoformat()


# ── Date parsing + recency ────────────────────────────────────────────────────


def _parse_date(s: str) -> Optional[datetime]:
    import email.utils

    try:
        t = email.utils.parsedate_to_datetime(s)
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def _recency_score(published: str) -> float:
    """Exponential decay half-life 6 hours. Returns 0 if article > 72h old."""
    dt = _parse_date(published)
    if dt is None:
        return 0.3
    age_h = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
    if age_h > 72:
        return 0.0
    return round(math.exp(-0.1155 * age_h), 3)


def _title_sim(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _deduplicate(articles: List[Dict]) -> List[Dict]:
    """Remove near-duplicate stories (title sim > 0.75). Keep highest source_weight."""
    kept: List[Dict] = []
    for art in articles:
        dup_idx = None
        for i, ex in enumerate(kept):
            if _title_sim(art["title"], ex["title"]) > 0.75:
                dup_idx = i
                break
        if dup_idx is None:
            kept.append(art)
        elif art.get("source_weight", 0) > kept[dup_idx].get("source_weight", 0):
            kept[dup_idx] = art
    return kept


def _extract_countries(text: str) -> List[str]:
    t = text.lower()
    return list({code for name, code in COUNTRY_MENTIONS.items() if name in t})


# ── Async RSS fetch ───────────────────────────────────────────────────────────


async def _fetch_one(
    session, url: str, name: str, weight: float, category: str, timeout: int = 5
) -> List[Dict]:
    import aiohttp

    out = []
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as r:
            text = await r.text(errors="replace")
        feed = feedparser.parse(text)
        now = datetime.now(timezone.utc).isoformat()
        for entry in feed.entries[:10]:
            title = getattr(entry, "title", "").strip()
            summary = getattr(
                entry, "summary", getattr(entry, "description", "")
            ).strip()
            pub = getattr(entry, "published", now)
            rec = _recency_score(pub)
            if rec == 0.0:
                continue
            full = f"{title} {summary}"
            out.append(
                {
                    "title": title[:250],
                    "summary": summary[:500],
                    "source": name,
                    "source_weight": weight,
                    "category": category,
                    "countries": _extract_countries(full),
                    "published": pub,
                    "recency": rec,
                    "sentiment": 0.0,
                    "url": getattr(entry, "link", ""),
                    "_raw": full,
                }
            )
    except Exception as e:
        logger.debug(f"Feed {name}: {e}")
    return out


async def _fetch_all_async() -> List[Dict]:
    import aiohttp

    tasks = []
    async with aiohttp.ClientSession(
        headers={"User-Agent": "GeoSim/1.0 geopolitical-research"}
    ) as session:
        for cat, feeds in NEWS_FEEDS.items():
            for url, name, weight in feeds:
                tasks.append(_fetch_one(session, url, name, weight, cat))
        results = await asyncio.gather(*tasks, return_exceptions=True)
    out = []
    for r in results:
        if isinstance(r, list):
            out.extend(r)
    return out


def _fetch_news() -> List[Dict]:
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        raw = loop.run_until_complete(_fetch_all_async())
        loop.close()
    except Exception as e:
        logger.error(f"Async fetch failed: {e}")
        raw = []

    if not raw:
        return []

    # Batch RoBERTa sentiment scoring
    texts = [a["_raw"] for a in raw]
    scores = score_batch(texts)
    for art, s in zip(raw, scores):
        art["sentiment"] = s
        del art["_raw"]

    deduped = _deduplicate(raw)
    for a in deduped:
        a["relevance"] = a["recency"] * a["source_weight"] * (0.3 + abs(a["sentiment"]))
    deduped.sort(key=lambda x: x["relevance"], reverse=True)
    logger.info(f"News: {len(raw)} raw → {len(deduped)} after dedup")
    return deduped[:200]


# ── Market ────────────────────────────────────────────────────────────────────


def _fetch_market() -> Dict:
    market: Dict = {}
    try:
        import yfinance as yf

        tickers = [t for tl in MARKET_TICKERS.values() for t in tl]
        data = yf.download(
            tickers=tickers,
            period="2d",
            interval="1d",
            progress=False,
            auto_adjust=True,
        )
        if data.empty:
            return market
        close = data.get("Close", data)
        if hasattr(close, "columns"):
            for t in tickers:
                try:
                    s = close[t].dropna()
                    if len(s) >= 2:
                        p, prev = float(s.iloc[-1]), float(s.iloc[-2])
                        market[t] = {
                            "price": round(p, 4),
                            "change_pct": round((p - prev) / prev * 100, 2)
                            if prev
                            else 0,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                except Exception:
                    pass
    except Exception as e:
        logger.warning(f"Market: {e}")
    return market


def _fetch_crypto() -> Dict:
    crypto: Dict = {}
    try:
        ids = ",".join(CRYPTO_COINS)
        resp = requests.get(
            f"https://api.coingecko.com/api/v3/simple/price"
            f"?ids={ids}&vs_currencies=usd&include_24hr_change=true",
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            for coin in CRYPTO_COINS:
                if coin in data:
                    crypto[coin] = {
                        "price": data[coin].get("usd", 0),
                        "change_24h": data[coin].get("usd_24h_change", 0),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
    except Exception as e:
        logger.warning(f"Crypto: {e}")
    return crypto


# ── FRED macro indicators ─────────────────────────────────────────────────────


def _fetch_fred() -> Dict:
    indicators: Dict = {}

    for label, sid in [
        ("yield_curve_spread", "T10Y2Y"),
        ("jobless_claims", "ICSA"),
        ("fed_funds_rate", "FEDFUNDS"),
    ]:
        try:
            resp = requests.get(
                f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=10
            )
            if resp.status_code == 200:
                lines = [
                    l
                    for l in resp.text.strip().split("\n")
                    if l
                    and not l.startswith("DATE")
                    and "." != l.split(",")[-1].strip()
                ]
                if lines:
                    parts = lines[-1].split(",")
                    if len(parts) == 2 and parts[1].strip() not in (".", ""):
                        try:
                            indicators[label] = {
                                "value": float(parts[1].strip()),
                                "date": parts[0].strip(),
                            }
                        except ValueError:
                            pass
        except Exception as e:
            logger.debug(f"FRED {sid}: {e}")

    # VIX via yfinance
    try:
        import yfinance as yf

        vix = yf.download(
            "^VIX", period="2d", interval="1d", progress=False, auto_adjust=True
        )
        if not vix.empty:
            v = float(vix["Close"].dropna().iloc[-1])
            indicators["vix"] = {
                "value": round(v, 2),
                "signal": "FEAR" if v > 30 else ("ELEVATED" if v > 20 else "CALM"),
            }
    except Exception as e:
        logger.debug(f"VIX: {e}")

    if "yield_curve_spread" in indicators:
        sp = indicators["yield_curve_spread"]["value"]
        indicators["yield_curve_spread"]["signal"] = (
            "INVERTED_RECESSION_SIGNAL"
            if sp < 0
            else ("FLAT" if sp < 0.5 else "NORMAL")
        )

    return indicators


# ── SEC insider trades ────────────────────────────────────────────────────────


def _fetch_insider_trades() -> Dict:
    try:
        from .stock_ingestion import COMPANY_NAMES
    except Exception:
        return {}

    reverse: Dict[str, str] = {}
    for ticker, name in COMPANY_NAMES.items():
        key = name.lower().split()[0]
        reverse[key] = ticker

    trades: Dict[str, List] = {}
    try:
        resp = requests.get(
            "https://www.sec.gov/cgi-bin/browse-edgar"
            "?action=getcurrent&type=4&dateb=&owner=include&count=40"
            "&search_text=&output=atom",
            timeout=10,
            headers={"User-Agent": "GeoSim/1.0 research-bot"},
        )
        if resp.status_code != 200:
            return {}

        feed = feedparser.parse(resp.text)
        for entry in feed.entries[:40]:
            title = getattr(entry, "title", "").lower()
            pub = getattr(entry, "published", "")
            matched = next((t for k, t in reverse.items() if k in title), None)
            if not matched:
                continue
            is_buy = any(w in title for w in ["acquisition", "purchase"])
            is_sell = any(w in title for w in ["disposition", "sale"])
            t_type = "BUY" if is_buy else ("SELL" if is_sell else None)
            if not t_type:
                continue
            trades.setdefault(matched, []).append(
                {
                    "type": t_type,
                    "date": pub,
                    "summary": getattr(entry, "title", "")[:150],
                }
            )
    except Exception as e:
        logger.debug(f"SEC: {e}")

    return trades


# ── Reddit WSB mentions ───────────────────────────────────────────────────────


def _fetch_reddit_mentions() -> Dict:
    try:
        from .stock_ingestion import STOCK_UNIVERSE

        ticker_set = set(STOCK_UNIVERSE)
    except Exception:
        return {}

    mentions: Dict[str, Dict] = {}
    try:
        resp = requests.get(
            "https://www.reddit.com/r/wallstreetbets/hot.json?limit=50",
            headers={"User-Agent": "GeoSim/1.0 research-bot"},
            timeout=8,
        )
        if resp.status_code != 200:
            return {}

        for post in resp.json().get("data", {}).get("children", []):
            d = post.get("data", {})
            text = f"{d.get('title', '')} {d.get('selftext', '')}"
            ur = d.get("upvote_ratio", 0.5)
            sv = d.get("score", 0)
            ps = sentiment_score(d.get("title", ""))
            found = set(re.findall(r"\b([A-Z]{1,5})\b", text)) & ticker_set
            for ticker in found:
                m = mentions.setdefault(
                    ticker, {"mentions": 0, "sentiment_sum": 0.0, "upvote_score": 0}
                )
                m["mentions"] += 1
                m["sentiment_sum"] += ps
                m["upvote_score"] += int(sv * ur)

        for m in mentions.values():
            m["avg_sentiment"] = round(m["sentiment_sum"] / m["mentions"], 3)
            del m["sentiment_sum"]

    except Exception as e:
        logger.debug(f"WSB: {e}")

    return mentions


# ── Sentiment map + trends ────────────────────────────────────────────────────


def _build_sentiment_map(articles: List[Dict]) -> Dict[str, float]:
    scores: Dict[str, List[float]] = {}
    for a in articles:
        w = a.get("source_weight", 0.7) * a.get("recency", 0.5)
        for c in a.get("countries", []):
            scores.setdefault(c, []).append(a["sentiment"] * w)
    return {c: round(sum(v) / len(v), 3) for c, v in scores.items()}


def _extract_trends(articles: List[Dict]) -> List[Dict]:
    from collections import Counter

    stop = {
        "the",
        "a",
        "an",
        "and",
        "or",
        "but",
        "in",
        "on",
        "at",
        "to",
        "for",
        "of",
        "with",
        "by",
        "from",
        "as",
        "is",
        "was",
        "are",
        "were",
        "be",
        "been",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "could",
        "should",
        "may",
        "might",
        "shall",
        "can",
        "its",
        "it",
        "this",
        "that",
        "not",
        "over",
        "after",
        "before",
        "new",
        "says",
        "said",
        "amid",
        "more",
        "than",
        "two",
        "three",
    }
    counter: Counter = Counter()
    for a in articles:
        words = re.findall(r"\b[a-zA-Z]{4,}\b", a["title"].lower())
        w = a.get("source_weight", 0.7) * a.get("recency", 0.5)
        for word in words:
            if word not in stop:
                counter[word] += w

    trends = []
    for word, score in counter.most_common(30):
        if any(
            k in word
            for k in [
                "war",
                "attack",
                "bomb",
                "military",
                "troops",
                "sanction",
                "conflict",
            ]
        ):
            cat = "conflict"
        elif any(
            k in word
            for k in [
                "elect",
                "president",
                "minister",
                "government",
                "congress",
                "senate",
            ]
        ):
            cat = "politics"
        elif any(
            k in word
            for k in ["bank", "market", "stock", "inflation", "trade", "economy", "gdp"]
        ):
            cat = "economics"
        elif any(
            k in word
            for k in [
                "tech",
                "artificial",
                "crypto",
                "quantum",
                "space",
                "nuclear",
                "intel",
            ]
        ):
            cat = "technology"
        else:
            cat = "general"
        trends.append({"topic": word, "score": round(score, 2), "category": cat})
    return trends


# ── Main ingestion cycle ──────────────────────────────────────────────────────


def run_ingestion_cycle():
    logger.info("Starting ingestion cycle...")
    errors = []

    try:
        articles = _fetch_news()
        _update("news", articles)
        _update("sentiment_map", _build_sentiment_map(articles))
        _update("trends", _extract_trends(articles))
        logger.info(f"News: {len(articles)} articles")
    except Exception as e:
        err = f"News: {e}"
        logger.error(err)
        errors.append(err)

    try:
        _update("market", _fetch_market())
        logger.info("Market done")
    except Exception as e:
        err = f"Market: {e}"
        logger.error(err)
        errors.append(err)

    try:
        _update("crypto", _fetch_crypto())
        logger.info("Crypto done")
    except Exception as e:
        err = f"Crypto: {e}"
        logger.error(err)
        errors.append(err)

    try:
        macro = _fetch_fred()
        _update("macro_indicators", macro)
        logger.info(f"FRED: {list(macro.keys())}")
    except Exception as e:
        err = f"FRED: {e}"
        logger.error(err)
        errors.append(err)

    try:
        _update("insider_trades", _fetch_insider_trades())
        logger.info("Insider trades done")
    except Exception as e:
        err = f"Insider: {e}"
        logger.error(err)
        errors.append(err)

    try:
        wsb = _fetch_reddit_mentions()
        _update("reddit_mentions", wsb)
        logger.info(f"WSB: {len(wsb)} tickers")
    except Exception as e:
        err = f"WSB: {e}"
        logger.error(err)
        errors.append(err)

    _update("ingestion_errors", errors)
    logger.info("Ingestion cycle complete.")

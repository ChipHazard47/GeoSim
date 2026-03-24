"""
Stock Data Ingestion
Fetches OHLCV history + computes technical indicators for 120+ tickers.
Also ingests options/short data proxies and unusual volume signals.
"""

import threading
import logging
import math
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

logger = logging.getLogger("geosim.stocks")

# ── Company name lookup ───────────────────────────────────────────────────────
COMPANY_NAMES = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corp.",
    "NVDA": "NVIDIA Corp.",
    "GOOGL": "Alphabet Inc.",
    "AMZN": "Amazon.com Inc.",
    "META": "Meta Platforms",
    "TSLA": "Tesla Inc.",
    "AVGO": "Broadcom Inc.",
    "AMD": "Advanced Micro Devices",
    "ORCL": "Oracle Corp.",
    "QCOM": "Qualcomm Inc.",
    "MU": "Micron Technology",
    "INTC": "Intel Corp.",
    "ARM": "Arm Holdings",
    "AMAT": "Applied Materials",
    "LRCX": "Lam Research",
    "KLAC": "KLA Corp.",
    "TXN": "Texas Instruments",
    "MRVL": "Marvell Technology",
    "ON": "ON Semiconductor",
    "PLTR": "Palantir Technologies",
    "SNOW": "Snowflake Inc.",
    "NET": "Cloudflare Inc.",
    "CRM": "Salesforce Inc.",
    "NOW": "ServiceNow Inc.",
    "DDOG": "Datadog Inc.",
    "ZS": "Zscaler Inc.",
    "CRWD": "CrowdStrike Holdings",
    "S": "SentinelOne Inc.",
    "PANW": "Palo Alto Networks",
    "JPM": "JPMorgan Chase",
    "BAC": "Bank of America",
    "GS": "Goldman Sachs",
    "MS": "Morgan Stanley",
    "BRK-B": "Berkshire Hathaway B",
    "V": "Visa Inc.",
    "MA": "Mastercard Inc.",
    "PYPL": "PayPal Holdings",
    "SQ": "Block Inc.",
    "COIN": "Coinbase Global",
    "XOM": "ExxonMobil Corp.",
    "CVX": "Chevron Corp.",
    "OXY": "Occidental Petroleum",
    "SLB": "SLB (Schlumberger)",
    "HAL": "Halliburton Co.",
    "DVN": "Devon Energy",
    "MRO": "Marathon Oil",
    "APA": "APA Corp.",
    "COP": "ConocoPhillips",
    "EOG": "EOG Resources",
    "LLY": "Eli Lilly & Co.",
    "JNJ": "Johnson & Johnson",
    "ABBV": "AbbVie Inc.",
    "MRK": "Merck & Co.",
    "PFE": "Pfizer Inc.",
    "MRNA": "Moderna Inc.",
    "BNTX": "BioNTech SE",
    "REGN": "Regeneron Pharma",
    "VRTX": "Vertex Pharmaceuticals",
    "BIIB": "Biogen Inc.",
    "WMT": "Walmart Inc.",
    "COST": "Costco Wholesale",
    "TGT": "Target Corp.",
    "HD": "Home Depot Inc.",
    "LOW": "Lowe's Companies",
    "NKE": "Nike Inc.",
    "SBUX": "Starbucks Corp.",
    "MCD": "McDonald's Corp.",
    "CMG": "Chipotle Mexican Grill",
    "RIVN": "Rivian Automotive",
    "LCID": "Lucid Group Inc.",
    "NIO": "NIO Inc.",
    "LI": "Li Auto Inc.",
    "XPEV": "XPeng Inc.",
    "PLUG": "Plug Power Inc.",
    "FCEL": "FuelCell Energy",
    "BE": "Bloom Energy Corp.",
    "ENPH": "Enphase Energy",
    "LMT": "Lockheed Martin",
    "RTX": "RTX Corp.",
    "NOC": "Northrop Grumman",
    "BA": "Boeing Co.",
    "GD": "General Dynamics",
    "HII": "Huntington Ingalls",
    "LDOS": "Leidos Holdings",
    "KTOS": "Kratos Defense",
    "AXON": "Axon Enterprise",
    "RCAT": "Red Cat Holdings",
    "FCX": "Freeport-McMoRan",
    "GOLD": "Barrick Gold",
    "NEM": "Newmont Corp.",
    "VALE": "Vale S.A.",
    "CLF": "Cleveland-Cliffs",
    "AA": "Alcoa Corp.",
    "X": "U.S. Steel Corp.",
    "MP": "MP Materials",
    "UUUU": "Energy Fuels Inc.",
    "DNN": "Denison Mines",
    "SPY": "SPDR S&P 500 ETF",
    "QQQ": "Invesco QQQ ETF",
    "IWM": "iShares Russell 2000",
    "XLF": "Financial Select ETF",
    "XLE": "Energy Select ETF",
    "XLK": "Technology Select ETF",
    "XLV": "Health Care Select ETF",
    "SOXS": "Direxion Semi Bear 3x",
    "SOXL": "Direxion Semi Bull 3x",
    "TQQQ": "ProShares UltraPro QQQ",
    "GME": "GameStop Corp.",
    "AMC": "AMC Entertainment",
    "MSTR": "MicroStrategy Inc.",
    "SMCI": "Super Micro Computer",
    "RDDT": "Reddit Inc.",
    "RBLX": "Roblox Corp.",
    "HOOD": "Robinhood Markets",
    "SOFI": "SoFi Technologies",
    "UPST": "Upstart Holdings",
    "BBBY": "Bed Bath & Beyond",
}


def get_company_name(ticker: str) -> str:
    return COMPANY_NAMES.get(ticker, ticker)


# ── Universe ──────────────────────────────────────────────────────────────────
# Large-cap + mid-cap + high-volatility names across sectors
STOCK_UNIVERSE = [
    # Mega-cap tech
    "AAPL",
    "MSFT",
    "NVDA",
    "GOOGL",
    "AMZN",
    "META",
    "TSLA",
    "AVGO",
    "AMD",
    "ORCL",
    # Semis
    "QCOM",
    "MU",
    "INTC",
    "ARM",
    "AMAT",
    "LRCX",
    "KLAC",
    "TXN",
    "MRVL",
    "ON",
    # AI/Cloud
    "PLTR",
    "SNOW",
    "NET",
    "CRM",
    "NOW",
    "DDOG",
    "ZS",
    "CRWD",
    "S",
    "PANW",
    # Finance
    "JPM",
    "BAC",
    "GS",
    "MS",
    "BRK-B",
    "V",
    "MA",
    "PYPL",
    "SQ",
    "COIN",
    # Energy
    "XOM",
    "CVX",
    "OXY",
    "SLB",
    "HAL",
    "DVN",
    "MRO",
    "APA",
    "COP",
    "EOG",
    # Healthcare / Biotech
    "LLY",
    "JNJ",
    "ABBV",
    "MRK",
    "PFE",
    "MRNA",
    "BNTX",
    "REGN",
    "VRTX",
    "BIIB",
    # Consumer
    "AMZN",
    "WMT",
    "COST",
    "TGT",
    "HD",
    "LOW",
    "NKE",
    "SBUX",
    "MCD",
    "CMG",
    # EV / Clean Energy
    "TSLA",
    "RIVN",
    "LCID",
    "NIO",
    "LI",
    "XPEV",
    "PLUG",
    "FCEL",
    "BE",
    "ENPH",
    # Defence / Aerospace
    "LMT",
    "RTX",
    "NOC",
    "BA",
    "GD",
    "HII",
    "LDOS",
    "KTOS",
    "AXON",
    "RCAT",
    # Commodities / Materials
    "FCX",
    "GOLD",
    "NEM",
    "VALE",
    "CLF",
    "AA",
    "X",
    "MP",
    "UUUU",
    "DNN",
    # ETFs (market pulse)
    "SPY",
    "QQQ",
    "IWM",
    "XLF",
    "XLE",
    "XLK",
    "XLV",
    "SOXS",
    "SOXL",
    "TQQQ",
    # Meme / high-short-interest
    "GME",
    "AMC",
    "BBBY",
    "MSTR",
    "SMCI",
    "RDDT",
    "RBLX",
    "HOOD",
    "SOFI",
    "UPST",
]
# Deduplicate while preserving order
seen = set()
STOCK_UNIVERSE = [t for t in STOCK_UNIVERSE if not (t in seen or seen.add(t))]

# ── Shared state ───────────────────────────────────────────────────────────────
_lock = threading.Lock()
_state: Dict[str, Any] = {
    "stocks": {},  # ticker → full analysis dict
    "last_updated": None,
    "errors": [],
}


def get_stock_state() -> Dict[str, Any]:
    with _lock:
        return dict(_state)


def _update(key: str, value: Any):
    with _lock:
        _state[key] = value
        _state["last_updated"] = datetime.now(timezone.utc).isoformat()


# ── Technical indicator library (pure-python, no ta-lib needed) ───────────────


def _sma(prices: List[float], n: int) -> Optional[float]:
    if len(prices) < n:
        return None
    return sum(prices[-n:]) / n


def _ema(prices: List[float], n: int) -> Optional[float]:
    if len(prices) < n:
        return None
    k = 2 / (n + 1)
    ema = sum(prices[:n]) / n
    for p in prices[n:]:
        ema = p * k + ema * (1 - k)
    return ema


def _rsi(prices: List[float], n: int = 14) -> Optional[float]:
    if len(prices) < n + 1:
        return None
    deltas = [prices[i + 1] - prices[i] for i in range(len(prices) - 1)]
    gains = [d for d in deltas if d > 0]
    losses = [-d for d in deltas if d < 0]
    avg_gain = sum(gains[-n:]) / n if gains else 0
    avg_loss = sum(losses[-n:]) / n if losses else 1e-10
    rs = avg_gain / avg_loss
    return round(100 - 100 / (1 + rs), 2)


def _macd(prices: List[float]):
    """Returns (macd_line, signal_line, histogram)."""
    ema12 = _ema(prices, 12)
    ema26 = _ema(prices, 26)
    if ema12 is None or ema26 is None:
        return None, None, None
    macd_line = ema12 - ema26
    # Signal = 9-period EMA of macd — approximate with last values
    return round(macd_line, 4), None, None


def _bollinger(prices: List[float], n: int = 20, k: float = 2.0):
    """Returns (upper, mid, lower, pct_b)."""
    if len(prices) < n:
        return None, None, None, None
    window = prices[-n:]
    mid = sum(window) / n
    std = math.sqrt(sum((p - mid) ** 2 for p in window) / n)
    upper = mid + k * std
    lower = mid - k * std
    pct_b = (prices[-1] - lower) / (upper - lower + 1e-10)
    return round(upper, 2), round(mid, 2), round(lower, 2), round(pct_b, 3)


def _atr(
    highs: List[float], lows: List[float], closes: List[float], n: int = 14
) -> Optional[float]:
    if len(closes) < n + 1:
        return None
    trs = []
    for i in range(1, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    return round(sum(trs[-n:]) / n, 4)


def _volume_spike(volumes: List[float], n: int = 20) -> Optional[float]:
    """Ratio of last volume to N-day average. >2.0 = unusual."""
    if len(volumes) < n + 1:
        return None
    avg = sum(volumes[-n - 1 : -1]) / n
    if avg == 0:
        return None
    return round(volumes[-1] / avg, 2)


def _momentum(prices: List[float], n: int = 10) -> Optional[float]:
    """Rate-of-change over n days."""
    if len(prices) <= n:
        return None
    return round((prices[-1] - prices[-n - 1]) / prices[-n - 1] * 100, 2)


# ── Manipulation detection heuristics ─────────────────────────────────────────


def _detect_manipulation(
    closes: List[float],
    volumes: List[float],
    highs: List[float],
    lows: List[float],
) -> Dict[str, Any]:
    """
    Flags patterns consistent with market manipulation:
    - Pump & dump: rapid price spike + volume explosion + reversal
    - Spoofing proxy: huge intraday range with close near open (long wick candles)
    - Wash trading proxy: very high volume but tiny price movement
    - Short ladder attack: consecutive closing lower on increasing volume
    - Unusual accumulation: low-volatility drift up on above-avg volume
    """
    signals = []
    score = 0  # 0-100, higher = more suspicious

    if len(closes) < 10:
        return {"signals": signals, "score": score}

    vol_spike = _volume_spike(volumes)
    roc_5 = _momentum(closes, 5)
    roc_3 = _momentum(closes, 3)

    # Pump & dump: 10%+ gain in 5 days + volume spike >3x + now reversing
    if roc_5 and roc_5 > 10 and vol_spike and vol_spike > 3.0 and roc_3 and roc_3 < -3:
        signals.append("PUMP_DUMP_REVERSAL")
        score += 35

    # Wash trading: volume >3x avg but price moved <0.5%
    if vol_spike and vol_spike > 3.0:
        if (
            len(closes) >= 2
            and abs(closes[-1] - closes[-2]) / (closes[-2] + 1e-10) < 0.005
        ):
            signals.append("WASH_TRADING_PROXY")
            score += 25

    # Long wick candles (spoofing proxy): wick > 2x body
    if len(highs) >= 3:
        for i in range(-3, 0):
            body = abs(closes[i] - closes[i - 1]) + 1e-10
            wick = highs[i] - lows[i]
            if wick / body > 3.0:
                signals.append("LONG_WICK_CANDLE")
                score += 15
                break

    # Short ladder attack: 4+ consecutive down closes on rising volume
    if len(closes) >= 5 and len(volumes) >= 5:
        consecutive_down = all(closes[-i] < closes[-i - 1] for i in range(1, 5))
        volume_rising = all(volumes[-i] > volumes[-i - 1] for i in range(1, 4))
        if consecutive_down and volume_rising:
            signals.append("SHORT_LADDER_ATTACK")
            score += 30

    # Quiet accumulation: price up >5% over 10 days on stable volume
    if roc_5 and 3 < roc_5 < 8 and vol_spike and 0.8 < vol_spike < 1.5:
        signals.append("QUIET_ACCUMULATION")
        score += 10  # bullish signal, not necessarily sinister

    return {
        "signals": list(set(signals)),
        "score": min(score, 100),
        "vol_spike": vol_spike,
    }


# ── Pattern recognition ───────────────────────────────────────────────────────


def _detect_patterns(
    closes: List[float], highs: List[float], lows: List[float]
) -> List[str]:
    """Identify classic chart patterns."""
    patterns = []
    if len(closes) < 20:
        return patterns

    # Golden cross / death cross
    sma50 = _sma(closes, min(50, len(closes)))
    sma200 = _sma(closes, min(200, len(closes)))
    sma20 = _sma(closes, 20)
    if sma50 and sma200:
        if sma50 > sma200:
            patterns.append("GOLDEN_CROSS")
        else:
            patterns.append("DEATH_CROSS")

    # Oversold / overbought
    rsi = _rsi(closes)
    if rsi:
        if rsi < 30:
            patterns.append("OVERSOLD_RSI")
        elif rsi > 70:
            patterns.append("OVERBOUGHT_RSI")

    # Bollinger band squeeze (low volatility → breakout coming)
    upper, mid, lower, pct_b = _bollinger(closes)
    if upper and lower and mid:
        band_width = (upper - lower) / (mid + 1e-10)
        if band_width < 0.05:
            patterns.append("BB_SQUEEZE")
        if pct_b is not None:
            if pct_b > 1.0:
                patterns.append("BB_UPPER_BREACH")
            elif pct_b < 0.0:
                patterns.append("BB_LOWER_BREACH")

    # Higher highs + higher lows (uptrend)
    if len(highs) >= 10:
        if highs[-1] > highs[-5] > highs[-10] and lows[-1] > lows[-5] > lows[-10]:
            patterns.append("UPTREND_STRUCTURE")
        elif highs[-1] < highs[-5] < highs[-10] and lows[-1] < lows[-5] < lows[-10]:
            patterns.append("DOWNTREND_STRUCTURE")

    # MACD crossover signal
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    if ema12 and ema26:
        if ema12 > ema26:
            patterns.append("MACD_BULLISH")
        else:
            patterns.append("MACD_BEARISH")

    return list(set(patterns))


# ── New indicators ────────────────────────────────────────────────────────────


def _obv(closes: List[float], volumes: List[float]) -> Optional[float]:
    """
    On-Balance Volume trend (last 10 days).
    Positive = accumulation (bullish), negative = distribution (bearish).
    Returns the OBV slope as a fraction of avg volume.
    """
    if len(closes) < 11 or len(volumes) < 11:
        return None
    obv = 0.0
    vals = []
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            obv += volumes[i]
        elif closes[i] < closes[i - 1]:
            obv -= volumes[i]
        vals.append(obv)
    # Trend: compare average of last 5 to previous 5
    if len(vals) < 10:
        return None
    recent = sum(vals[-5:]) / 5
    prior = sum(vals[-10:-5]) / 5
    avg_vol = (
        sum(volumes[-20:]) / 20 if len(volumes) >= 20 else sum(volumes) / len(volumes)
    )
    if avg_vol == 0:
        return None
    return round((recent - prior) / avg_vol, 3)  # normalised


def _52wk_proximity(closes: List[float]) -> Optional[float]:
    """
    Where price sits within its 52-week (≤252-day) range.
    0.0 = at 52wk low, 1.0 = at 52wk high.
    > 0.85 = near breakout. < 0.15 = near yearly low.
    """
    window = closes[-min(252, len(closes)) :]
    if len(window) < 20:
        return None
    lo, hi = min(window), max(window)
    if hi == lo:
        return 0.5
    return round((closes[-1] - lo) / (hi - lo), 3)


def _fetch_options_pcr(ticker: str) -> Optional[float]:
    """
    Fetch nearest-expiry options chain and compute put/call ratio.
    PCR < 0.7  = bullish (calls dominant)
    PCR > 1.3  = bearish (puts dominant)
    PCR > 2.0  = extreme fear / potential squeeze
    """
    try:
        import yfinance as yf

        tk = yf.Ticker(ticker)
        exps = tk.options
        if not exps:
            return None
        chain = tk.option_chain(exps[0])
        call_oi = chain.calls["openInterest"].sum()
        put_oi = chain.puts["openInterest"].sum()
        if call_oi == 0:
            return None
        return round(float(put_oi) / float(call_oi), 3)
    except Exception:
        return None


def _fetch_earnings_days(ticker: str) -> Optional[int]:
    """
    Returns number of days until next earnings (0 if today, None if unknown).
    """
    try:
        import yfinance as yf
        from datetime import date

        info = yf.Ticker(ticker).calendar
        if info is None:
            return None
        # calendar can be a DataFrame or dict depending on yfinance version
        if hasattr(info, "columns"):
            # DataFrame form
            if "Earnings Date" in info.columns:
                dates = info.T.get("Earnings Date", None)
                if dates is not None and len(dates) > 0:
                    ed = dates.iloc[0]
                    if hasattr(ed, "date"):
                        delta = (ed.date() - date.today()).days
                        return max(0, delta)
        elif isinstance(info, dict):
            ed = info.get("Earnings Date")
            if ed is not None:
                if hasattr(ed, "__len__") and len(ed) > 0:
                    ed = ed[0]
                from datetime import datetime as dt

                if hasattr(ed, "date"):
                    delta = (ed.date() - date.today()).days
                    return max(0, delta)
    except Exception:
        pass
    return None


# ── Main fetch ────────────────────────────────────────────────────────────────


def fetch_stock_data(tickers: List[str] = None) -> Dict[str, Any]:
    """
    Download 60 days OHLCV for all tickers, compute all indicators.
    Returns dict of ticker → analysis.
    """
    import yfinance as yf

    if tickers is None:
        tickers = STOCK_UNIVERSE

    results: Dict[str, Any] = {}

    try:
        # Batch download — much faster than one-by-one
        raw = yf.download(
            tickers=tickers,
            period="60d",
            interval="1d",
            progress=False,
            auto_adjust=True,
            group_by="ticker",
        )

        for ticker in tickers:
            try:
                if len(tickers) == 1:
                    df = raw
                else:
                    df = (
                        raw[ticker]
                        if ticker in raw.columns.get_level_values(0)
                        else None
                    )

                if df is None or df.empty:
                    continue

                df = df.dropna()
                if len(df) < 5:
                    continue

                closes = [float(x) for x in df["Close"].tolist()]
                highs = [float(x) for x in df["High"].tolist()]
                lows = [float(x) for x in df["Low"].tolist()]
                volumes = [float(x) for x in df["Volume"].tolist()]

                price = closes[-1]
                prev_close = closes[-2] if len(closes) >= 2 else price
                change_pct = (price - prev_close) / prev_close * 100

                manip = _detect_manipulation(closes, volumes, highs, lows)
                patterns = _detect_patterns(closes, highs, lows)

                rsi_val = _rsi(closes)
                upper_bb, mid_bb, lower_bb, pct_b = _bollinger(closes)
                atr_val = _atr(highs, lows, closes)
                vol_spike = _volume_spike(volumes)
                mom_5 = _momentum(closes, 5)
                mom_10 = _momentum(closes, 10)
                mom_63 = _momentum(closes, min(63, len(closes) - 1))
                sma20_val = _sma(closes, 20)
                sma50_val = _sma(closes, min(50, len(closes)))
                obv_trend = _obv(closes, volumes)
                wk52_prox = _52wk_proximity(closes)

                results[ticker] = {
                    "ticker": ticker,
                    "company_name": get_company_name(ticker),
                    "price": round(price, 2),
                    "change_pct": round(change_pct, 2),
                    "volume": int(volumes[-1]),
                    "avg_volume": int(sum(volumes[-20:]) / min(20, len(volumes))),
                    # Technical indicators
                    "rsi": rsi_val,
                    "sma20": round(sma20_val, 2) if sma20_val else None,
                    "sma50": round(sma50_val, 2) if sma50_val else None,
                    "bb_upper": upper_bb,
                    "bb_lower": lower_bb,
                    "bb_pct": pct_b,
                    "atr": atr_val,
                    "vol_spike": vol_spike,
                    "momentum_5d": mom_5,
                    "momentum_10d": mom_10,
                    "momentum_63d": mom_63,
                    "obv_trend": obv_trend,  # positive = accumulation
                    "wk52_proximity": wk52_prox,  # 0=52wk low, 1=52wk high
                    # Options + earnings (filled in second pass)
                    "put_call_ratio": None,
                    "pcr_signal": None,
                    "earnings_days": None,
                    "earnings_alert": False,
                    # Pattern / manipulation
                    "patterns": patterns,
                    "manipulation": manip,
                    # Sparkline
                    "history": [round(c, 2) for c in closes[-30:]],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

            except Exception as e:
                logger.debug(f"Ticker {ticker} analysis error: {e}")

    except Exception as e:
        logger.error(f"Batch download error: {e}")

    return results


def _enrich_options_earnings(results: Dict[str, Any]) -> Dict[str, Any]:
    """
    Second pass: fetch options PCR + earnings calendar for top 30 tickers by score.
    Done after main batch to avoid slowing down primary OHLCV download.
    """
    # Only enrich tickers with meaningful data
    top_tickers = list(results.keys())[:30]
    for ticker in top_tickers:
        try:
            pcr = _fetch_options_pcr(ticker)
            if pcr is not None:
                results[ticker]["put_call_ratio"] = pcr
                if pcr < 0.7:
                    results[ticker]["pcr_signal"] = "BULLISH_CALLS_DOMINANT"
                elif pcr > 2.0:
                    results[ticker]["pcr_signal"] = "EXTREME_FEAR_SQUEEZE_SETUP"
                elif pcr > 1.3:
                    results[ticker]["pcr_signal"] = "BEARISH_PUTS_DOMINANT"
                else:
                    results[ticker]["pcr_signal"] = "NEUTRAL"
        except Exception:
            pass

        try:
            days = _fetch_earnings_days(ticker)
            if days is not None:
                results[ticker]["earnings_days"] = days
                results[ticker]["earnings_alert"] = days <= 7
        except Exception:
            pass

    return results


def run_stock_ingestion_cycle():
    """Called by scheduler. Fetches OHLCV + computes all indicators + enriches with options/earnings."""
    logger.info(f"Starting stock ingestion for {len(STOCK_UNIVERSE)} tickers...")
    errors = []
    try:
        data = fetch_stock_data()
        # Enrich top tickers with options + earnings data
        data = _enrich_options_earnings(data)
        _update("stocks", data)
        logger.info(f"Stock ingestion complete: {len(data)} tickers")
    except Exception as e:
        err = f"Stock ingestion error: {e}"
        logger.error(err)
        errors.append(err)
    _update("errors", errors)

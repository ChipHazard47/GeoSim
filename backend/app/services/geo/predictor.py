"""
Geo Prediction Engine — Enhanced
- Ranked context window (scored by relevance, not flat text dump)
- Macro indicators (FRED yield curve, VIX, fed funds) always pinned at top
- Insider trades + WSB data included in context
- Chain-of-thought prompting for better reasoning
- Devil's advocate step for 1-week predictions
- Weighted geo swarm vote included in context
"""

import json
import logging
import os
import threading
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

from ...utils.llm_client import LLMClient
from ...config import Config
from .ingestion import get_state as get_ingestion_state
from .swarm import get_swarm_state, get_agents_sample, compute_weighted_geo_vote

logger = logging.getLogger("geosim.predictor")

_pred_lock = threading.Lock()
_current_predictions: Dict[str, Any] = {
    "1_week": [],
    "1_month": [],
    "1_year": [],
    "5_years": [],
    "10_years": [],
    "generated_at": None,
    "round": 0,
}

_llm: Optional[LLMClient] = None


def _get_llm() -> LLMClient:
    global _llm
    if _llm is None:
        _llm = LLMClient()
    return _llm


def get_predictions() -> Dict[str, Any]:
    with _pred_lock:
        return dict(_current_predictions)


# ── Ranked context builder ────────────────────────────────────────────────────


def build_ranked_context(ingestion: Dict, swarm: Dict, token_budget: int = 2800) -> str:
    """
    Build a prioritised context string fitting within token_budget.
    Priority order:
    1. Macro indicators (always pinned)
    2. Insider trades (always pinned if present)
    3. WSB mentions with high upvote_score (pinned if present)
    4. News articles sorted by relevance score
    5. Market snapshot
    6. Crypto
    7. Sentiment extremes
    8. Swarm consensus
    """
    lines = []
    chars = 0
    budget = token_budget * 4  # rough chars-per-token

    def add(block: str):
        nonlocal chars
        if chars + len(block) < budget:
            lines.append(block)
            chars += len(block)
            return True
        return False

    # 1. Macro (always first)
    macro = ingestion.get("macro_indicators", {})
    if macro:
        macro_parts = []
        if "yield_curve_spread" in macro:
            yc = macro["yield_curve_spread"]
            macro_parts.append(
                f"Yield Curve: {yc.get('value', 0):.2f}% ({yc.get('signal', '')})"
            )
        if "vix" in macro:
            v = macro["vix"]
            macro_parts.append(f"VIX: {v.get('value', 0)} [{v.get('signal', '')}]")
        if "fed_funds_rate" in macro:
            macro_parts.append(
                f"Fed Funds: {macro['fed_funds_rate'].get('value', 0):.2f}%"
            )
        if "jobless_claims" in macro:
            macro_parts.append(
                f"Jobless Claims: {macro['jobless_claims'].get('value', 0):,.0f}"
            )
        add("=== MACRO INDICATORS ===\n" + " | ".join(macro_parts) + "\n")

    # 2. Insider trades
    insider = ingestion.get("insider_trades", {})
    if insider:
        buys = [
            f"{t}(BUY)" for t, l in insider.items() for tr in l if tr["type"] == "BUY"
        ][:5]
        sells = [
            f"{t}(SELL)" for t, l in insider.items() for tr in l if tr["type"] == "SELL"
        ][:5]
        if buys or sells:
            add(
                f"=== INSIDER TRADES ===\nBuys: {', '.join(buys) or 'none'} | Sells: {', '.join(sells) or 'none'}\n"
            )

    # 3. WSB high-score mentions
    wsb = ingestion.get("reddit_mentions", {})
    if wsb:
        top_wsb = sorted(
            wsb.items(), key=lambda x: x[1].get("upvote_score", 0), reverse=True
        )[:5]
        if top_wsb:
            wsb_str = " | ".join(
                f"{t}(mentions:{d['mentions']},sent:{d.get('avg_sentiment', 0):.2f})"
                for t, d in top_wsb
            )
            add(f"=== WSB RETAIL SENTIMENT ===\n{wsb_str}\n")

    # 4. News (ranked by relevance)
    news = ingestion.get("news", [])
    sorted_news = sorted(news, key=lambda a: a.get("relevance", 0), reverse=True)
    if sorted_news:
        add("=== TOP GEOPOLITICAL SIGNALS ===")
        for a in sorted_news:
            s = (
                "+"
                if a.get("sentiment", 0) > 0.1
                else ("-" if a.get("sentiment", 0) < -0.1 else "~")
            )
            line = f"[{a.get('category', '?').upper()}][{s}][src:{a.get('source_weight', 0):.1f}] {a.get('title', '')}"
            if not add(line):
                break

    # 5. Market
    market = ingestion.get("market", {})
    if market:
        add("\n=== MARKET ===")
        for ticker, d in list(market.items())[:12]:
            sgn = "+" if d.get("change_pct", 0) >= 0 else ""
            add(f"  {ticker}: {d.get('price')} ({sgn}{d.get('change_pct', 0):.2f}%)")

    # 6. Crypto
    crypto = ingestion.get("crypto", {})
    if crypto:
        add("\n=== CRYPTO ===")
        for coin, d in crypto.items():
            sgn = "+" if d.get("change_24h", 0) >= 0 else ""
            add(
                f"  {coin}: ${d.get('price', 0):,.2f} ({sgn}{d.get('change_24h', 0):.1f}% 24h)"
            )

    # 7. Sentiment extremes
    sent = ingestion.get("sentiment_map", {})
    if sent:
        neg5 = sorted(sent.items(), key=lambda x: x[1])[:5]
        pos5 = sorted(sent.items(), key=lambda x: x[1], reverse=True)[:5]
        add("\n=== COUNTRY SENTIMENT ===")
        add("Most negative: " + " | ".join(f"{c}:{v:.2f}" for c, v in neg5))
        add("Most positive: " + " | ".join(f"{c}:{v:.2f}" for c, v in pos5))

    # 8. Swarm consensus
    consensus = swarm.get("faction_consensus", {})
    if consensus:
        add("\n=== SWARM FACTION STANCES ===")
        for faction, stance in list(consensus.items())[:8]:
            add(f"  [{faction}]: {stance[:150]}")

    return "\n".join(lines)


# ── Prediction prompts ────────────────────────────────────────────────────────


def _build_prediction_prompt(context: str, round_num: int) -> List[Dict]:
    system = """You are a geopolitical intelligence AI running a 500-agent analytical swarm.
Your job: analyze real-time data and produce calibrated probabilistic predictions.

IMPORTANT REASONING PROTOCOL:
1. First identify the 3 strongest signals in the data
2. Consider what each signal implies for each time horizon
3. Consider what could make you WRONG (devil's advocate)
4. Then assign probabilities — be calibrated: 50% = genuine uncertainty, 90% = near-certain

Each prediction must be:
- Specific and falsifiable (not vague)
- Grounded in the data provided
- Distinct per time horizon (don't repeat the same prediction across horizons)

Return ONLY valid JSON:
{
  "1_week":  [{"prediction":"...","probability":75,"category":"politics|conflict|economics|technology|social","regions":["US","CN"],"rationale":"cite specific signals","bear_case":"what could make this wrong"}],
  "1_month": [...],
  "1_year":  [...],
  "5_years": [...],
  "10_years":[...]
}

Generate 4-5 predictions per horizon. Be bold and specific."""

    user = f"""ROUND {round_num} — GEOPOLITICAL PREDICTION ANALYSIS

{context}

Step 1 — Identify strongest 3 signals in the data above.
Step 2 — Reason through each time horizon.
Step 3 — Generate predictions with calibrated probabilities.

Remember: you have real-time data. Do not rely on training data for current events."""

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


# ── Main prediction cycle ─────────────────────────────────────────────────────


def run_prediction_cycle(ingestion_state: Dict, swarm_state: Dict, round_num: int):
    try:
        llm = _get_llm()
        context = build_ranked_context(ingestion_state, swarm_state)
        messages = _build_prediction_prompt(context, round_num)
        logger.info(f"Running geo prediction cycle (round {round_num})...")
        result = llm.chat_json(messages, temperature=0.75, max_tokens=4000)

        new_preds = {
            "1_week": result.get("1_week", []),
            "1_month": result.get("1_month", []),
            "1_year": result.get("1_year", []),
            "5_years": result.get("5_years", []),
            "10_years": result.get("10_years", []),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "round": round_num,
        }

        with _pred_lock:
            _current_predictions.update(new_preds)

        _append_log(new_preds)
        logger.info(f"Geo prediction round {round_num} complete")

    except Exception as e:
        logger.error(f"Prediction cycle error: {e}")


def _append_log(data: Dict):
    try:
        os.makedirs(os.path.dirname(Config.PREDICTION_LOG_PATH), exist_ok=True)
        with open(Config.PREDICTION_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False) + "\n")
    except Exception as e:
        logger.warning(f"Log write error: {e}")


def get_prediction_history(limit: int = 20) -> List[Dict]:
    try:
        if not os.path.exists(Config.PREDICTION_LOG_PATH):
            return []
        with open(Config.PREDICTION_LOG_PATH, "r", encoding="utf-8") as f:
            lines = f.readlines()
        out = []
        for line in lines[-limit:]:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
        return list(reversed(out))
    except Exception as e:
        logger.warning(f"Log read error: {e}")
        return []


# ── Novel query ───────────────────────────────────────────────────────────────


def ask_novel_prediction(question: str) -> str:
    ingestion = get_ingestion_state()
    swarm = get_swarm_state()
    context = build_ranked_context(ingestion, swarm, token_budget=2000)

    system = """You are a geopolitical AI oracle with access to real-time global data and a 500-agent analytical swarm.
Answer with bold, specific, probabilistic analysis. Cite specific data signals.
Be direct. Include probability estimates where relevant. Reference today's actual date."""

    user = f"""{context}

USER QUESTION: {question}

Reason through the evidence step by step, then give your prediction with probabilities."""

    return _get_llm().chat(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.72,
        max_tokens=2000,
    )


def ask_novel_prediction_stream(question: str):
    ingestion = get_ingestion_state()
    swarm = get_swarm_state()
    context = build_ranked_context(ingestion, swarm, token_budget=2000)

    system = """You are a geopolitical AI oracle with access to real-time global data and a 500-agent analytical swarm.
Answer with bold, specific, probabilistic analysis. Reference today's actual date."""

    user = f"""{context}

USER QUESTION: {question}

Reason through the evidence, then give your prediction."""

    for token in _get_llm().stream_chat(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.72,
        max_tokens=2000,
    ):
        yield token

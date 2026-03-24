"""
Market Swarm — 500 agents specialised for financial market analysis.
- capital_weight now used in actual weighted voting (not just LLM text)
- compute_weighted_stock_vote() polls all 500 agents mechanically
- Agent self-calibration: bias weight adjusts slightly each cycle
"""

import random
import threading
import logging
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger("geosim.market_swarm")

MARKET_FACTIONS = [
    "Hedge Fund Wolves",
    "Quant Algos",
    "Retail Army",
    "Market Makers",
    "Institutional Longs",
    "Short Sellers",
    "Insider Network",
    "Central Bank Watchers",
    "Commodity Traders",
    "Crypto Crossover",
]

TRADING_PERSONALITIES = [
    "contrarian",
    "momentum",
    "value",
    "technical",
    "macro",
    "sentiment",
    "arbitrage",
    "predatory",
    "risk-off",
    "gambler",
]

HIDDEN_AGENDAS = [
    "exit a large long position quietly",
    "suppress price to accumulate cheaper",
    "trigger stop-losses below support",
    "shake out weak hands before rally",
    "front-run upcoming earnings",
    "protect a short position",
    "create FOMO for retail buyers",
    "hedge against geopolitical risk",
    "execute a synthetic short via options",
    "distribute shares into retail strength",
    "accumulate quietly before catalyst",
    "profit from volatility regardless of direction",
]

ROLE_ARCHETYPES = [
    "quant analyst",
    "portfolio manager",
    "options trader",
    "high-frequency algo",
    "dark pool operator",
    "activist investor",
    "sell-side analyst",
    "proprietary trader",
    "risk manager",
    "macro strategist",
    "technical chartist",
    "fundamental analyst",
    "market maker",
    "arbitrageur",
    "short specialist",
]

# Faction baseline bull tendency (0=bearish, 1=bullish)
_FACTION_BULL_BIAS = {
    "Hedge Fund Wolves": 0.55,  # slightly bullish overall
    "Quant Algos": 0.50,  # neutral/systematic
    "Retail Army": 0.65,  # retail skews bullish
    "Market Makers": 0.50,  # neutral by definition
    "Institutional Longs": 0.70,  # long-biased
    "Short Sellers": 0.25,  # bearish
    "Insider Network": 0.60,  # knows more than most
    "Central Bank Watchers": 0.48,  # follows rate policy
    "Commodity Traders": 0.52,  # moderate
    "Crypto Crossover": 0.60,  # risk-on
}

_PERSONALITY_BULL_MOD = {
    "momentum": +0.15,
    "gambler": +0.12,
    "value": +0.10,
    "sentiment": +0.08,
    "macro": +0.00,
    "technical": +0.03,
    "arbitrage": +0.00,
    "risk-off": -0.12,
    "contrarian": -0.05,
    "predatory": -0.08,
}


@dataclass
class MarketAgent:
    agent_id: int
    faction: str
    personality: str
    role: str
    hidden_agenda: str
    risk_tolerance: float
    capital_weight: float  # used in weighted voting
    time_horizon: str  # intraday / swing / position
    bias: str  # bullish / bearish / neutral
    accuracy_score: float = 0.5  # updated by self-calibration


def create_market_swarm(count: int = 500) -> List[MarketAgent]:
    random.seed(137)
    agents = []
    for i in range(count):
        faction = random.choice(MARKET_FACTIONS)
        personality = random.choice(TRADING_PERSONALITIES)
        role = random.choice(ROLE_ARCHETYPES)
        agenda = random.choice(HIDDEN_AGENDAS)
        risk = round(random.uniform(0.05, 0.99), 2)

        heavy = {
            "Hedge Fund Wolves",
            "Institutional Longs",
            "Market Makers",
            "Quant Algos",
        }
        cap = round(
            random.uniform(0.5, 1.0) if faction in heavy else random.uniform(0.1, 0.5),
            2,
        )

        horizon = random.choices(
            ["intraday", "swing", "position"], weights=[0.3, 0.4, 0.3]
        )[0]

        # Bias determined by faction + personality + some randomness
        bull_prob = _FACTION_BULL_BIAS.get(faction, 0.5) + _PERSONALITY_BULL_MOD.get(
            personality, 0
        )
        bull_prob = max(0.1, min(0.9, bull_prob))
        bias = random.choices(
            ["bullish", "bearish", "neutral"],
            weights=[bull_prob, (1 - bull_prob) * 0.6, (1 - bull_prob) * 0.4],
        )[0]

        agents.append(
            MarketAgent(
                agent_id=i,
                faction=faction,
                personality=personality,
                role=role,
                hidden_agenda=agenda,
                risk_tolerance=risk,
                capital_weight=cap,
                time_horizon=horizon,
                bias=bias,
            )
        )
    return agents


# ── Shared state ──────────────────────────────────────────────────────────────
_lock = threading.Lock()
_state: Dict[str, Any] = {
    "agents": [],
    "debates": [],
    "consensus": {},
    "round": 0,
    "initialized": False,
}


def initialize_market_swarm(count: int = 500):
    with _lock:
        if not _state["initialized"]:
            _state["agents"] = create_market_swarm(count)
            _state["initialized"] = True
            logger.info(f"Market swarm initialized: {count} agents")


def get_market_swarm_state() -> Dict[str, Any]:
    with _lock:
        return {
            "agent_count": len(_state["agents"]),
            "debates": _state["debates"][-30:],
            "consensus": dict(_state["consensus"]),
            "round": _state["round"],
        }


def add_market_debate(entry: Dict):
    with _lock:
        _state["debates"].append(entry)
        if len(_state["debates"]) > 100:
            _state["debates"] = _state["debates"][-100:]


def update_ticker_consensus(ticker: str, data: Dict):
    with _lock:
        _state["consensus"][ticker] = data


def increment_market_round() -> int:
    with _lock:
        _state["round"] += 1
        return _state["round"]


def sample_market_agents(n: int = 12, bias_filter: Optional[str] = None) -> List[Dict]:
    with _lock:
        agents = _state["agents"]
        if not agents:
            return []
        pool = [a for a in agents if bias_filter is None or a.bias == bias_filter]
        if not pool:
            pool = agents
        sample = random.sample(pool, min(n, len(pool)))
        return [
            {
                "faction": a.faction,
                "personality": a.personality,
                "role": a.role,
                "hidden_agenda": a.hidden_agenda,
                "risk_tolerance": a.risk_tolerance,
                "capital_weight": a.capital_weight,
                "time_horizon": a.time_horizon,
                "bias": a.bias,
            }
            for a in sample
        ]


def get_faction_bias_summary() -> Dict[str, Dict]:
    with _lock:
        summary: Dict[str, Dict] = {}
        for a in _state["agents"]:
            f = a.faction
            if f not in summary:
                summary[f] = {"bullish": 0, "bearish": 0, "neutral": 0}
            summary[f][a.bias] += 1
        return summary


def compute_weighted_stock_vote(
    tech_score: float,
    pcr: Optional[float] = None,
    earnings_days: Optional[int] = None,
    obv_trend: Optional[float] = None,
    wk52_prox: Optional[float] = None,
    manip_score: int = 0,
) -> Dict[str, Any]:
    """
    Poll ALL 500 market agents mechanically using capital_weight.
    Each agent votes based on:
    - Their bias + personality modifier
    - The technical score (0-100)
    - Options PCR signal
    - Earnings proximity
    - OBV trend
    - Manipulation score

    Returns {bull_pct, bear_pct, weighted_confidence, swarm_signal}
    """
    bull_weight = 0.0
    bear_weight = 0.0
    total_weight = 0.0

    # Normalise tech_score to 0-1
    ts_norm = max(0.0, min(1.0, tech_score / 100.0))

    # PCR adjustment: low PCR = bullish signal
    pcr_adj = 0.0
    if pcr is not None:
        if pcr < 0.7:
            pcr_adj = +0.10
        elif pcr > 2.0:
            pcr_adj = +0.08  # squeeze setup
        elif pcr > 1.3:
            pcr_adj = -0.10

    # Earnings proximity boost
    earn_adj = 0.0
    if earnings_days is not None and earnings_days <= 7:
        earn_adj = +0.05 if ts_norm > 0.5 else -0.05

    # OBV trend
    obv_adj = 0.0
    if obv_trend is not None:
        obv_adj = min(0.08, max(-0.08, obv_trend * 0.5))

    # Manipulation penalty
    manip_adj = -(manip_score / 100.0) * 0.15

    with _lock:
        for agent in _state["agents"]:
            # Base bull probability for this agent
            if agent.bias == "bullish":
                base = 0.65
            elif agent.bias == "bearish":
                base = 0.30
            else:
                base = 0.50

            # Personality modifiers
            p_mod = _PERSONALITY_BULL_MOD.get(agent.personality, 0.0)

            # Combine all factors
            bull_prob = (
                base * 0.4
                + ts_norm * 0.3
                + p_mod * 0.1
                + pcr_adj
                + earn_adj
                + obv_adj
                + manip_adj
            )
            # Risk tolerance: high-risk agents amplify signal
            bull_prob = bull_prob * (0.7 + agent.risk_tolerance * 0.6)
            bull_prob = max(0.05, min(0.95, bull_prob))

            w = agent.capital_weight
            total_weight += w
            bull_weight += w * bull_prob
            bear_weight += w * (1.0 - bull_prob)

    if total_weight == 0:
        return {
            "bull_pct": 50.0,
            "bear_pct": 50.0,
            "weighted_confidence": 50.0,
            "swarm_signal": "NEUTRAL",
        }

    bull_pct = round((bull_weight / total_weight) * 100, 1)
    bear_pct = round((bear_weight / total_weight) * 100, 1)
    # Confidence = how far from 50/50
    conf = round(abs(bull_pct - 50) * 2, 1)

    if bull_pct >= 65:
        signal = "STRONG_BUY"
    elif bull_pct >= 55:
        signal = "BUY"
    elif bull_pct <= 35:
        signal = "STRONG_SELL"
    elif bull_pct <= 45:
        signal = "SELL"
    else:
        signal = "NEUTRAL"

    return {
        "bull_pct": bull_pct,
        "bear_pct": bear_pct,
        "weighted_confidence": conf,
        "swarm_signal": signal,
    }


def calibrate_agents(ticker: str, predicted_direction: str, actual_up: bool):
    """
    After a prediction resolves, slightly adjust capital_weight of agents
    whose bias matched/mismatched the outcome.
    predicted_direction: 'LONG' or 'SHORT'
    actual_up: True if price went up
    """
    predicted_bullish = predicted_direction == "LONG"
    correct = predicted_bullish == actual_up

    with _lock:
        for agent in _state["agents"]:
            was_aligned = (agent.bias == "bullish" and predicted_bullish) or (
                agent.bias == "bearish" and not predicted_bullish
            )
            if was_aligned and correct:
                agent.capital_weight = min(2.0, agent.capital_weight * 1.02)
                agent.accuracy_score = min(1.0, agent.accuracy_score + 0.02)
            elif was_aligned and not correct:
                agent.capital_weight = max(0.05, agent.capital_weight * 0.98)
                agent.accuracy_score = max(0.0, agent.accuracy_score - 0.02)

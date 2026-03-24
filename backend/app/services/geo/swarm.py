"""
Geo Swarm Agent Engine — 500 agents
Each agent now:
- Has influence_weight that is actually used in weighted consensus voting
- Persists current_belief and last_thought between debate rounds
- Participates in mechanical weighted votes (not just LLM prompts)
"""

import random
import threading
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timezone
from dataclasses import dataclass, field

logger = logging.getLogger("geosim.swarm")

FACTIONS = [
    "Western Alliance",
    "Eurasian Bloc",
    "Global South",
    "Corporate Elite",
    "Techno-Libertarian",
    "Islamist Movement",
    "Far-Right Nationalist",
    "Progressive Left",
    "Intelligence Community",
    "Financial Oligarchy",
    "Environmental Movement",
    "Technocratic AI Advocates",
]

PERSONALITIES = [
    "ruthless",
    "pragmatic",
    "loyal",
    "paranoid",
    "idealistic",
    "opportunistic",
    "cautious",
    "aggressive",
    "analytical",
    "charismatic",
]

HIDDEN_GOALS = [
    "maximize geopolitical influence",
    "accumulate economic power",
    "trigger regime change in rival state",
    "prevent AI regulation",
    "establish new global reserve currency",
    "undermine NATO cohesion",
    "accelerate technological dominance",
    "preserve current world order",
    "create controlled conflict for profit",
    "achieve energy independence",
    "expand surveillance capabilities",
    "destabilize financial markets",
    "promote multipolar world order",
    "ensure survival of own faction",
    "exploit resource scarcity",
]

ROLE_ARCHETYPES = [
    "intelligence analyst",
    "military strategist",
    "central banker",
    "hedge fund manager",
    "political operative",
    "social media influencer",
    "arms dealer",
    "diplomat",
    "tech billionaire",
    "energy trader",
    "propaganda minister",
    "opposition leader",
    "corporate lobbyist",
    "NGO director",
    "military general",
]

_HIGH_INFLUENCE_ROLES = {
    "military strategist",
    "central banker",
    "intelligence analyst",
    "tech billionaire",
    "hedge fund manager",
}


@dataclass
class Agent:
    agent_id: int
    name: str
    faction: str
    personality: str
    role: str
    hidden_goal: str
    risk_tolerance: float  # 0.0–1.0
    influence_weight: float  # used in weighted voting
    current_belief: str = ""  # updated after each debate
    last_thought: str = ""
    debate_count: int = 0
    accuracy_score: float = 0.5  # 0–1, reserved for future calibration


def create_swarm(count: int = 500) -> List[Agent]:
    random.seed(42)
    agents = []
    for i in range(count):
        faction = random.choice(FACTIONS)
        personality = random.choice(PERSONALITIES)
        role = random.choice(ROLE_ARCHETYPES)
        goal = random.choice(HIDDEN_GOALS)
        risk = round(random.uniform(0.05, 0.98), 2)
        influence = round(
            random.uniform(0.6, 1.0)
            if role in _HIGH_INFLUENCE_ROLES
            else random.uniform(0.2, 0.8),
            2,
        )
        agents.append(
            Agent(
                agent_id=i,
                name=f"Agent-{i:03d}",
                faction=faction,
                personality=personality,
                role=role,
                hidden_goal=goal,
                risk_tolerance=risk,
                influence_weight=influence,
            )
        )
    return agents


# ── Shared state ──────────────────────────────────────────────────────────────
_lock = threading.Lock()
_state: Dict[str, Any] = {
    "agents": [],
    "debates": [],
    "faction_consensus": {},
    "round": 0,
    "running": False,
    "initialized": False,
}


def get_swarm_state() -> Dict[str, Any]:
    with _lock:
        return {
            "debates": _state["debates"][-50:],
            "faction_consensus": dict(_state["faction_consensus"]),
            "round": _state["round"],
            "running": _state["running"],
            "agent_count": len(_state["agents"]),
        }


def initialize_swarm(count: int = 500):
    with _lock:
        if not _state["initialized"]:
            _state["agents"] = create_swarm(count)
            _state["initialized"] = True
            logger.info(f"Geo swarm initialized: {count} agents")


def add_debate_entry(entry: Dict):
    with _lock:
        _state["debates"].append(entry)
        if len(_state["debates"]) > 200:
            _state["debates"] = _state["debates"][-200:]


def update_faction_consensus(faction: str, stance: str):
    with _lock:
        _state["faction_consensus"][faction] = stance


def update_agent_beliefs(faction: str, stance: str):
    """
    After a debate, persist the stance into every agent of that faction.
    Also increment debate_count for those agents.
    """
    with _lock:
        for agent in _state["agents"]:
            if agent.faction == faction:
                agent.current_belief = stance[:300]
                agent.debate_count += 1


def increment_round() -> int:
    with _lock:
        _state["round"] += 1
        return _state["round"]


def set_running(val: bool):
    with _lock:
        _state["running"] = val


def get_agents_sample(n: int = 20) -> List[Dict]:
    with _lock:
        agents = _state["agents"]
        if not agents:
            return []
        sample = random.sample(agents, min(n, len(agents)))
        return [
            {
                "id": a.agent_id,
                "faction": a.faction,
                "personality": a.personality,
                "role": a.role,
                "hidden_goal": a.hidden_goal,
                "risk_tolerance": a.risk_tolerance,
                "influence_weight": a.influence_weight,
                "current_belief": a.current_belief,
            }
            for a in sample
        ]


def get_faction_breakdown() -> Dict[str, int]:
    with _lock:
        bd: Dict[str, int] = {}
        for a in _state["agents"]:
            bd[a.faction] = bd.get(a.faction, 0) + 1
        return bd


def compute_weighted_geo_vote(
    country_code: str,
    sentiment_score: float,
) -> Dict[str, float]:
    """
    Poll ALL 500 geo agents mechanically.
    Each agent votes on escalation risk for a country based on:
    - Their faction's geopolitical bias
    - Their personality's risk appetite
    - The current sentiment score for that country
    - Their current_belief if set

    Returns weighted {escalation_pct, stability_pct, weighted_confidence}
    """
    escalation_votes = 0.0
    stability_votes = 0.0
    total_weight = 0.0

    # Faction escalation tendencies (0 = peaceful, 1 = aggressive)
    faction_aggression = {
        "Western Alliance": 0.45,
        "Eurasian Bloc": 0.65,
        "Global South": 0.35,
        "Corporate Elite": 0.30,
        "Techno-Libertarian": 0.25,
        "Islamist Movement": 0.70,
        "Far-Right Nationalist": 0.72,
        "Progressive Left": 0.20,
        "Intelligence Community": 0.55,
        "Financial Oligarchy": 0.35,
        "Environmental Movement": 0.15,
        "Technocratic AI Advocates": 0.28,
    }

    personality_risk = {
        "ruthless": 0.85,
        "aggressive": 0.80,
        "paranoid": 0.70,
        "opportunistic": 0.60,
        "pragmatic": 0.50,
        "charismatic": 0.50,
        "analytical": 0.45,
        "loyal": 0.40,
        "cautious": 0.25,
        "idealistic": 0.20,
    }

    with _lock:
        for agent in _state["agents"]:
            agg = faction_aggression.get(agent.faction, 0.5)
            prisk = personality_risk.get(agent.personality, 0.5)
            # Negative sentiment → push toward escalation
            sent_factor = max(0.0, -sentiment_score)  # 0–1
            # Combined escalation probability for this agent
            agent_esc = agg * 0.4 + prisk * 0.3 + sent_factor * 0.3
            # High-risk tolerance agents amplify their vote
            agent_esc *= 0.7 + agent.risk_tolerance * 0.6
            agent_esc = min(1.0, agent_esc)

            w = agent.influence_weight
            total_weight += w
            escalation_votes += w * agent_esc
            stability_votes += w * (1.0 - agent_esc)

    if total_weight == 0:
        return {"escalation_pct": 50.0, "stability_pct": 50.0, "confidence": 50.0}

    esc_pct = round((escalation_votes / total_weight) * 100, 1)
    stab_pct = round((stability_votes / total_weight) * 100, 1)
    conf = round(abs(esc_pct - 50) * 2, 1)  # 0 = coin flip, 100 = certain

    return {
        "escalation_pct": esc_pct,
        "stability_pct": stab_pct,
        "confidence": conf,
    }

"""
Debate Engine — Enhanced
- Smart topic selection: scores by recency × source_weight × sentiment magnitude
  Deduplicates similar topics; rotates through top-3 across rounds
- Agent beliefs updated after each debate round
- Agents' current_belief included in prompt context
"""

import logging
import random
import threading
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone

from ...utils.llm_client import LLMClient
from .swarm import (
    get_agents_sample,
    add_debate_entry,
    update_faction_consensus,
    update_agent_beliefs,
    increment_round,
    set_running,
)
from .ingestion import get_state as get_ingestion_state

logger = logging.getLogger("geosim.debate")

_debate_thread: Optional[threading.Thread] = None
_stop_event = threading.Event()
_llm_client: Optional[LLMClient] = None

# Rotate through top topics across rounds
_topic_pool: List[str] = []
_topic_idx = 0


def _get_llm() -> LLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client


def _score_topics(ingestion_state: Dict) -> List[str]:
    """
    Score each news article by recency × source_weight × abs(sentiment).
    Return top-3 distinct high-scoring topics as debate subjects.
    Deduplicates by excluding very similar headlines.
    """
    articles = ingestion_state.get("news", [])
    if not articles:
        return ["current geopolitical tensions and global economic outlook"]

    scored = []
    for a in articles:
        score = (
            a.get("recency", 0.5)
            * a.get("source_weight", 0.7)
            * (0.2 + abs(a.get("sentiment", 0)))
        )
        scored.append((score, a["title"]))

    scored.sort(reverse=True)

    # Deduplicate: skip titles too similar to already-chosen ones
    from difflib import SequenceMatcher

    chosen = []
    for _, title in scored:
        if not any(
            SequenceMatcher(None, title.lower(), ex.lower()).ratio() > 0.65
            for ex in chosen
        ):
            chosen.append(title)
        if len(chosen) >= 3:
            break

    # Enrich with top trend
    trends = ingestion_state.get("trends", [])
    if trends:
        chosen = [f"{t} [trending: {trends[0]['topic']}]" for t in chosen]

    return chosen or ["current geopolitical tensions and global economic outlook"]


def _run_debate_round(
    round_num: int, topic: str, agents: List[Dict], macro: Dict
) -> Dict:
    llm = _get_llm()

    agent_lines = []
    for a in agents:
        belief_str = (
            f" Current belief: {a['current_belief'][:80]}..."
            if a.get("current_belief")
            else ""
        )
        agent_lines.append(
            f"- {a['role'].upper()} [{a['faction']}] | {a['personality']} | "
            f"Goal: {a['hidden_goal']} | Risk: {a['risk_tolerance']:.1f} | "
            f"Influence: {a['influence_weight']:.2f}{belief_str}"
        )

    # Build macro context snippet
    macro_lines = []
    if "yield_curve_spread" in macro:
        yc = macro["yield_curve_spread"]
        macro_lines.append(
            f"Yield curve: {yc.get('value', 0):.2f}% ({yc.get('signal', '')})"
        )
    if "vix" in macro:
        vix = macro["vix"]
        macro_lines.append(f"VIX: {vix.get('value', 0)} ({vix.get('signal', '')})")
    if "fed_funds_rate" in macro:
        macro_lines.append(
            f"Fed Funds Rate: {macro['fed_funds_rate'].get('value', 0):.2f}%"
        )
    macro_str = " | ".join(macro_lines) if macro_lines else "No macro data"

    system = f"""You are simulating a covert geopolitical intelligence debate.
Each agent argues from their faction's perspective, shaped by their personality and hidden goal.
Higher influence_weight agents carry more weight in shaping faction consensus.

Today's macro environment: {macro_str}

Format:
[ROLE/FACTION]: Argument (2-3 sentences, in-character, specific to the topic)

Then output:
=== FACTION STANCES ===
[FACTION]: One-line position summary

Be specific, tense, and realistic. Reference real geopolitical dynamics."""

    user = f"""DEBATE ROUND {round_num}
TOPIC: {topic}

PARTICIPANTS (influence_weight matters for consensus):
{"chr(10)".join(agent_lines)}

Conduct a heated debate where each agent speaks once. High-influence agents' views dominate faction stances."""

    # Fix: chr(10) doesn't work in f-strings, use join directly
    agent_block = "\n".join(agent_lines)
    user = f"""DEBATE ROUND {round_num}
TOPIC: {topic}

PARTICIPANTS (influence_weight matters for consensus):
{agent_block}

Conduct a heated debate where each agent speaks once. High-influence agents dominate faction stances."""

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

    try:
        response = llm.chat(messages, temperature=0.88, max_tokens=1600)

        faction_stances: Dict[str, str] = {}
        if "=== FACTION STANCES ===" in response:
            parts = response.split("=== FACTION STANCES ===")
            debate_text = parts[0].strip()
            stances_raw = parts[1].strip() if len(parts) > 1 else ""
            for line in stances_raw.split("\n"):
                if "]:" in line:
                    try:
                        fp, sp = line.split("]:", 1)
                        faction_stances[fp.replace("[", "").strip()] = sp.strip()
                    except Exception:
                        pass
        else:
            debate_text = response

        return {
            "round": round_num,
            "topic": topic,
            "transcript": debate_text,
            "faction_stances": faction_stances,
            "agents_involved": [f"{a['role']} ({a['faction']})" for a in agents],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    except Exception as e:
        logger.error(f"Debate round {round_num} error: {e}")
        return {
            "round": round_num,
            "topic": topic,
            "transcript": f"[Debate error: {str(e)[:100]}]",
            "faction_stances": {},
            "agents_involved": [],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def _debate_loop(interval_seconds: int):
    global _topic_pool, _topic_idx
    logger.info("Debate engine started")
    set_running(True)

    while not _stop_event.is_set():
        try:
            ingestion_state = get_ingestion_state()
            if not ingestion_state.get("news"):
                logger.info("No news data yet, waiting 30s...")
                _stop_event.wait(30)
                continue

            round_num = increment_round()
            macro = ingestion_state.get("macro_indicators", {})

            # Refresh topic pool every 3 rounds
            if round_num % 3 == 1 or not _topic_pool:
                _topic_pool = _score_topics(ingestion_state)
                _topic_idx = 0
                logger.info(f"Topic pool refreshed: {_topic_pool}")

            topic = _topic_pool[_topic_idx % len(_topic_pool)]
            _topic_idx += 1

            # Select diverse agents (one per faction where possible)
            agents = get_agents_sample(n=24)
            seen_factions: set = set()
            diverse_agents: List[Dict] = []
            # Sort by influence_weight desc so high-influence agents are picked first
            agents.sort(key=lambda a: a.get("influence_weight", 0), reverse=True)
            for a in agents:
                if a["faction"] not in seen_factions:
                    diverse_agents.append(a)
                    seen_factions.add(a["faction"])
                    if len(diverse_agents) >= 7:
                        break
            if not diverse_agents:
                diverse_agents = agents[:7]

            logger.info(f"Debate round {round_num}: {topic[:60]}...")
            result = _run_debate_round(round_num, topic, diverse_agents, macro)

            add_debate_entry(result)

            # Update faction consensus AND agent beliefs
            for faction, stance in result.get("faction_stances", {}).items():
                update_faction_consensus(faction, stance)
                update_agent_beliefs(faction, stance)  # persist to agent objects

            logger.info(f"Debate round {round_num} complete")

        except Exception as e:
            logger.error(f"Debate loop error: {e}")

        _stop_event.wait(interval_seconds)

    set_running(False)
    logger.info("Debate engine stopped")


def start_debate_engine(interval_seconds: int = 90):
    global _debate_thread
    _stop_event.clear()
    if _debate_thread and _debate_thread.is_alive():
        logger.warning("Debate engine already running")
        return
    _debate_thread = threading.Thread(
        target=_debate_loop, args=(interval_seconds,), daemon=True, name="debate-engine"
    )
    _debate_thread.start()
    logger.info(f"Debate engine started (interval: {interval_seconds}s)")


def stop_debate_engine():
    _stop_event.set()
    logger.info("Debate engine stop requested")

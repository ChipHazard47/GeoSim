"""
Background Scheduler
Coordinates: geo ingestion, geo debates, geo predictions,
             stock ingestion, market swarm, stock predictions.
"""

import threading
import logging
import time
from typing import Optional

from ...config import Config
from .ingestion import run_ingestion_cycle, get_state as get_ingestion_state
from .swarm import get_swarm_state, initialize_swarm
from .predictor import run_prediction_cycle
from .debate_engine import start_debate_engine, stop_debate_engine
from .stock_ingestion import run_stock_ingestion_cycle
from .stock_swarm import initialize_market_swarm
from .stock_predictor import run_stock_prediction_cycle

logger = logging.getLogger("geosim.scheduler")

_threads = []
_stop_event = threading.Event()


# ── Geo loops ─────────────────────────────────────────────────────────────────


def _ingestion_loop(interval: int):
    logger.info(f"Geo ingestion loop started (every {interval}s)")
    while not _stop_event.is_set():
        try:
            run_ingestion_cycle()
        except Exception as e:
            logger.error(f"Geo ingestion error: {e}")
        _stop_event.wait(interval)


def _geo_prediction_loop(interval: int):
    logger.info(f"Geo prediction loop started (every {interval}s)")
    time.sleep(35)  # wait for first ingestion
    round_num = 0
    while not _stop_event.is_set():
        try:
            ingestion_state = get_ingestion_state()
            swarm_state = get_swarm_state()
            if ingestion_state.get("news"):
                round_num += 1
                run_prediction_cycle(ingestion_state, swarm_state, round_num)
        except Exception as e:
            logger.error(f"Geo prediction error: {e}")
        _stop_event.wait(interval)


# ── Stock loops ───────────────────────────────────────────────────────────────


def _stock_ingestion_loop(interval: int):
    logger.info(f"Stock ingestion loop started (every {interval}s)")
    time.sleep(15)  # slight offset from geo ingestion
    while not _stop_event.is_set():
        try:
            run_stock_ingestion_cycle()
        except Exception as e:
            logger.error(f"Stock ingestion error: {e}")
        _stop_event.wait(interval)


def _stock_prediction_loop(interval: int):
    logger.info(f"Stock prediction loop started (every {interval}s)")
    time.sleep(120)  # wait for stock data + geo data to be ready
    round_num = 0
    while not _stop_event.is_set():
        try:
            round_num += 1
            run_stock_prediction_cycle(round_num)
        except Exception as e:
            logger.error(f"Stock prediction error: {e}")
        _stop_event.wait(interval)


# ── Start all ─────────────────────────────────────────────────────────────────


def _spawn(target, args, name):
    t = threading.Thread(target=target, args=args, daemon=True, name=name)
    t.start()
    _threads.append(t)
    return t


def start_all(
    ingestion_interval: int = None,
    simulation_interval: int = None,
    agent_count: int = None,
):
    ingestion_interval = ingestion_interval or Config.INGESTION_INTERVAL_SECONDS
    simulation_interval = simulation_interval or Config.SIMULATION_INTERVAL_SECONDS

    # Split 1000 agents: 500 geo + 500 market
    geo_count = Config.GEO_AGENT_COUNT
    market_count = Config.MARKET_AGENT_COUNT

    _stop_event.clear()

    # Initialize both swarms
    initialize_swarm(geo_count)
    initialize_market_swarm(market_count)

    # Geo pipeline
    _spawn(_ingestion_loop, (ingestion_interval,), "geo-ingestion")
    _spawn(_geo_prediction_loop, (simulation_interval * 4,), "geo-predictions")
    start_debate_engine(interval_seconds=simulation_interval)

    # Stock pipeline (run on same interval as geo ingestion, staggered)
    _spawn(_stock_ingestion_loop, (ingestion_interval,), "stock-ingestion")
    _spawn(_stock_prediction_loop, (simulation_interval * 6,), "stock-predictions")

    logger.info(
        f"All services started — {geo_count} geo agents, {market_count} market agents"
    )


def stop_all():
    _stop_event.set()
    stop_debate_engine()
    logger.info("All services stopping")

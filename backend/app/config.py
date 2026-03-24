"""
GeoSim Configuration
"""

import os
from dotenv import load_dotenv

project_root_env = os.path.join(os.path.dirname(__file__), "../../.env")
if os.path.exists(project_root_env):
    load_dotenv(project_root_env, override=True)
else:
    load_dotenv(override=True)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "geosim-secret-key")
    DEBUG = os.environ.get("FLASK_DEBUG", "True").lower() == "true"
    JSON_AS_ASCII = False

    # LLM
    LLM_API_KEY = os.environ.get("LLM_API_KEY")
    LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.x.ai/v1")
    LLM_MODEL_NAME = os.environ.get("LLM_MODEL_NAME", "grok-4")

    # Simulation
    SWARM_AGENT_COUNT = int(os.environ.get("SWARM_AGENT_COUNT", "1000"))
    GEO_AGENT_COUNT = int(os.environ.get("GEO_AGENT_COUNT", "500"))
    MARKET_AGENT_COUNT = int(os.environ.get("MARKET_AGENT_COUNT", "500"))

    # Stock prediction
    STOCK_LOG_PATH = os.path.join(
        os.path.dirname(__file__), "../data/stock_picks_log.jsonl"
    )
    STOCK_UNIVERSE_SIZE = int(os.environ.get("STOCK_UNIVERSE_SIZE", "120"))
    SIMULATION_INTERVAL_SECONDS = int(
        os.environ.get("SIMULATION_INTERVAL_SECONDS", "60")
    )
    INGESTION_INTERVAL_SECONDS = int(
        os.environ.get("INGESTION_INTERVAL_SECONDS", "300")
    )

    # Data storage
    DATA_DIR = os.path.join(os.path.dirname(__file__), "../data")
    PREDICTION_LOG_PATH = os.path.join(DATA_DIR, "predictions_log.jsonl")
    INGESTION_CACHE_PATH = os.path.join(DATA_DIR, "ingestion_cache.json")

    @classmethod
    def validate(cls):
        errors = []
        if not cls.LLM_API_KEY:
            errors.append("LLM_API_KEY is not configured in .env")
        return errors

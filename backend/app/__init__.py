"""
GeoSim Backend - Flask app factory
"""

import os
import logging
from flask import Flask
from flask_cors import CORS

from .config import Config


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    if hasattr(app, "json") and hasattr(app.json, "ensure_ascii"):
        app.json.ensure_ascii = False

    # Logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    logger = logging.getLogger("geosim")

    # CORS
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Ensure data directory exists
    os.makedirs(Config.DATA_DIR, exist_ok=True)

    # Register blueprints
    from .api.geo import geo_bp

    app.register_blueprint(geo_bp, url_prefix="/api/geo")

    # Health check
    @app.route("/health")
    def health():
        return {"status": "ok", "service": "GeoSim Backend"}

    # Pre-load RoBERTa sentiment model in background (so first ingestion cycle is fast)
    from .utils.sentiment import preload as preload_sentiment

    preload_sentiment()
    logger.info("RoBERTa sentiment model preloading in background...")

    # Start background services
    from .services.geo.scheduler import start_all

    start_all()
    logger.info("GeoSim backend initialized — all services started")

    return app

"""
GeoSim API Blueprint
Routes:
  GET  /api/geo/status          - system health + ingestion status
  GET  /api/geo/globe           - data for 3D globe overlays
  GET  /api/geo/market          - market + crypto data
  GET  /api/geo/swarm           - swarm state (debates, consensus, agent count)
  GET  /api/geo/debates         - recent debate transcripts
  GET  /api/geo/predictions     - current tiered predictions
  GET  /api/geo/predictions/history - prediction log
  POST /api/geo/query           - ask a novel prediction (blocking)
  GET  /api/geo/query/stream    - SSE stream for novel query
  GET  /api/geo/news            - raw news feed
"""

import json
import logging
from flask import Blueprint, jsonify, request, Response, stream_with_context

from ..services.geo.ingestion import get_state as get_ingestion_state
from ..services.geo.swarm import get_swarm_state, get_faction_breakdown
from ..services.geo.predictor import (
    get_predictions,
    get_prediction_history,
    ask_novel_prediction,
    ask_novel_prediction_stream,
)
from ..services.geo.stock_ingestion import get_stock_state, STOCK_UNIVERSE
from ..services.geo.stock_swarm import get_market_swarm_state, get_faction_bias_summary
from ..services.geo.stock_predictor import get_stock_picks, get_stock_pick_history

logger = logging.getLogger("geosim.api")

geo_bp = Blueprint("geo", __name__)


@geo_bp.route("/status")
def status():
    ingestion = get_ingestion_state()
    swarm = get_swarm_state()
    return jsonify(
        {
            "status": "ok",
            "ingestion": {
                "last_updated": ingestion.get("last_updated"),
                "news_count": len(ingestion.get("news", [])),
                "market_tickers": len(ingestion.get("market", {})),
                "crypto_count": len(ingestion.get("crypto", {})),
                "errors": ingestion.get("ingestion_errors", []),
            },
            "swarm": {
                "agent_count": swarm.get("agent_count", 0),
                "round": swarm.get("round", 0),
                "running": swarm.get("running", False),
                "debate_count": len(swarm.get("debates", [])),
            },
        }
    )


@geo_bp.route("/globe")
def globe_data():
    """Returns data needed for 3D globe overlays."""
    ingestion = get_ingestion_state()
    predictions = get_predictions()

    # Sentiment per country
    sentiment_map = ingestion.get("sentiment_map", {})

    # Conflict intensity per country (derived from negative sentiment + keyword scoring)
    news = ingestion.get("news", [])
    conflict_map: dict = {}
    for article in news:
        if article.get("sentiment", 0) < -0.2:
            for country in article.get("countries", []):
                conflict_map[country] = conflict_map.get(country, 0) + abs(
                    article["sentiment"]
                )

    # Normalize conflict scores
    max_conflict = max(conflict_map.values(), default=1)
    conflict_map = {k: round(v / max_conflict, 3) for k, v in conflict_map.items()}

    # Economic activity (positive sentiment from economics category)
    econ_map: dict = {}
    for article in news:
        if article.get("category") == "economics":
            for country in article.get("countries", []):
                econ_map[country] = econ_map.get(country, 0) + article.get(
                    "sentiment", 0
                )
    max_econ = max((abs(v) for v in econ_map.values()), default=1)
    econ_map = {k: round(v / max_econ, 3) for k, v in econ_map.items()}

    # Hotspot countries from 1-week predictions
    hotspot_countries = set()
    for pred in predictions.get("1_week", []):
        for region in pred.get("regions", []):
            hotspot_countries.add(region)

    return jsonify(
        {
            "sentiment_map": sentiment_map,
            "conflict_map": conflict_map,
            "economic_map": econ_map,
            "hotspot_countries": list(hotspot_countries),
            "trends": ingestion.get("trends", [])[:15],
        }
    )


@geo_bp.route("/market")
def market_data():
    ingestion = get_ingestion_state()
    return jsonify(
        {
            "market": ingestion.get("market", {}),
            "crypto": ingestion.get("crypto", {}),
            "last_updated": ingestion.get("last_updated"),
        }
    )


@geo_bp.route("/swarm")
def swarm_data():
    swarm = get_swarm_state()
    breakdown = get_faction_breakdown()
    return jsonify(
        {
            "agent_count": swarm.get("agent_count", 0),
            "round": swarm.get("round", 0),
            "running": swarm.get("running", False),
            "faction_breakdown": breakdown,
            "faction_consensus": swarm.get("faction_consensus", {}),
        }
    )


@geo_bp.route("/debates")
def debates():
    swarm = get_swarm_state()
    debates_list = swarm.get("debates", [])
    # Return last 20 debates, most recent first
    return jsonify(
        {
            "debates": list(reversed(debates_list[-20:])),
            "total": len(debates_list),
        }
    )


@geo_bp.route("/predictions")
def predictions():
    preds = get_predictions()
    return jsonify(preds)


@geo_bp.route("/predictions/history")
def predictions_history():
    limit = request.args.get("limit", 10, type=int)
    history = get_prediction_history(limit=limit)
    return jsonify({"history": history, "count": len(history)})


@geo_bp.route("/news")
def news():
    ingestion = get_ingestion_state()
    news_list = ingestion.get("news", [])
    category = request.args.get("category", None)
    limit = request.args.get("limit", 50, type=int)

    if category:
        news_list = [n for n in news_list if n.get("category") == category]

    return jsonify(
        {
            "news": news_list[:limit],
            "total": len(news_list),
        }
    )


@geo_bp.route("/query", methods=["POST"])
def query():
    """Blocking novel query endpoint."""
    data = request.get_json()
    if not data or not data.get("question"):
        return jsonify({"error": "question field required"}), 400

    question = data["question"].strip()
    if len(question) > 2000:
        return jsonify({"error": "Question too long (max 2000 chars)"}), 400

    try:
        answer = ask_novel_prediction(question)
        return jsonify({"answer": answer, "question": question})
    except Exception as e:
        logger.error(f"Query error: {e}")
        return jsonify({"error": str(e)}), 500


@geo_bp.route("/stocks")
def stocks():
    """Current stock picks + raw technical data."""
    picks = get_stock_picks()
    stock_state = get_stock_state()
    market_swarm = get_market_swarm_state()
    return jsonify(
        {
            "picks": picks.get("picks", []),
            "market_regime": picks.get("market_regime", ""),
            "macro_notes": picks.get("macro_notes", ""),
            "generated_at": picks.get("generated_at"),
            "round": picks.get("round", 0),
            "market_swarm": {
                "agent_count": market_swarm.get("agent_count", 0),
                "round": market_swarm.get("round", 0),
                "faction_bias": get_faction_bias_summary(),
            },
            "data_updated": stock_state.get("last_updated"),
            "ticker_count": len(stock_state.get("stocks", {})),
        }
    )


@geo_bp.route("/stocks/raw")
def stocks_raw():
    """Raw technical data for all tickers — for advanced users."""
    stock_state = get_stock_state()
    stocks = stock_state.get("stocks", {})
    ticker = request.args.get("ticker")
    if ticker:
        data = stocks.get(ticker.upper())
        if not data:
            return jsonify({"error": f"{ticker} not found"}), 404
        return jsonify(data)
    # Return summary (no history arrays — too large)
    summary = {}
    for t, d in stocks.items():
        summary[t] = {k: v for k, v in d.items() if k != "history"}
    return jsonify({"stocks": summary, "count": len(summary)})


@geo_bp.route("/stocks/history")
def stocks_history():
    limit = request.args.get("limit", 5, type=int)
    return jsonify({"history": get_stock_pick_history(limit), "count": limit})


@geo_bp.route("/stocks/debates")
def stocks_debates():
    market_swarm = get_market_swarm_state()
    return jsonify(
        {
            "debates": list(reversed(market_swarm.get("debates", [])[-20:])),
            "consensus": market_swarm.get("consensus", {}),
        }
    )


@geo_bp.route("/query/stream")
def query_stream():
    """SSE streaming novel query endpoint."""
    question = request.args.get("question", "").strip()
    if not question:
        return jsonify({"error": "question parameter required"}), 400

    def generate():
        try:
            for token in ask_novel_prediction_stream(question):
                # SSE format
                yield f"data: {json.dumps({'token': token})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )

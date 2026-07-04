"""Flask app: JSON API + serves the React frontend.

Endpoints
---------
GET  /                     the React app
POST /api/equity           run an equity calculation
POST /api/range/expand     validate a range string, return grid weights
GET  /api/cache            cache stats
"""

from __future__ import annotations

from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from .cache import EquityCache, make_key
from .cards import cards_from_str, cards_to_str
from .equity import EquityError, calculate_equity
from .ranges import RangeError, parse_range, range_matrix

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def create_app(cache_path: str = "equity_cache.db") -> Flask:
    app = Flask(__name__, static_folder=None)
    cache = EquityCache(cache_path)

    @app.get("/")
    def index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.post("/api/range/expand")
    def expand():
        data = request.get_json(silent=True) or {}
        text = (data.get("range") or "").strip()
        try:
            combos = parse_range(text)
        except RangeError as e:
            return jsonify({"ok": False, "error": str(e)}), 400
        return jsonify({
            "ok": True,
            "combos": len(combos),
            "matrix": range_matrix(combos),
        })

    @app.post("/api/equity")
    def equity():
        data = request.get_json(silent=True) or {}
        ranges = data.get("players") or []
        mode = data.get("mode", "auto")
        trials = int(data.get("trials", 100_000))
        trials = max(1_000, min(trials, 2_000_000))
        try:
            board = cards_from_str(data.get("board", "") or "")
            dead = cards_from_str(data.get("dead", "") or "")
        except ValueError as e:
            return jsonify({"ok": False, "error": str(e)}), 400

        try:
            key = make_key(ranges, board, dead, mode, trials)
            cached = cache.get(key)
            if cached is not None:
                cached["cached"] = True
                return jsonify(cached)

            result = calculate_equity(
                ranges, board=board, dead=dead, mode=mode, trials=trials
            )
        except (RangeError, EquityError, ValueError) as e:
            return jsonify({"ok": False, "error": str(e)}), 400

        payload = result.to_dict()
        payload["ok"] = True
        payload["board"] = cards_to_str(board)
        payload["cached"] = False
        cache.put(key, payload)
        return jsonify(payload)

    @app.get("/api/cache")
    def cache_stats():
        return jsonify(cache.stats())

    return app

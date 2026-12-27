"""Flask entrypoint for the OSENT Search web interface."""

import logging
import os
import time

from flask import Flask, jsonify, render_template, request

from osent import core

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("osent.app")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
app.config["JSON_SORT_KEYS"] = False

QUERIES_PER_MINUTE = 30
_query_log = []


def _rate_limited():
    now = time.time()
    while _query_log and now - _query_log[0] > 60:
        _query_log.pop(0)
    return len(_query_log) >= QUERIES_PER_MINUTE


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/types")
def types():
    return jsonify({"types": core.SEARCH_TYPES})


@app.route("/api/search", methods=["POST"])
def search():
    payload = request.get_json(silent=True) or {}
    query = str(payload.get("query", "")).strip()
    search_type = str(payload.get("type", "")).strip()

    if not query:
        return jsonify({"error": "empty_query", "message": "query must not be empty"}), 400
    if not search_type:
        search_type = core.detect_type(query)
    if search_type not in core.MODULES:
        return jsonify({"error": "unknown_type", "message": f"unknown search type: {search_type!r}"}), 400

    if _rate_limited():
        return jsonify({"error": "rate_limited", "message": "too many queries; wait a minute"}), 429
    _query_log.append(time.time())

    region = str(payload.get("region", "")).strip() or None
    logger.info("search type=%s query=%s", search_type, query)
    result = core.run(search_type, query, region=region)
    status_code = 400 if result.get("error") in ("empty_query", "unknown_type", "invalid_input") else 200
    return jsonify({"type": search_type, "query": query, "result": result}), status_code


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(
        host=os.environ.get("OSENT_HOST", "127.0.0.1"),
        port=int(os.environ.get("OSENT_PORT", "5000")),
        debug=os.environ.get("OSENT_DEBUG", "").lower() in ("1", "true", "yes"),
    )

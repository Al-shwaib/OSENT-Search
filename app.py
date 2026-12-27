"""Flask entrypoint for the OSENT Search web interface."""

import json
import logging
import os
import time
from collections import defaultdict, deque

from flask import Flask, jsonify, render_template, request, Response

from osent import core
from osent.modules import username as username_module

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("osent.app")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

QUERIES_PER_MINUTE = 30
_recent_queries = defaultdict(deque)


def _rate_limited(client_key):
    now = time.time()
    window = _recent_queries[client_key]
    while window and now - window[0] > 60:
        window.popleft()
    return len(window) >= QUERIES_PER_MINUTE


def _register_query(client_key):
    _recent_queries[client_key].append(time.time())


def _client_key():
    return request.headers.get("X-Forwarded-For", request.remote_addr or "unknown")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/types")
def types():
    return jsonify({"types": core.SEARCH_TYPES})


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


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

    if _rate_limited(_client_key()):
        return jsonify({"error": "rate_limited", "message": "too many queries; wait a minute"}), 429
    _register_query(_client_key())

    region = str(payload.get("region", "")).strip() or None
    logger.info("search type=%s query=%s", search_type, query)
    result = core.run(search_type, query, region=region)
    status_code = 400 if result.get("error") in ("empty_query", "unknown_type", "invalid_input") else 200
    return jsonify({"type": search_type, "query": query, "result": result}), status_code


@app.route("/api/search/stream", methods=["POST"])
def search_stream():
    """Server-Sent Events stream: one event per platform check, then a summary."""
    payload = request.get_json(silent=True) or {}
    query = str(payload.get("query", "")).strip()
    search_type = str(payload.get("type", "")).strip() or core.detect_type(query)

    if not query:
        return jsonify({"error": "empty_query", "message": "query must not be empty"}), 400
    if search_type not in ("username", "person"):
        return jsonify({"error": "unsupported", "message": "streaming is available for username and person searches"}), 400
    if not core.validators.is_valid_username(query):
        return jsonify({"error": "invalid_username", "message": f"not a valid username: {query!r}"}), 400

    if _rate_limited(_client_key()):
        return jsonify({"error": "rate_limited", "message": "too many queries; wait a minute"}), 429
    _register_query(_client_key())

    logger.info("stream search type=%s query=%s", search_type, query)

    def generate():
        if search_type == "person":
            yield _sse("summary", {"type": "person", "query": query, "result": core.run("person", query)})
            return
        yield _sse("start", {"type": "username", "query": query, "total_sites": len(username_module.sites.SITES)})
        for event in username_module.scan_stream(query):
            yield _sse(event["event"], event["data"])

    return Response(generate(), mimetype="text/event-stream")


def _sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


if __name__ == "__main__":
    app.run(
        host=os.environ.get("OSENT_HOST", "127.0.0.1"),
        port=int(os.environ.get("OSENT_PORT", "5000")),
        debug=os.environ.get("OSENT_DEBUG", "").lower() in ("1", "true", "yes"),
    )

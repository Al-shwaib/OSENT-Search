"""Shared HTTP utilities: session, retries, timeouts, concurrency."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger("osent.http")

DEFAULT_TIMEOUT = (5, 15)
MAX_WORKERS = 12
RATE_LIMIT_DELAY = 0.5

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

_session_local = threading.local()


def get_session():
    """Return a thread-local requests session with retry policies."""
    session = getattr(_session_local, "session", None)
    if session is None:
        session = requests.Session()
        retry = Retry(
            total=2,
            backoff_factor=0.3,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET", "HEAD", "POST"}),
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=20, pool_maxsize=20)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        session.headers.update({
            "User-Agent": _USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9",
        })
        _session_local.session = session
    return session


def fetch(url, method="GET", **kwargs):
    """Perform an HTTP request and return a normalized response dict.

    Never raises for network/HTTP problems; errors are reported in the
    result so a single failing source cannot break a whole search.
    """
    kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
    session = get_session()
    try:
        response = session.request(method, url, **kwargs)
    except requests.RequestException as exc:
        logger.debug("Request to %s failed: %s", url, exc)
        return {"ok": False, "error": "network", "message": str(exc), "status": None, "text": "", "json": None}
    data = None
    if "json" in response.headers.get("Content-Type", ""):
        try:
            data = response.json()
        except ValueError:
            data = None
    return {
        "ok": 200 <= response.status_code < 400,
        "status": response.status_code,
        "text": response.text,
        "json": data,
        "headers": dict(response.headers),
        "error": "rate_limited" if response.status_code == 429 else None,
        "message": "" if response.status_code < 400 else f"HTTP {response.status_code}",
    }


def run_concurrent(func, items, max_workers=MAX_WORKERS, delay=RATE_LIMIT_DELAY):
    """Run func over items concurrently with a small stagger to stay polite.

    Returns a list of results in the same order as items. Exceptions are
    captured as {"error": ...} entries.
    """
    results = [None] * len(items)

    def _run(index, item):
        if index > 0 and delay:
            time.sleep(delay * (index % max_workers))
        try:
            return func(item)
        except Exception as exc:  # noqa: BLE001 - never let one site kill the scan
            logger.debug("Task %s failed: %s", item, exc)
            return {"error": "unexpected", "message": str(exc)}

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_run, i, item): i for i, item in enumerate(items)}
        for future, index in futures.items():
            results[index] = future.result()

    return results

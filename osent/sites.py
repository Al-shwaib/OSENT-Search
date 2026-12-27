"""Declarative site definitions for username/person scans.

Sites are defined in ``sites.json`` so contributors can add platforms
without touching Python code. Each site declares how to build a profile
URL and how to decide whether the account exists:

- ``probe``: a JSON API check (``json_key``, ``json_list``,
  ``json_key_path``) used where HTML pages are unreliable.
- ``fingerprint``: require the username to appear in the page body before
  reporting ``found`` — cuts false positives on login-wall pages.
- ``not_found_status`` / ``not_found_text``: markers for "account absent".
- ``requires_login``: the platform blocks anonymous checks; reported as
  ``error`` with an explanatory message instead of a false "found".
"""

import json
import logging
import os
from urllib.parse import quote

logger = logging.getLogger("osent.sites")

_SITES_FILE = os.path.join(os.path.dirname(__file__), "sites.json")

with open(_SITES_FILE, encoding="utf-8") as _fh:
    SITES = json.load(_fh)

SITES_BY_NAME = {site["name"]: site for site in SITES}

LOGIN_REQUIRED_MESSAGE = "the platform blocks anonymous checks; manual review needed"


def build_url(template, username):
    """Fill a site URL template with a quoted username."""
    return template.replace("{u}", quote(username))


def check_site(site, username, fetch_func):
    """Evaluate one site definition for a username.

    Returns a result dict with status: found / not_found / error /
    rate_limited, mirroring Holehe's per-module schema.
    """
    base = {"name": site["name"], "category": site["category"]}

    if site.get("requires_login"):
        return {
            **base,
            "status": "error",
            "url": build_url(site["url"], username),
            "message": LOGIN_REQUIRED_MESSAGE,
        }

    probe = site.get("probe")
    if probe:
        return _check_probe(site, probe, username, fetch_func)
    return _check_html(site, username, fetch_func)


def _check_probe(site, probe, username, fetch_func):
    base = {"name": site["name"], "category": site["category"]}
    profile_url = build_url(site["url"], username)
    response = fetch_func(build_url(probe["url"], username))

    if response.get("error") == "rate_limited":
        return {**base, "status": "rate_limited", "url": profile_url}
    if response["status"] is None:
        return {**base, "status": "error", "url": profile_url, "message": response.get("message", "")}
    if response["status"] in site.get("not_found_status", []) or response["status"] == 404:
        return {**base, "status": "not_found", "url": profile_url}

    if not response["ok"] or not isinstance(response["json"], (dict, list)):
        return {**base, "status": "error", "url": profile_url, "message": response.get("message", "")}

    found = _probe_found(probe, response["json"])
    return {**base, "status": "found" if found else "not_found", "url": profile_url}


def _probe_found(probe, data):
    probe_type = probe["type"]
    if probe_type == "json_list":
        return isinstance(data, list) and len(data) > 0
    if probe_type == "json_key":
        return isinstance(data, dict) and bool(data.get(probe["present_key"]))
    if probe_type == "json_key_path":
        node = data
        for key in probe["path"]:
            node = (node or {}).get(key) if isinstance(node, dict) else None
        if not isinstance(node, list) or not node:
            return False
        return probe["missing_key"] not in node[0]
    logger.warning("Unknown probe type: %s", probe_type)
    return False


def _check_html(site, username, fetch_func):
    base = {"name": site["name"], "category": site["category"]}
    profile_url = build_url(site["url"], username)
    response = fetch_func(profile_url)

    if response.get("error") == "rate_limited":
        return {**base, "status": "rate_limited", "url": profile_url}
    if response["status"] is None:
        return {**base, "status": "error", "url": profile_url, "message": response.get("message", "")}

    status = response["status"]
    if status in site.get("error_status", []) or status in site.get("not_found_status", []):
        return {**base, "status": "not_found", "url": profile_url}
    if status >= 400:
        return {**base, "status": "error", "url": profile_url, "message": f"HTTP {status}"}

    text = response.get("text", "")
    markers = list(site.get("error_text") or []) + list(site.get("not_found_text") or [])
    if any(marker.lower() in text.lower() for marker in markers):
        return {**base, "status": "not_found", "url": profile_url}

    if site.get("fingerprint") and username.lower() not in text.lower():
        return {**base, "status": "error", "url": profile_url, "message": "no confirming fingerprint in page"}

    return {**base, "status": "found", "url": profile_url}

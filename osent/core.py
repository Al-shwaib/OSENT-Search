"""Core dispatcher: validate input and route it to the right module."""

import logging
import re

from osent import validators
from osent.modules import (
    bitcoin,
    company,
    email as email_module,
    ip as ip_module,
    ipv6 as ipv6_module,
    mac as mac_module,
    person,
    phone,
    username,
    website,
)

logger = logging.getLogger("osent.core")

MODULES = {
    "email": email_module,
    "phone": phone,
    "person": person,
    "mac": mac_module,
    "ip": ip_module,
    "bitcoin": bitcoin,
    "ipv6": ipv6_module,
    "username": username,
    "website": website,
    "company": company,
}

SEARCH_TYPES = sorted(MODULES)


def detect_type(query):
    """Best-effort auto-detection of the query type."""
    query = query.strip()
    if validators.is_valid_email(query):
        return "email"
    if validators.is_valid_mac(query):
        return "mac"
    if validators.is_valid_btc(query):
        return "bitcoin"
    if validators.is_valid_ipv6(query):
        return "ipv6"
    if validators.is_valid_ipv4(query):
        return "ip"
    digits = re.sub(r"[^0-9]", "", query)
    if query.startswith(("+", "00")) and 8 <= len(digits) <= 15:
        return "phone"
    if " " in query.strip():
        return "person"
    if "." in query and validators.is_valid_username(query):
        return "website"
    if validators.is_valid_username(query):
        return "username"
    if "." in query:
        return "website"
    return "person"


def run(search_type, query, region=None):
    """Run a search. Returns a dict result or an error dict."""
    if not query or not str(query).strip():
        return {"error": "empty_query", "message": "query must not be empty"}
    if search_type not in MODULES:
        return {"error": "unknown_type", "message": f"unknown search type: {search_type!r}"}

    module = MODULES[search_type]
    try:
        if search_type == "phone":
            result = module.scan(query, region=region)
        else:
            result = module.scan(query)
    except Exception as exc:  # noqa: BLE001 - report, never crash the API
        logger.exception("Search %s/%s failed", search_type, query)
        return {"error": "module_failure", "message": str(exc)}
    return result

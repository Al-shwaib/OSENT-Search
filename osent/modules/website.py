"""Website reconnaissance: WHOIS, headers, robots.txt, tech leads."""

import re

import whois as python_whois
from bs4 import BeautifulSoup

from osent.http import fetch

SECURITY_HEADERS = [
    "strict-transport-security",
    "content-security-policy",
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
]


def scan(site):
    url = site if site.startswith(("http://", "https://")) else f"https://{site}"
    host = re.sub(r"^https?://", "", url).split("/")[0].split(":")[0]

    result = {"input": site, "url": url, "host": host}

    response = fetch(url, method="GET")
    if response["status"] is None:
        result["status"] = "error"
        result["message"] = response["message"]
        result["https"] = None
        return result

    result["https"] = url.startswith("https://")
    result["status_code"] = response["status"]
    result["server"] = None
    result["title"] = None
    result["security_headers"] = {}
    result["missing_security_headers"] = []
    result["emails"] = []
    result["login_pages"] = []

    if response["ok"]:
        result["status"] = "found"
        result["server"] = response["headers"].get("Server")
        for name in SECURITY_HEADERS:
            if name in response["headers"]:
                result["security_headers"][name] = response["headers"][name]
            else:
                result["missing_security_headers"].append(name)
        soup = BeautifulSoup(response["text"], "html.parser")
        if soup.title and soup.title.string:
            result["title"] = soup.title.string.strip()
        result["emails"] = sorted(set(re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", response["text"])))[:10]
        login_keywords = ("login", "signin", "sign-in", "admin", "portal", "dashboard")
        links = {a.get("href", "") for a in soup.find_all("a", href=True)}
        result["login_pages"] = sorted(
            {
                link
                for link in links
                if link and any(k in link.lower() for k in login_keywords)
            }
        )[:10]
    else:
        result["status"] = "error" if response["status"] >= 400 else "redirect"
        result["message"] = response.get("message", "")

    result["robots_txt"] = _fetch_robots(host, url)
    result["whois"] = _whois(host)
    return result


def _fetch_robots(host, base_url):
    response = fetch(f"{base_url.rstrip('/')}/robots.txt")
    if not response["ok"]:
        return {"status": "not_found" if response["status"] else "error"}
    entries = [ln.strip() for ln in response["text"].splitlines() if ln.strip().startswith(("Disallow", "Allow", "Sitemap"))]
    return {"status": "found", "entries": entries[:30]}


def _whois(host):
    try:
        data = python_whois.whois(host)
    except Exception as exc:  # noqa: BLE001 - whois raises many formats
        return {"status": "error", "message": str(exc)}
    if not data or not getattr(data, "domain_name", None):
        return {"status": "not_found"}

    def _pick(value):
        if isinstance(value, list):
            return str(value[0]) if value else None
        return str(value) if value else None

    return {
        "status": "found",
        "domain_name": _pick(data.domain_name),
        "registrar": _pick(data.registrar),
        "creation_date": _pick(data.creation_date),
        "expiration_date": _pick(data.expiration_date),
        "name_servers": [str(ns).lower() for ns in (data.name_servers or [])][:6],
        "emails": sorted({str(e) for e in (data.emails or [])})[:10],
        "organization": _pick(data.org),
        "country": _pick(data.country),
    }

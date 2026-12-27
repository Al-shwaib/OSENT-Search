"""IPv6 lookup: geolocation, ISP, and scope/structure analysis."""

import ipaddress

from osent import validators
from osent.http import fetch

IP_API_URL = "http://ip-api.com/json/{ip}?fields=66846719"


def scan(ip, fetch_func=None):
    fetch_func = fetch_func or fetch
    if not validators.is_valid_ipv6(ip):
        return {"error": "invalid_ipv6", "message": f"not a valid IPv6 address: {ip!r}"}

    address = ipaddress.IPv6Address(ip)
    scope = "global"
    if address.is_loopback:
        scope = "loopback"
    elif address.is_link_local:
        scope = "link-local"
    elif address.is_multicast:
        scope = "multicast"
    elif address.is_private:
        scope = "unique-local (private)"
    elif address.is_unspecified:
        scope = "unspecified"

    network_info = {
        "expanded": str(address.exploded),
        "compressed": str(address.compressed),
        "scope": scope,
        "is_teredo": address.teredo is not None,
        "ipv4_mapped": str(address.ipv4_mapped) if address.ipv4_mapped else None,
        "sixto4": str(address.sixtofour) if address.sixtofour else None,
        "network_class": _network_class(address),
    }

    response = fetch_func(IP_API_URL.format(ip=ip))
    geo = None
    if response["ok"] and response["json"]:
        data = response["json"]
        geo = {
            "country": data.get("country"),
            "country_code": data.get("countryCode"),
            "region": data.get("regionName"),
            "city": data.get("city"),
            "lat": data.get("lat"),
            "lon": data.get("lon"),
            "timezone": data.get("timezone"),
            "isp": data.get("isp"),
            "organization": data.get("org"),
            "as_number": data.get("as"),
        }
    elif response["status"] is not None:
        geo = {"status": "error", "message": response.get("message", "lookup failed")}

    return {
        "ip": ip,
        "status": "found" if geo and "country" in geo else "partial",
        "network": network_info,
        "geolocation": geo,
        "reputation_links": [
            {"source": "VirusTotal", "url": f"https://www.virustotal.com/gui/ip-address/{ip}"},
            {"source": "Shodan", "url": f"https://www.shodan.io/host/{ip}"},
        ],
    }


def _network_class(address):
    top = int(address) >> 48
    if (top >> 13) == 0b001:
        return "Global Unicast (2000::/3)"
    return None

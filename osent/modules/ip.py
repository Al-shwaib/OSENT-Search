"""IP address lookup: geolocation, ISP, and basic reputation leads."""

from osent import validators
from osent.http import fetch

IP_API_URL = "http://ip-api.com/json/{ip}?fields=66846719"
ABUSEIPDB_URL = "https://www.abuseipdb.com/check/{ip}"


def scan(ip, fetch_func=None):
    fetch_func = fetch_func or fetch
    if not validators.is_valid_ipv4(ip):
        return {"error": "invalid_ip", "message": f"not a valid IPv4 address: {ip!r}"}

    response = fetch_func(IP_API_URL.format(ip=ip))
    if response["status"] is None:
        return {"ip": ip, "status": "error", "message": response["message"]}
    if response.get("error") == "rate_limited":
        return {"ip": ip, "status": "rate_limited", "message": "ip-api.com rate limit reached"}
    if not response["ok"] or not response["json"]:
        return {"ip": ip, "status": "error", "message": response.get("message", "lookup failed")}

    data = response["json"]
    return {
        "ip": ip,
        "status": "found",
        "country": data.get("country"),
        "country_code": data.get("countryCode"),
        "region": data.get("regionName"),
        "city": data.get("city"),
        "zipcode": data.get("zip"),
        "lat": data.get("lat"),
        "lon": data.get("lon"),
        "timezone": data.get("timezone"),
        "isp": data.get("isp"),
        "organization": data.get("org"),
        "as_number": data.get("as"),
        "as_name": data.get("asname"),
        "reverse_dns": data.get("reverse") if data.get("reverse") not in (None, "") else None,
        "mobile": data.get("mobile"),
        "proxy": data.get("proxy"),
        "hosting": data.get("hosting"),
        "reputation_links": [
            {"source": "AbuseIPDB", "url": ABUSEIPDB_URL.format(ip=ip)},
            {"source": "VirusTotal", "url": f"https://www.virustotal.com/gui/ip-address/{ip}"},
            {"source": "Shodan", "url": f"https://www.shodan.io/host/{ip}"},
        ],
    }

"""MAC address lookup: vendor identification."""

from osent import validators
from osent.http import fetch

MACVENDORS_URL = "https://api.macvendors.com/{mac}"
WIRESHARK_URL = "https://www.wireshark.org/tools/oui-lookup.html?action=oui-search&mac={mac}"


def scan(address):
    if not validators.is_valid_mac(address):
        return {"error": "invalid_mac", "message": f"not a valid MAC address: {address!r}"}

    response = fetch(MACVENDORS_URL.format(mac=address))
    if response.get("error") == "rate_limited":
        return {
            "address": address,
            "status": "rate_limited",
            "message": "macvendors API rate limit reached; retry shortly",
            "manual_lookup": WIRESHARK_URL.format(mac=address),
        }
    if response["status"] is None:
        return {"address": address, "status": "error", "message": response["message"]}

    if response["ok"]:
        vendor = response["text"].strip()
        if vendor and "no result" not in vendor.lower():
            return {
                "address": address,
                "status": "found",
                "vendor": vendor,
                "oui": address.replace("-", ":")[:8].upper(),
                "manual_lookup": WIRESHARK_URL.format(mac=address),
            }
        return {
            "address": address,
            "status": "not_found",
            "message": "no vendor registered for this OUI",
            "oui": address.replace("-", ":")[:8].upper(),
            "manual_lookup": WIRESHARK_URL.format(mac=address),
        }
    return {
        "address": address,
        "status": "error",
        "message": response["message"],
        "manual_lookup": WIRESHARK_URL.format(mac=address),
    }

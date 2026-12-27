"""Company search: Clearbit name autocomplete, domain leads, WHOIS."""

from urllib.parse import quote

from osent.http import fetch
from osent.modules import website as website_module

CLEARBIT_AUTOCOMPLETE = "https://autocomplete.clearbit.com/v1/companies/suggest?query={query}"
OPENCORPORATES_SEARCH = "https://opencorporates.com/companies?q={query}"


def scan(company):
    query = company.strip()
    if not query:
        return {"error": "invalid", "message": "empty company name"}

    response = fetch(CLEARBIT_AUTOCOMPLETE.format(query=quote(query)))
    matches = []
    if response["ok"] and isinstance(response["json"], list):
        for item in response["json"][:10]:
            matches.append({
                "name": item.get("name"),
                "domain": item.get("domain"),
                "logo": item.get("logo"),
            })

    enriched = []
    for match in matches:
        entry = dict(match)
        if match.get("domain"):
            whois_info = website_module._whois(match["domain"])
            entry["whois"] = {k: v for k, v in whois_info.items() if k in ("status", "registrar", "creation_date", "organization", "country", "emails")}
        enriched.append(entry)

    return {
        "company": company,
        "status": "found" if enriched else "not_found",
        "matches": enriched,
        "registry_links": [
            {"source": "OpenCorporates", "url": OPENCORPORATES_SEARCH.format(query=quote(query))},
            {"source": "LinkedIn", "url": f"https://www.linkedin.com/search/results/companies/?keywords={quote(query)}"},
            {"source": "Crunchbase", "url": f"https://www.crunchbase.com/textsearch?q={quote(query)}"},
        ],
    }

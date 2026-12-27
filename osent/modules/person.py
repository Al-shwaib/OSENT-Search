"""Person search: aggregate username-scan results plus Google/Gravatar leads."""

from urllib.parse import quote_plus

from osent.modules import username as username_module


def scan(name):
    """Look up a person name by deriving candidate usernames and scanning."""
    base = name.strip().lower()
    if not base:
        return {"error": "invalid", "message": "empty name"}
    tokens = [t for t in base.replace(".", " ").split() if t]
    if not tokens:
        return {"error": "invalid", "message": "no usable tokens in name"}
    candidates = set()
    if len(tokens) >= 2:
        first, last = tokens[0], tokens[-1]
        candidates.update({first + last, first + "." + last, first + "_" + last, first[0] + last, first + last[0]})
    else:
        candidates.add(tokens[0])

    candidate_results = {}
    for candidate in sorted(candidates):
        candidate_results[candidate] = username_module.scan(candidate)

    all_found = []
    for candidate, result in candidate_results.items():
        for entry in result["results"]:
            if entry.get("status") == "found":
                all_found.append({**entry, "derived_username": candidate})

    search_links = [
        {
            "engine": "Google",
            "url": f"https://www.google.com/search?q=%22{quote_plus(name)}%22",
        },
        {
            "engine": "Bing",
            "url": f"https://www.bing.com/search?q=%22{quote_plus(name)}%22",
        },
        {
            "engine": "DuckDuckGo",
            "url": f"https://duckduckgo.com/?q=%22{quote_plus(name)}%22",
        },
        {
            "engine": "LinkedIn",
            "url": f"https://www.linkedin.com/search/results/all/?keywords={quote_plus(name)}",
        },
    ]

    return {
        "name": name,
        "derived_usernames": sorted(candidates),
        "found_count": len(all_found),
        "found": all_found,
        "search_links": search_links,
    }

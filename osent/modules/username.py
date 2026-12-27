"""Username search across platforms (Sherlock-style, streaming)."""

from concurrent.futures import ThreadPoolExecutor, as_completed

from osent import sites
from osent.http import fetch


def scan_stream(username):
    """Yield per-site results as they complete, then a final summary."""
    results = []

    def _check(site):
        return sites.check_site(site, username, fetch)

    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = [pool.submit(_check, site) for site in sites.SITES]
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            yield {"event": "site", "data": result}

    found = [r for r in results if r.get("status") == "found"]
    summary = {
        "username": username,
        "total_checked": len(results),
        "found_count": len(found),
        "results": sorted(results, key=lambda r: (r.get("status") != "found", r["name"].lower())),
    }
    yield {"event": "summary", "data": summary}


def scan(username):
    """Scan all declared sites for the given username (collects the stream)."""
    summary = None
    for event in scan_stream(username):
        if event["event"] == "summary":
            summary = event["data"]
    return summary

"""Username search across platforms (Sherlock-style)."""

from osent import sites
from osent.http import fetch, run_concurrent


def scan(username):
    """Scan all declared sites for the given username."""
    results = run_concurrent(
        lambda site: sites.check_site(site, username, fetch),
        sites.SITES,
    )
    found = [r for r in results if r.get("status") == "found"]
    return {
        "username": username,
        "total_checked": len(results),
        "found_count": len(found),
        "results": sorted(results, key=lambda r: (r.get("status") != "found", r["name"].lower())),
    }

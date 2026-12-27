"""Declarative site definitions for username/person scans.

Sherlock/WhatsMyName style: each site declares how to build a profile URL
and how to decide whether the account exists (status code and/or text
markers that indicate "not found").
"""

from urllib.parse import quote

SITES = [
    {
        "name": "GitHub",
        "category": "development",
        "url": "https://github.com/{u}",
        "error_status": 404,
    },
    {
        "name": "GitLab",
        "category": "development",
        "url": "https://gitlab.com/{u}",
        "error_status": [],
        "error_text": ["Page not found", "Sign in to GitLab"],
        "request_headers": {"Accept": "application/json"},
        "json_url": "https://gitlab.com/api/v4/users?username={u}",
        "json_probe": list,
    },
    {
        "name": "Reddit",
        "category": "social",
        "url": "https://www.reddit.com/user/{u}",
        "json_url": "https://www.reddit.com/user/{u}/about.json",
        "error_status": [404],
        "error_text": ["page not found"],
    },
    {
        "name": "Instagram",
        "category": "social",
        "url": "https://www.instagram.com/{u}/",
        "error_status": [404],
        "error_text": ["Sorry, this page isn't available"],
    },
    {
        "name": "TikTok",
        "category": "social",
        "url": "https://www.tiktok.com/@{u}",
        "error_status": [],
        "error_text": ["Couldn't find this account"],
    },
    {
        "name": "Steam",
        "category": "gaming",
        "url": "https://steamcommunity.com/id/{u}",
        "error_text": ["The specified profile could not be found"],
    },
    {
        "name": "SoundCloud",
        "category": "music",
        "url": "https://soundcloud.com/{u}",
        "error_text": ["We can't find that user", "can’t find that user"],
    },
    {
        "name": "Telegram",
        "category": "messaging",
        "url": "https://t.me/{u}",
        "not_found_text": ["<tgme_page_not_found>"],
    },
    {
        "name": "X (Twitter)",
        "category": "social",
        "url": "https://x.com/{u}",
        "error_status": [],
        "error_text": [],
    },
    {
        "name": "Pinterest",
        "category": "social",
        "url": "https://www.pinterest.com/{u}/",
        "error_status": [404],
    },
    {
        "name": "Vimeo",
        "category": "video",
        "url": "https://vimeo.com/{u}",
        "error_text": ["404 Not Found"],
    },
    {
        "name": "Behance",
        "category": "design",
        "url": "https://www.behance.net/{u}",
        "error_status": [404],
    },
    {
        "name": "Docker Hub",
        "category": "development",
        "url": "https://hub.docker.com/u/{u}",
        "error_status": [404],
    },
    {
        "name": "Keybase",
        "category": "security",
        "url": "https://keybase.io/{u}",
        "json_url": "https://keybase.io/_/api/1.0/user/lookup.json?username={u}",
        "json_probe_key": "them",
    },
    {
        "name": "Spotify",
        "category": "music",
        "url": "https://open.spotify.com/user/{u}",
        "error_status": [404, 500],
    },
    {
        "name": "Medium",
        "category": "blogging",
        "url": "https://medium.com/@{u}",
        "error_status": [404],
    },
    {
        "name": "YouTube",
        "category": "video",
        "url": "https://www.youtube.com/@{u}",
        "error_status": [404],
    },
    {
        "name": "Wikipedia",
        "category": "reference",
        "json_url": "https://en.wikipedia.org/w/api.php?action=query&list=users&ususers={u}&format=json",
        "json_probe_key_path": ("query", "users"),
        "json_probe_check": lambda users: users and "missing" not in users[0],
        "url": "https://en.wikipedia.org/wiki/User:{u}",
    },
    {
        "name": "HackerNews",
        "category": "news",
        "url": "https://news.ycombinator.com/user?id={u}",
        "error_text": ["No such user."],
    },
    {
        "name": "Roblox",
        "category": "gaming",
        "json_url": "https://www.roblox.com/users/profile?username={u}",
    },
    {
        "name": "Flickr",
        "category": "photos",
        "url": "https://www.flickr.com/people/{u}",
        "error_status": [404],
    },
    {
        "name": "Slideshare",
        "category": "reference",
        "url": "https://www.slideshare.net/{u}",
        "error_status": [404],
    },
    {
        "name": "Bitbucket",
        "category": "development",
        "url": "https://bitbucket.org/{u}/",
        "error_status": [404],
    },
    {
        "name": "Buzzfeed",
        "category": "news",
        "url": "https://www.buzzfeed.com/{u}",
        "error_status": [404],
    },
    {
        "name": "Patreon",
        "category": "funding",
        "url": "https://www.patreon.com/{u}",
        "error_status": [404],
    },
    {
        "name": "Linktree",
        "category": "social",
        "json_url": "https://linktr.ee/overview/profiles/{u}/anonymous",
    },
]


def build_url(template, username):
    """Fill a site URL template with a quoted username."""
    return template.replace("{u}", quote(username))


def check_site(site, username, fetch_func):
    """Evaluate one site definition for a username.

    Returns a result dict with status: found / not_found / error /
    rate_limited, mirroring Holehe's per-module schema.
    """
    profile_url = build_url(site.get("url", site.get("json_url", "")), username)

    if "json_url" in site:
        probe_url = build_url(site["json_url"], username)
        response = fetch_func(probe_url)
        if response.get("error") == "rate_limited":
            return {"name": site["name"], "status": "rate_limited", "url": profile_url, "category": site["category"]}
        if not response["ok"]:
            return {"name": site["name"], "status": "error", "url": profile_url, "category": site["category"], "message": response.get("message", "")}
        found = False
        if "json_probe_key" in site:
            found = bool(response["json"] and response["json"].get(site["json_probe_key"]))
        elif "json_probe" in site:
            found = bool(response["json"]) and isinstance(response["json"], site["json_probe"]) and len(response["json"]) > 0
        elif "json_probe_key_path" in site:
            data = response["json"]
            for key in site["json_probe_key_path"]:
                data = (data or {}).get(key)
            found = site["json_probe_check"](data)
        return {
            "name": site["name"],
            "status": "found" if found else "not_found",
            "url": profile_url,
            "category": site["category"],
        }

    response = fetch_func(profile_url)
    if response.get("error") == "rate_limited":
        return {"name": site["name"], "status": "rate_limited", "url": profile_url, "category": site["category"]}
    if response["status"] is None:
        return {"name": site["name"], "status": "error", "url": profile_url, "category": site["category"], "message": response.get("message", "")}

    status = response["status"]
    error_statuses = site.get("error_status", [])
    if isinstance(error_statuses, int):
        error_statuses = [error_statuses]
    if status in error_statuses:
        verdict = "not_found"
    elif status >= 400:
        verdict = "error"
    else:
        text = response.get("text", "")
        markers = list(site.get("error_text") or []) + list(site.get("not_found_text") or [])
        if any(marker.lower() in text.lower() for marker in markers):
            verdict = "not_found"
        else:
            verdict = "found"
    return {"name": site["name"], "status": verdict, "url": profile_url, "category": site["category"]}

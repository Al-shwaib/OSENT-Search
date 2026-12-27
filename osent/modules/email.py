"""Email search: registration traces on public sources."""

import hashlib

from osent import validators
from osent.http import fetch

GRAVATAR_BASE = "https://www.gravatar.com/avatar/{}?d=404"
GITHUB_COMMIT_SEARCH = "https://github.com/search?q={}&type=commits"
GITHUB_USER_API = "https://api.github.com/search/users?q={}+in%3Aemail"
WIKILEAKS_SEARCH = "https://search.wikileaks.org/?q={}"


def _gravatar(email):
    digest = hashlib.md5(email.strip().lower().encode()).hexdigest()
    response = fetch(GRAVATAR_BASE.format(digest))
    if response["status"] == 404:
        return {"source": "Gravatar", "status": "not_found"}
    if response["status"] is None:
        return {"source": "Gravatar", "status": "error", "message": response["message"]}
    return {
        "source": "Gravatar",
        "status": "found",
        "url": f"https://www.gravatar.com/{digest}",
    }


def _github(email):
    response = fetch(GITHUB_USER_API.format(email), headers={"Accept": "application/vnd.github+json"})
    if response.get("error") == "rate_limited":
        return {"source": "GitHub", "status": "rate_limited"}
    if not response["ok"] or not response["json"]:
        return {"source": "GitHub", "status": "error", "message": response.get("message", "")}
    users = response["json"].get("items", [])
    if not users:
        return {"source": "GitHub", "status": "not_found"}
    return {
        "source": "GitHub",
        "status": "found",
        "url": users[0]["html_url"],
        "details": [{"login": u["login"], "profile": u["html_url"]} for u in users[:5]],
    }


def scan(email):
    if not validators.is_valid_email(email):
        return {"error": "invalid_email", "message": f"not a valid email: {email!r}"}

    local, _, domain = email.partition("@")
    checks = []
    checks.append(_gravatar(email))
    checks.append(_github(email))
    checks.append({
        "source": "GitHub commit search",
        "status": "link",
        "url": GITHUB_COMMIT_SEARCH.format(email),
        "note": "Manual review: public commits authored with this email",
    })
    checks.append({
        "source": "WikiLeaks search",
        "status": "link",
        "url": WIKILEAKS_SEARCH.format(email),
        "note": "Manual review: WikiLeaks archives mentioning this email",
    })

    # Common breach-visibility trackers that work without API keys.
    checks.append({
        "source": "Have I Been Pwned",
        "status": "link",
        "url": f"https://haveibeenpwned.com/account/{email}",
        "note": "Manual review: breach exposure for this address",
    })

    domain_info = {
        "domain": domain,
        "is_common_provider": domain.split(".")[0] in {
            "gmail", "outlook", "hotmail", "yahoo", "icloud", "protonmail", "proton", "live",
        },
    }

    found = [c for c in checks if c.get("status") == "found"]
    return {
        "email": email,
        "local_part": local,
        "domain": domain,
        "found_count": len(found),
        "checks": checks,
        "domain_info": domain_info,
    }

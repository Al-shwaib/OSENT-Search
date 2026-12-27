# 🔍 OSENT Search | Open Source Intelligence Tool

<div dir="rtl">

## نظرة عامة
OSENT Search هي أداة بحث استخباراتي مفتوح المصدر (OSINT) تتيح جمع المعلومات من مصادر عامة متعددة عبر واجهة ويب عربية سهلة الاستخدام أو واجهة سطر أوامر. تعتمد الأداة على مصادر عامة فقط ولا تخزن أي بيانات.

</div>

---

## 🌟 Overview

OSENT Search looks up emails, phone numbers, usernames, IP/MAC/IPv6 addresses,
Bitcoin wallets, websites, companies, and person names across public data
sources, using only free, key-less APIs and open web pages.

![Interface](img/interface.png)

### ✨ Features

| Search type | What it does |
|---|---|
| **Email** | Gravatar existence, GitHub account linked by email, manual review links (HIBP, WikiLeaks, GitHub commits) |
| **Phone** | Country, carrier, timezones, number type (via `phonenumbers`), WhatsApp/Telegram/Truecaller links |
| **Person** | Derives candidate usernames from a name and scans platforms, plus search-engine leads |
| **Username** | Sherlock-style scan of 26 platforms with concurrent requests and not-found markers |
| **MAC** | Vendor/OUI lookup via macvendors.com |
| **IP (v4)** | Geo, ISP, ASN, reverse DNS, proxy/hosting flags via ip-api.com, reputation links |
| **IPv6** | Scope analysis (global, link-local, 6to4, Teredo, IPv4-mapped) plus geo/ISP lookup |
| **Bitcoin** | Balance, received/sent totals, transaction count and recent txs via Blockstream Esplora, with full checksum validation (base58check + bech32) |
| **Website** | WHOIS, HTTPS, security headers, title, on-page emails, login pages, robots.txt |
| **Company** | Clearbit name→domain autocomplete, WHOIS per match, registry links (OpenCorporates, LinkedIn, Crunchbase) |

Every check returns a uniform schema:

```
status: found | not_found | error | rate_limited
```

A failing or rate-limited source never breaks a whole search.

### 💫 Technical design

- **Resilient HTTP layer** (`osent/http.py`): thread-local `requests` sessions, retries with backoff on 429/5xx, per-request timeouts, realistic User-Agent, and a small per-worker stagger to stay polite.
- **Declarative site definitions** (`osent/sites.json`): each platform declares how to build its profile URL and how to detect "not found" (status codes and/or page-text markers), inspired by Sherlock/WhatsMyName. JSON probes are used where HTML is unreliable (GitLab, Bitbucket, Keybase, Wikipedia, Reddit, Docker Hub). To add a platform, append an entry to `sites.json` — no Python required.
- **False-positive protection**: sites can require a *fingerprint* (the username must appear in the page body) before reporting `found`, which rejects login-wall pages; platforms that block anonymous checks are declared `requires_login` and reported honestly as `error` instead of a false hit.
- **Concurrency**: a bounded `ThreadPoolExecutor` runs all platform checks in parallel and captures per-site errors.
- **Streaming results**: `POST /api/search/stream` emits Server-Sent Events — one event per platform as soon as it resolves, then a summary. The web UI renders results progressively during a username scan.
- **Validation** (`osent/validators.py`): strict input validation, including full Bitcoin base58check and BIP-173/350 bech32 checksums, to prevent false positives before any network call.
- **Flask API** (`app.py`): `GET /`, `GET /api/health`, `GET /api/types`, `POST /api/search`, `POST /api/search/stream` (SSE) — with per-IP rate limiting; errors are returned as structured JSON.
- **CLI** (`cli.py`): same engine as the web app, with `pretty`, `json`, and `csv` output.
- **Web export**: the results header has JSON and CSV download buttons (client-side generation, nothing stored server-side).
- **CI**: GitHub Actions runs the full pytest suite on every push and pull request.

```
osent/
├── core.py          # type detection + dispatch
├── http.py          # session, retries, concurrency
├── sites.json       # declarative platform definitions (editable, no code needed)
├── sites.py         # site checker (probes, fingerprints, markers)
├── validators.py    # input validation (email, MAC, BTC, IP, ...)
└── modules/
    ├── email.py  ├── phone.py  ├── person.py  ├── username.py
    ├── mac.py    ├── ip.py     ├── ipv6.py    ├── bitcoin.py
    ├── website.py └── company.py
```

## 🚀 Getting Started

### Requirements
- Python 3.8+
- Internet connection

### Installation
```bash
git clone https://github.com/Al-shwaib/OSENT-Search.git
cd OSENT-Search
pip install -r requirements.txt
```

### Run the web app
```bash
python app.py
# open http://127.0.0.1:5000
```

Configuration via environment variables: `OSENT_HOST`, `OSENT_PORT`, `OSENT_DEBUG`.

### Use the CLI
```bash
python cli.py <query> [-t TYPE] [-o pretty|json|csv] [--only-found] [--region SA]

# examples
python cli.py 8.8.8.8                          # auto-detects IP lookup
python cli.py torvalds -t username --only-found
python cli.py +966501234567 -t phone
python cli.py user@example.com -t email -o json
python cli.py github.com -t website -o csv
```

### API
```bash
curl -X POST http://127.0.0.1:5000/api/search \
  -H 'Content-Type: application/json' \
  -d '{"query": "torvalds", "type": "username"}'
```

## 🧪 Testing

```bash
pip install -r requirements-dev.txt
pytest tests
```

83 tests cover validators (including Bitcoin checksum vectors), the site
detection logic with mocked HTTP responses (including fingerprint and
login-wall rejection), module parsing, the Flask API (including the SSE
stream endpoint and per-IP rate limiting), and the CLI output formats.

## 🛡️ Privacy & Security

- No API keys or accounts are required; all sources are public.
- Nothing is stored: results live only in the HTTP response.
- Requests are rate limited and staggered to respect target platforms.
- Use this tool only for lawful, authorized research. Respect each
  platform's terms of service and local privacy laws.

## 📝 Contributing

1. Open a new Issue
2. Fork the project
3. Create a feature branch
4. Submit a Pull Request

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

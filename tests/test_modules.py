"""Unit tests for module logic with mocked HTTP responses."""

from unittest import mock

from osent.modules import bitcoin, ip, mac, phone
from osent.sites import check_site


def resp(status=200, text="", json_data=None, error=None, headers=None):
    return {
        "ok": status is not None and 200 <= status < 400,
        "status": status,
        "text": text,
        "json": json_data,
        "headers": headers or {},
        "error": error,
        "message": "" if (status is not None and status < 400) else (f"HTTP {status}" if status is not None else "network error"),
    }


class TestSiteCheck:
    BASE = {"name": "Example", "category": "test", "url": "https://example.com/{u}"}

    def test_found(self):
        site = {**self.BASE, "error_status": [404]}
        result = check_site(site, "alice", lambda url: resp(200, "<html>profile</html>"))
        assert result["status"] == "found"
        assert result["url"] == "https://example.com/alice"

    def test_not_found_status(self):
        site = {**self.BASE, "error_status": [404]}
        result = check_site(site, "alice", lambda url: resp(404))
        assert result["status"] == "not_found"

    def test_not_found_marker(self):
        site = {**self.BASE, "not_found_text": ["Page not found"]}
        result = check_site(site, "alice", lambda url: resp(200, "Page not found"))
        assert result["status"] == "not_found"

    def test_error_status(self):
        result = check_site(self.BASE, "alice", lambda url: resp(500))
        assert result["status"] == "error"

    def test_rate_limited(self):
        result = check_site(self.BASE, "alice", lambda url: resp(429, error="rate_limited"))
        assert result["status"] == "rate_limited"

    def test_network_error(self):
        result = check_site(self.BASE, "alice", lambda url: resp(status=None, error="network"))
        assert result["status"] == "error"

    def test_fingerprint_rejects_login_wall(self):
        site = {**self.BASE, "fingerprint": True}
        result = check_site(site, "alice", lambda url: resp(200, "<html>please log in</html>"))
        assert result["status"] == "error"
        assert "fingerprint" in result["message"]

    def test_fingerprint_accepts_username_in_page(self):
        site = {**self.BASE, "fingerprint": True}
        result = check_site(site, "alice", lambda url: resp(200, "<html>welcome alice</html>"))
        assert result["status"] == "found"

    def test_requires_login(self):
        site = {**self.BASE, "requires_login": True}
        result = check_site(site, "alice", lambda url: resp())
        assert result["status"] == "error"
        assert "anonymous" in result["message"]

    def test_probe_json_key(self):
        site = {
            "name": "JsonKey", "category": "test",
            "url": "https://example.com/{u}",
            "probe": {"type": "json_key", "url": "https://api.example.com/{u}", "present_key": "them"},
        }
        found = check_site(site, "alice", lambda url: resp(200, json_data={"them": {"id": 1}}))
        assert found["status"] == "found"
        missing = check_site(site, "alice", lambda url: resp(200, json_data={"them": None}))
        assert missing["status"] == "not_found"

    def test_probe_json_list(self):
        site = {
            "name": "JsonList", "category": "test",
            "url": "https://example.com/{u}",
            "probe": {"type": "json_list", "url": "https://api.example.com/{u}"},
        }
        found = check_site(site, "alice", lambda url: resp(200, json_data=[{"id": 1}]))
        assert found["status"] == "found"
        missing = check_site(site, "alice", lambda url: resp(200, json_data=[]))
        assert missing["status"] == "not_found"

    def test_probe_json_key_path_wikipedia(self):
        site = {
            "name": "Wiki", "category": "test",
            "url": "https://example.com/{u}",
            "probe": {
                "type": "json_key_path",
                "url": "https://api.example.com/{u}",
                "path": ["query", "users"],
                "missing_key": "missing",
            },
        }
        found = check_site(site, "alice", lambda url: resp(200, json_data={"query": {"users": [{"name": "Alice"}]}}))
        assert found["status"] == "found"
        missing = check_site(site, "alice", lambda url: resp(200, json_data={"query": {"users": [{"missing": ""}]}}))
        assert missing["status"] == "not_found"

    def test_sites_json_is_loaded_and_valid(self):
        from osent.sites import SITES
        assert len(SITES) >= 20
        for site in SITES:
            assert site["name"] and site["category"] and (site.get("url") or site.get("probe"))


class TestUsernameStream:
    def test_stream_ends_with_summary(self):
        from osent.modules import username as username_module

        with mock.patch("osent.modules.username.sites.SITES", [
            {"name": "A", "category": "t", "url": "https://a.io/{u}", "error_status": [404]},
            {"name": "B", "category": "t", "url": "https://b.io/{u}", "error_status": [404]},
        ]), mock.patch("osent.modules.username.fetch", return_value=resp(200, "alice on a")):
            events = list(username_module.scan_stream("alice"))
        assert events[-1]["event"] == "summary"
        assert events[-1]["data"]["total_checked"] == 2
        assert events[-1]["data"]["found_count"] == 2


class TestBitcoin:
    def test_invalid_address(self):
        assert bitcoin.scan("not-a-btc", fetch_func=lambda u: resp())["error"] == "invalid_btc_address"

    def test_found(self):
        data = {
            "chain_stats": {"funded_txo_sum": 150_000_000, "spent_txo_sum": 50_000_000, "tx_count": 2},
            "mempool_stats": {"funded_txo_sum": 0, "spent_txo_sum": 0, "tx_count": 0},
        }
        txs = [{"txid": "abc", "size": 250, "vout": [{"value": 12_345}], "status": {"confirmed": True, "block_time": 1700000000}}]

        def fake_fetch(url):
            if "/txs" in url:
                return resp(200, json_data=txs)
            return resp(200, json_data=data)

        result = bitcoin.scan("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", fetch_func=fake_fetch)
        assert result["status"] == "found"
        assert result["final_balance_btc"] == 1.0
        assert result["total_received_btc"] == 1.5
        assert result["recent_transactions"][0]["total_output_btc"] == 0.00012345

    def test_unknown_address(self):
        result = bitcoin.scan("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", fetch_func=lambda u: resp(500, json_data={"error": "not found"}))
        assert result["status"] == "not_found"


class TestIp:
    def test_invalid_ip(self):
        assert ip.scan("999.1.1.1", fetch_func=lambda u: resp())["error"] == "invalid_ip"

    def test_found(self):
        data = {
            "country": "United States", "countryCode": "US", "regionName": "California",
            "city": "Mountain View", "isp": "Google LLC", "org": "Google",
            "as": "AS15169", "asname": "GOOGLE", "reverse": "dns.google",
            "proxy": False, "hosting": True, "mobile": False,
        }
        result = ip.scan("8.8.8.8", fetch_func=lambda u: resp(200, json_data=data))
        assert result["status"] == "found"
        assert result["isp"] == "Google LLC"
        assert len(result["reputation_links"]) == 3


class TestMac:
    def test_invalid(self):
        assert mac.scan("nope")["error"] == "invalid_mac"

    def test_found(self):
        with mock.patch("osent.modules.mac.fetch", return_value=resp(200, text="Apple, Inc.")):
            result = mac.scan("00:1A:2B:3C:4D:5E")
        assert result["status"] == "found"
        assert result["vendor"] == "Apple, Inc."
        assert result["oui"] == "00:1A:2B"

    def test_rate_limited(self):
        with mock.patch("osent.modules.mac.fetch", return_value=resp(429, error="rate_limited")):
            result = mac.scan("00:1A:2B:3C:4D:5E")
        assert result["status"] == "rate_limited"


class TestPhone:
    def test_invalid(self):
        assert phone.scan("not-a-phone")["error"] == "invalid_number"

    def test_valid_us(self):
        result = phone.scan("+14155552671")
        assert result["e164"] == "+14155552671"
        assert result["country"]
        assert result["number_type"] in ("mobile", "fixed_or_mobile")

    def test_valid_sa(self):
        result = phone.scan("+966501234567")
        assert result["e164"] == "+966501234567"
        assert result["country"] == "Saudi Arabia"

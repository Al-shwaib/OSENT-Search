"""Unit tests for validators and type detection."""

import pytest

from osent import core, validators


class TestValidators:
    @pytest.mark.parametrize("value,expected", [
        ("user@example.com", True),
        ("a.b+tag@sub.domain.co", True),
        ("no-at-sign.com", False),
        ("@missing-local.io", False),
        ("", False),
        (None, False),
    ])
    def test_email(self, value, expected):
        assert validators.is_valid_email(value) is expected

    @pytest.mark.parametrize("value,expected", [
        ("00:1A:2B:3C:4D:5E", True),
        ("00-1A-2B-3C-4D-5E", True),
        ("00:1A:2B:3C:4D", False),
        ("ZZ:1A:2B:3C:4D:5E", False),
        ("001A2B3C4D5E", False),
    ])
    def test_mac(self, value, expected):
        assert validators.is_valid_mac(value) is expected

    @pytest.mark.parametrize("value,expected", [
        ("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", True),
        ("3J98t1WpEZ73wbmMzvTyQqZsQpJgkvbTqA", True),
        ("bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", True),
        ("1BoatSLPKtQ4HyKLQsEZDHZ7frVdKQ89e", False),
        ("2BoatSLPKtQ4HyKLQsEZDHZ7frVdKQ89e", False),
        ("short", False),
    ])
    def test_btc(self, value, expected):
        assert validators.is_valid_btc(value) is expected

    @pytest.mark.parametrize("value,expected", [
        ("8.8.8.8", True),
        ("256.1.1.1", False),
        ("1.2.3", False),
        ("a.b.c.d", False),
    ])
    def test_ipv4(self, value, expected):
        assert validators.is_valid_ipv4(value) is expected

    @pytest.mark.parametrize("value,expected", [
        ("2001:db8::1", True),
        ("::1", True),
        ("2001:db8::g", False),
        ("8.8.8.8", False),
        ("", False),
    ])
    def test_ipv6(self, value, expected):
        assert validators.is_valid_ipv6(value) is expected

    @pytest.mark.parametrize("value,expected", [
        ("john_doe", True),
        ("john.doe", True),
        ("a", False),
        ("user name", False),
        ("x" * 40, False),
    ])
    def test_username(self, value, expected):
        assert validators.is_valid_username(value) is expected


class TestDetectType:
    @pytest.mark.parametrize("query,expected", [
        ("user@example.com", "email"),
        ("00:1A:2B:3C:4D:5E", "mac"),
        ("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", "bitcoin"),
        ("2001:db8::1", "ipv6"),
        ("8.8.8.8", "ip"),
        ("+14155552671", "phone"),
        ("john_doe", "username"),
        ("example.com", "website"),
        ("John Doe", "person"),
    ])
    def test_detection(self, query, expected):
        assert core.detect_type(query) == expected


class TestCoreRun:
    def test_empty_query(self):
        assert core.run("email", "")["error"] == "empty_query"

    def test_unknown_type(self):
        assert core.run("nonsense", "x")["error"] == "unknown_type"

    def test_invalid_email(self):
        result = core.run("email", "not-an-email")
        assert result["error"] == "invalid_email"

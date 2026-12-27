"""Integration tests for the Flask API and CLI."""

import json

import pytest

from app import app
from cli import main as cli_main


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


class TestApi:
    def test_index(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert b"OSINT" in response.data

    def test_health(self, client):
        response = client.get("/api/health")
        assert response.get_json() == {"status": "ok"}

    def test_types(self, client):
        response = client.get("/api/types")
        assert set(response.get_json()["types"]) >= {"email", "username", "ip", "phone"}

    def test_search_empty_query(self, client):
        response = client.post("/api/search", json={"query": "", "type": "email"})
        assert response.status_code == 400
        assert response.get_json()["error"] == "empty_query"

    def test_search_unknown_type(self, client):
        response = client.post("/api/search", json={"query": "x", "type": "bogus"})
        assert response.status_code == 400
        assert response.get_json()["error"] == "unknown_type"

    def test_search_invalid_email(self, client):
        response = client.post("/api/search", json={"query": "not-an-email", "type": "email"})
        data = response.get_json()
        assert data["result"]["error"] == "invalid_email"

    def test_search_phone_offline_module(self, client):
        response = client.post("/api/search", json={"query": "+14155552671", "type": "phone"})
        data = response.get_json()
        assert data["result"]["e164"] == "+14155552671"

    def test_search_accepts_detect(self, client, monkeypatch):
        monkeypatch.setattr("osent.core.run", lambda t, q, region=None: {"ok": True, "type": t})
        response = client.post("/api/search", json={"query": "user@example.com"})
        assert response.get_json()["type"] == "email"


class TestCli:
    def test_invalid_flag_handled(self, capsys):
        code = cli_main(["not-an-email", "-t", "email"])
        assert code == 1
        assert "invalid_email" in capsys.readouterr().err

    def test_json_output(self, capsys, monkeypatch):
        monkeypatch.setattr("osent.core.run", lambda t, q, region=None: {"e164": "+14155552671"})
        code = cli_main(["+14155552671", "-t", "phone", "-o", "json"])
        assert code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["type"] == "phone"

    def test_csv_output(self, capsys, monkeypatch):
        monkeypatch.setattr("osent.core.run", lambda t, q, region=None: {"a": 1, "b": {"c": 2}})
        code = cli_main(["x", "-t", "ip", "-o", "csv"])
        assert code == 0
        out = capsys.readouterr().out
        assert out.startswith("field,value")
        assert "a,1" in out
        assert "b.c,2" in out

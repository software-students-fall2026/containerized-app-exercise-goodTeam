"""Tests for the web app."""

from types import SimpleNamespace

import mongomock
import requests

from app import main


def fake_response(payload=None, error=None):
    """Return a stand-in for a requests response."""

    def json():
        if error:
            raise error
        return payload

    return SimpleNamespace(json=json)


def test_index_shows_ml_status(client, monkeypatch):
    """The page shows the ML client status."""
    monkeypatch.setattr(main, "check_ml_client", lambda url: "ok")

    response = client.get("/")

    assert response.status_code == 200
    assert b"<strong>ok</strong>" in response.data


def test_index_shows_unreachable_ml_client(client, monkeypatch):
    """The page says so when the ML client cannot be reached."""
    monkeypatch.setattr(main, "check_ml_client", lambda url: "unreachable")

    response = client.get("/")

    assert b"<strong>unreachable</strong>" in response.data


def test_check_ml_client_ok(monkeypatch):
    """A healthy ML client reports its status."""
    monkeypatch.setattr(
        main.requests, "get", lambda url, timeout: fake_response({"status": "ok"})
    )
    assert main.check_ml_client("http://ml") == "ok"


def test_check_ml_client_requests_health_endpoint(monkeypatch):
    """The health endpoint of the given URL is called."""
    calls = []

    def fake_get(url, timeout):
        calls.append((url, timeout))
        return fake_response({"status": "ok"})

    monkeypatch.setattr(main.requests, "get", fake_get)
    main.check_ml_client("http://ml:8000")
    assert calls == [("http://ml:8000/health", 3)]


def test_check_ml_client_unknown_without_status(monkeypatch):
    """A reply without a status field is reported as unknown."""
    monkeypatch.setattr(main.requests, "get", lambda url, timeout: fake_response({}))
    assert main.check_ml_client("http://ml") == "unknown"


def test_check_ml_client_unreachable_on_connection_error(monkeypatch):
    """A connection failure is reported as unreachable."""

    def fail(url, timeout):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(main.requests, "get", fail)
    assert main.check_ml_client("http://ml") == "unreachable"


def test_check_ml_client_unreachable_on_bad_json(monkeypatch):
    """A reply that is not JSON is reported as unreachable."""
    monkeypatch.setattr(
        main.requests,
        "get",
        lambda url, timeout: fake_response(error=ValueError("not json")),
    )
    assert main.check_ml_client("http://ml") == "unreachable"


def test_get_database_uses_given_uri(monkeypatch):
    """The database name comes from the URI path."""
    monkeypatch.setattr(main, "MongoClient", mongomock.MongoClient)
    assert main.get_database("mongodb://localhost/testdb").name == "testdb"


def test_get_database_falls_back_to_env(monkeypatch):
    """Without an argument the URI is read from MONGO_URI."""
    monkeypatch.setattr(main, "MongoClient", mongomock.MongoClient)
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost/envdb")
    assert main.get_database().name == "envdb"


def test_create_app_connects_when_no_database_given(monkeypatch, database):
    """create_app uses get_database when no database is passed."""
    monkeypatch.setattr(main, "get_database", lambda: database)
    assert main.create_app() is not None


def test_create_app_reads_ml_client_url_from_env(monkeypatch, database):
    """The ML client URL comes from ML_CLIENT_URL."""
    urls = []
    monkeypatch.setenv("ML_CLIENT_URL", "http://custom:9000")
    monkeypatch.setattr(main, "check_ml_client", lambda url: urls.append(url) or "ok")

    client = main.create_app(database).test_client()
    with client.session_transaction() as session:
        session["username"] = "tester"
    client.get("/")

    assert urls == ["http://custom:9000"]


def test_index_has_session_controls(client, monkeypatch):
    """The page has the controls and script for capturing a session."""
    monkeypatch.setattr(main, "check_ml_client", lambda url: "ok")

    body = client.get("/").data

    assert b'id="start-button"' in body
    assert b'id="stop-button"' in body
    assert b'id="camera"' in body
    assert b"/static/js/capture.js" in body


def test_capture_script_is_served(client):
    """The capture script is available as a static file."""
    response = client.get("/static/js/capture.js")

    assert response.status_code == 200
    assert b"/frame" in response.data


def test_index_has_dashboard(client, monkeypatch):
    """The page has the summary, chart and dashboard script."""
    monkeypatch.setattr(main, "check_ml_client", lambda url: "ok")

    body = client.get("/").data

    assert b'id="frame-count"' in body
    assert b'id="average-focus"' in body
    assert b'id="focused-percent"' in body
    assert b'id="focus-chart"' in body
    assert b"/static/js/dashboard.js" in body


def test_dashboard_script_is_served(client):
    """The dashboard script is available as a static file."""
    response = client.get("/static/js/dashboard.js")

    assert response.status_code == 200
    assert b"/api/sessions/" in response.data

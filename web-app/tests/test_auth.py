"""Tests for registration, login, logout and access control."""

import pytest
from werkzeug.security import generate_password_hash

from app import main


def add_user(database, username="sam", password="correct horse"):
    """Store a user with a hashed password."""
    database.users.insert_one(
        {"username": username, "password_hash": generate_password_hash(password)}
    )


def logged_in_user(client):
    """Return the username stored in the client's session."""
    with client.session_transaction() as session:
        return session.get("username")


@pytest.mark.parametrize("path", ["/login", "/register"])
def test_auth_pages_render(anonymous_client, path):
    """The login and sign-up pages show a form."""
    response = anonymous_client.get(path)

    assert response.status_code == 200
    assert b'name="username"' in response.data
    assert b'name="password"' in response.data


def test_register_creates_user_and_logs_in(anonymous_client, database):
    """A new account is stored with a hashed password and logged in."""
    response = anonymous_client.post(
        "/register", data={"username": " Sam ", "password": "correct horse"}
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    user = database.users.find_one({"username": "sam"})
    assert user["password_hash"] != "correct horse"
    assert logged_in_user(anonymous_client) == "sam"


def test_register_rejects_taken_username(anonymous_client, database):
    """Usernames are unique, ignoring case."""
    add_user(database, "sam")

    response = anonymous_client.post(
        "/register", data={"username": "SAM", "password": "another password"}
    )

    assert response.status_code == 400
    assert b"already taken" in response.data
    assert database.users.count_documents({}) == 1
    assert logged_in_user(anonymous_client) is None


@pytest.mark.parametrize(
    "username, password, message",
    [
        ("ab", "long enough", b"Username must be"),
        ("has space", "long enough", b"Username must be"),
        ("x" * 31, "long enough", b"Username must be"),
        ("sam", "short", b"at least 8 characters"),
    ],
)
def test_register_validates_input(
    anonymous_client, database, username, password, message
):
    """Invalid usernames and short passwords are rejected."""
    response = anonymous_client.post(
        "/register", data={"username": username, "password": password}
    )

    assert response.status_code == 400
    assert message in response.data
    assert database.users.count_documents({}) == 0


def test_login_with_correct_password(anonymous_client, database):
    """The right password logs the user in, ignoring username case."""
    add_user(database)

    response = anonymous_client.post(
        "/login", data={"username": "Sam", "password": "correct horse"}
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    assert logged_in_user(anonymous_client) == "sam"


@pytest.mark.parametrize(
    "username, password", [("sam", "wrong password"), ("nobody", "correct horse")]
)
def test_login_rejects_bad_credentials(anonymous_client, database, username, password):
    """A wrong password and an unknown user get the same error."""
    add_user(database)

    response = anonymous_client.post(
        "/login", data={"username": username, "password": password}
    )

    assert response.status_code == 401
    assert b"Wrong username or password." in response.data
    assert logged_in_user(anonymous_client) is None


def test_logout_ends_session(client):
    """Logging out clears the session and returns to the login page."""
    response = client.post("/logout")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"
    assert logged_in_user(client) is None


def test_index_redirects_to_login(anonymous_client):
    """Logged-out visitors are sent to the login page."""
    response = anonymous_client.get("/")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_index_shows_username_and_logout(client, monkeypatch):
    """The dashboard shows who is logged in and a logout button."""
    monkeypatch.setattr(main, "check_ml_client", lambda url: "ok")

    body = client.get("/").data

    assert b"tester" in body
    assert b'action="/logout"' in body


@pytest.mark.parametrize(
    "method, path",
    [
        ("post", "/frame"),
        ("get", "/api/sessions"),
        ("get", "/api/sessions/s1"),
        ("delete", "/api/sessions/s1"),
    ],
)
def test_api_requires_login(anonymous_client, method, path):
    """API requests from logged-out visitors get 401."""
    response = getattr(anonymous_client, method)(path)

    assert response.status_code == 401
    assert response.get_json() == {"error": "login required"}


def test_secret_key_comes_from_env(monkeypatch, database):
    """SECRET_KEY is read from the environment."""
    monkeypatch.setenv("SECRET_KEY", "from-env")
    assert main.create_app(database).secret_key == "from-env"


def test_secret_key_has_random_fallback(monkeypatch, database):
    """Without SECRET_KEY each app gets its own random key."""
    monkeypatch.delenv("SECRET_KEY", raising=False)
    first = main.create_app(database).secret_key
    second = main.create_app(database).secret_key
    assert first and second and first != second


def test_session_cookie_is_same_site(app):
    """The login cookie is not sent on cross-site POSTs."""
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True

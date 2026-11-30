"""User accounts: registration, login and logout."""

import re
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Blueprint,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

USERNAME_PATTERN = re.compile(r"[a-z0-9_.-]{3,30}")
MIN_PASSWORD_LENGTH = 8


def current_user():
    """Return the logged-in username, or None."""
    return session.get("username")


def login_required(view):
    """Redirect page requests from logged-out visitors to the login page."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def api_login_required(view):
    """Reject API requests from logged-out visitors with 401."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return jsonify(error="login required"), 401
        return view(*args, **kwargs)

    return wrapped


def validate_registration(username, password):
    """Return an error message for an invalid username or password, or None."""
    if not USERNAME_PATTERN.fullmatch(username):
        return (
            "Username must be 3-30 characters: letters, numbers, dots, "
            "dashes or underscores."
        )
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
    return None


def log_in(username):
    """Start a fresh login session for a user."""
    session.clear()
    session["username"] = username


def create_auth_blueprint(database):
    """Return the blueprint with the register, login and logout routes."""
    database.users.create_index("username", unique=True)
    auth = Blueprint("auth", __name__)

    def form_fields():
        # Usernames are case-insensitive, so "Sam" and "sam" are one account.
        username = request.form.get("username", "").strip().lower()
        return username, request.form.get("password", "")

    @auth.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "GET":
            return render_template("auth.html", mode="register")
        username, password = form_fields()
        error = validate_registration(username, password)
        if error is None:
            try:
                database.users.insert_one(
                    {
                        "username": username,
                        "password_hash": generate_password_hash(password),
                        "created_at": datetime.now(timezone.utc),
                    }
                )
            except DuplicateKeyError:
                error = "That username is already taken."
        if error is not None:
            page = render_template(
                "auth.html", mode="register", error=error, username=username
            )
            return page, 400
        log_in(username)
        return redirect(url_for("index"))

    @auth.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("auth.html", mode="login")
        username, password = form_fields()
        user = database.users.find_one({"username": username})
        if user is None or not check_password_hash(user["password_hash"], password):
            page = render_template(
                "auth.html",
                mode="login",
                error="Wrong username or password.",
                username=username,
            )
            return page, 401
        log_in(username)
        return redirect(url_for("index"))

    @auth.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("auth.login"))

    return auth

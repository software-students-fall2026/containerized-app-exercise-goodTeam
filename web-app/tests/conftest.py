"""Shared fixtures for the web app tests."""

import mongomock
import pytest

from app.main import create_app


@pytest.fixture(name="database")
def database_fixture():
    """Return an in-memory Mongo database."""
    return mongomock.MongoClient().db


@pytest.fixture(name="app")
def app_fixture(database):
    """Return the Flask app backed by the in-memory database (used by pytest-flask)."""
    return create_app(database)


@pytest.fixture(name="client")
def client_fixture(app):
    """Return a test client logged in as "tester"."""
    client = app.test_client()
    with client.session_transaction() as session:
        session["username"] = "tester"
    return client


@pytest.fixture(name="anonymous_client")
def anonymous_client_fixture(app):
    """Return a test client that is not logged in."""
    return app.test_client()

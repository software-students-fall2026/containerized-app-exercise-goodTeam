"""Web app that forwards webcam frames and reports focus results."""

import os
from datetime import timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from pymongo import MongoClient

# app/main.py -> app/ -> web-app/ -> repo root.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def get_database(uri=None):
    """Return the application database from a Mongo URI."""
    client = MongoClient(uri or os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    return client.get_default_database()


def check_ml_client(url):
    """Return the ML client's health status, or "unreachable"."""
    try:
        response = requests.get(f"{url}/health", timeout=3)
        return response.json().get("status", "unknown")
    except (requests.RequestException, ValueError):
        return "unreachable"


def forward_frame(url, form, image):
    """Send a frame to the ML client and return its JSON reply and status code."""
    files = None
    if image is not None:
        files = {"image": (image.filename, image.stream, image.mimetype)}
    try:
        response = requests.post(f"{url}/analyze", data=form, files=files, timeout=10)
        if response.status_code >= 500:
            return {"error": "ML client failed"}, 502
        return response.json(), response.status_code
    except (requests.RequestException, ValueError):
        return {"error": "ML client unavailable"}, 502


def summarize(scores):
    """Return the frame count, average score and percentage of scores at 100."""
    count = len(scores)
    if not count:
        return {"count": 0, "avg_focus": 0, "focused_pct": 0}
    return {
        "count": count,
        "avg_focus": round(sum(scores) / count, 1),
        "focused_pct": round(100 * scores.count(100) / count, 1),
    }


def to_iso(timestamp):
    """Return a Mongo timestamp (naive, in UTC) as an ISO 8601 string."""
    return timestamp.replace(tzinfo=timezone.utc).isoformat(timespec="milliseconds")


def create_app(database=None):
    """Create the Flask app."""
    app = Flask(__name__)
    database = database if database is not None else get_database()
    ml_client_url = os.environ.get("ML_CLIENT_URL", "http://localhost:8000")

    @app.get("/")
    def index():
        return render_template("index.html", ml_status=check_ml_client(ml_client_url))

    @app.post("/frame")
    def frame():
        return forward_frame(
            ml_client_url, request.form.to_dict(), request.files.get("image")
        )

    @app.get("/api/sessions")
    def sessions():
        docs = database.frames.find({}, {"session_id": 1, "ts": 1, "focus_score": 1})
        grouped = {}
        for doc in docs.sort("ts", 1):
            grouped.setdefault(doc["session_id"], []).append(doc)
        result = [
            {
                "session_id": session_id,
                "started": to_iso(frames[0]["ts"]),
                "ended": to_iso(frames[-1]["ts"]),
                **summarize([frame["focus_score"] for frame in frames]),
            }
            for session_id, frames in grouped.items()
        ]
        result.sort(key=lambda item: item["started"], reverse=True)
        return jsonify(sessions=result)

    @app.get("/api/sessions/<session_id>")
    def session(session_id):
        docs = list(database.frames.find({"session_id": session_id}).sort("ts", 1))
        # Mongo returns naive datetimes in UTC.
        frames = [
            {
                "ts": doc["ts"]
                .replace(tzinfo=timezone.utc)
                .isoformat(timespec="milliseconds"),
                "focus_score": doc["focus_score"],
            }
            for doc in docs
        ]
        summary = summarize([doc["focus_score"] for doc in docs])
        return jsonify(frames=frames, summary=summary)

    @app.delete("/api/sessions/<session_id>")
    def delete_session(session_id):
        result = database.frames.delete_many({"session_id": session_id})
        if not result.deleted_count:
            return jsonify(error="session not found"), 404
        return jsonify(deleted=result.deleted_count)

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000)  # nosec B104

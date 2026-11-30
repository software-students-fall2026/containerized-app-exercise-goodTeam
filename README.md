# FocusCam
[![ML client](https://github.com/software-students-fall2026/containerized-app-exercise-goodTeam/actions/workflows/ml-client.yml/badge.svg)](https://github.com/software-students-fall2026/containerized-app-exercise-goodTeam/actions/workflows/ml-client.yml)
[![Web app](https://github.com/software-students-fall2026/containerized-app-exercise-goodTeam/actions/workflows/web-app.yml/badge.svg)](https://github.com/software-students-fall2026/containerized-app-exercise-goodTeam/actions/workflows/web-app.yml)

Tracks how focused a student is during a study session. A machine learning client analyzes webcam data, MongoDB stores the results, and a Flask web app shows them.

Built to be built and run locally on each machine with Docker Compose. Each person signs up with a username and password and only sees their own sessions.

## How it works

1. Sign up or log in, then click **Start session**; the browser asks for the webcam.
2. Every 2 seconds the browser sends a frame to the web app (`POST /frame`), which forwards it to the ML client (`POST /analyze`).
3. The ML client detects a face and eyes (OpenCV Haar cascades), scores the frame, and saves `{session_id, ts, face_detected, eyes_detected, eye_count, well_positioned, focus_score}` to the `frames` collection. Images are not stored. The web app records which user owns each session in the `sessions` collection.
4. The page polls the web app and charts the score. **Stop session** ends it; past sessions are listed below the chart, each with a **Delete** button.

| Eyes found | Face centred and close | Face too small or off-centre |
|---|---|---|
| No face | 0 | 0 |
| None (looking away or down) | 40 | 20 |
| One | 70 | 50 |
| Both (focused) | 100 | 80 |

Eyes are counted by side of the face, so two detections of the same eye count once. "Too small" means the face is under 15% of the frame width (leaning back); "off-centre" means its centre is more than 25% of the frame width from the middle. **Fully focused** on the dashboard is the share of frames scoring 100.

The score is a heuristic; glasses and poor lighting can hide eyes.

| Endpoint | Service | Purpose |
|---|---|---|
| `GET /health` | ML client | Liveness |
| `POST /analyze` | ML client | Multipart `image` + `session_id`; returns the score |
| `GET /` | Web app | Dashboard; redirects to `/login` when logged out |
| `GET`/`POST /register` | Web app | Sign-up form |
| `GET`/`POST /login` | Web app | Login form |
| `POST /logout` | Web app | Ends the login session |
| `POST /frame` | Web app | Forwards to `/analyze`; 502 if the ML client is down |
| `GET /api/sessions` | Web app | The user's sessions with summaries |
| `GET /api/sessions/<id>` | Web app | Frames and summary for one session |
| `DELETE /api/sessions/<id>` | Web app | Deletes a session's frames; 404 if there are none |

| Subsystem | Directory |
|---|---|
| ML client (Flask, :8000) | `machine-learning-client/` |
| Web app (Flask, :5001) | `web-app/` |
| MongoDB | official `mongo` image |

## Setup

Requires Docker with Compose (Python 3.12+ only for running outside Docker).

```bash
cp env.example .env
```

| Variable | Purpose |
|---|---|
| `MONGO_INITDB_ROOT_USERNAME`, `MONGO_INITDB_ROOT_PASSWORD`, `MONGO_DB` | Mongo credentials and database |
| `WEB_APP_PORT`, `ML_CLIENT_PORT` | Host ports |
| `MONGO_URI` | Only for running outside Docker; compose builds its own |
| `SECRET_KEY` | Signs login cookies; set a long random value. If empty, logins reset whenever the web app restarts |


## Run

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f
```

- Web app: <http://localhost:5001> (or your `WEB_APP_PORT`)
- ML client: <http://localhost:8000/health>
- MongoDB: internal only

The first build downloads OpenCV and takes a few minutes. Open the web app, click **Start session** and allow the camera. `localhost` counts as a secure origin, so the camera works without HTTPS.

Try the ML client without a browser (any JPEG with a face):

```bash
curl -F image=@photo.jpg -F session_id=test http://localhost:8000/analyze
curl http://localhost:5001/api/sessions/test
```

Inspect the data:

```bash
docker compose exec mongodb mongosh -u admin -p secret \
  --authenticationDatabase admin focuscam --quiet \
  --eval 'db.frames.find().sort({ts: -1}).limit(5).toArray()'
```

## Accounts

- Passwords are hashed with Werkzeug's scrypt; plain-text passwords are never stored. Usernames are case-insensitive.
- The login is a signed Flask session cookie (`HttpOnly`, `SameSite=Lax`).
- The web app pages and `/frame` and `/api/*` require a login. API calls without one get `401`.
- Users only see, chart and delete their own sessions, and cannot add frames to someone else's.
- Frames saved before accounts existed have no owner, so they don't appear for anyone.
- The ML client has no login. Compose publishes it on `ML_CLIENT_PORT` for testing; anyone who can reach that port can call `/analyze` directly.

## Stop

```bash
docker compose down        # keeps data
docker compose down -v     # deletes data
```

Data lives in the `mongo-data` volume.

## Develop outside Docker

Compose doesn't publish Mongo, so start a standalone one:

```bash
docker run -d --name focuscam-mongo -p 27017:27017 \
  -v focuscam-mongo-data:/data/db \
  -e MONGO_INITDB_ROOT_USERNAME=admin \
  -e MONGO_INITDB_ROOT_PASSWORD=secret mongo
```

Then, from `machine-learning-client/` or `web-app/` (each has its own venv):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m app.main
```

Both read `MONGO_URI` from the root `.env`. The web app runs on :5000 locally and finds the ML client at `http://localhost:8000` unless `ML_CLIENT_URL` is set.

- `requirements.txt`: runtime dependencies, installed in the Docker image.
- `requirements-dev.txt`: adds test and lint tools; includes `requirements.txt`.
- Call tools as `.venv/bin/<tool>` so you always use that folder's venv (on Windows, `.venv\Scripts\<tool>`).
- New package: add it to the right file, reinstall, then `docker compose up --build`.

## Format, lint, test

Run from `machine-learning-client/` or `web-app/` before opening a PR:

```bash
.venv/bin/black .                    # format (rewrites files)
.venv/bin/black --check .            # check only, same as CI
.venv/bin/pylint --recursive=y .     # lint
.venv/bin/pytest                     # tests + coverage, fails below 80%
```

CI (`.github/workflows/lint.yml`) runs the black check and pylint on Python 3.12. Config is in each folder's `.pylintrc`; black and pylint are pinned in `requirements-dev.txt`.

## Troubleshooting

- **Auth fails after changing credentials:** Mongo only applies them to an empty volume. Run `docker compose down -v`.
- **Compose says a variable "is not set":** `.env` is missing values; compare it with `env.example`.
- **Port already allocated:** change `WEB_APP_PORT` in `.env`. On macOS, 5000 is taken by AirPlay Receiver; use 5001.
- **Camera blocked:** allow it in the browser's site settings, and open the app via `localhost`, not a LAN IP.
- **Every score is 0:** the face must be well lit and facing the camera.
- **Chart doesn't load:** Chart.js comes from a CDN, so the browser needs internet access.
- **Web app shows `unreachable`:** ML client is down; check `docker compose logs ml-client`.

## Team

- [sanay-d-nyu](https://github.com/sanay-d-nyu)
- [yeefeizhao](https://github.com/yeefeizhao)
- [jialiangcao](https://github.com/jialiangcao)
- [UIYrj](https://github.com/UIYrj)

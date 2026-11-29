# Local runbook

Run commands from the repository root. Examples use PowerShell; replace `.venv\Scripts\python` with `.venv/bin/python` on Linux/macOS.

## Install, serve and score

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m model_lab serve --port 8791
```

The review UI is at http://127.0.0.1:8791. The first launch registers both verified artifacts and initializes the selected model at generation 1. The runtime database is local and ignored by Git.

In another terminal:

```powershell
curl.exe http://127.0.0.1:8791/health
curl.exe --json '@data/example-request.json' http://127.0.0.1:8791/v1/scores
.venv\Scripts\python -m model_lab registry --action status
```

The supplied request contains the first 16 selection records' original behavioral fields. It contains no demographics or target. An optional integer `expected_generation` pins the expected current release. JSON must contain exactly `schema_version`, `records`, and optionally `expected_generation`.

| Route | Behavior |
|---|---|
| GET /health | Verifies active artifact; 200 ready or 503 unavailable |
| GET /v1/model | Active registration and local release history |
| POST /v1/scores | Probability vector, version, generation and range warnings |
| GET /review.json | Frozen aggregate review evidence |

Malformed requests return 400, stale generations return 409, and artifact integrity failures return 503. No fallback model or approval/decline output is returned. `/review.json` describes the preserved experiment and controlled evidence run; it is not a live monitoring stream.

## Release and rollback

Prefer the temporary drill when reviewing the project:

```powershell
.venv\Scripts\python -m model_lab validate-service
```

It starts and stops its own ephemeral HTTP server, copies artifacts into a temporary directory, exercises release/corruption/recovery and measures 100 sequential requests per batch size. Original artifacts and the interactive registry are untouched. Results go to `reports/service-validation.json`.

To exercise the interactive registry manually, inspect its current generation first. For a fresh registry at generation 1:

```powershell
.venv\Scripts\python -m model_lab registry --action promote --version logistic-v1 --expected-generation 1 --reason "Local baseline comparison"
.venv\Scripts\python -m model_lab registry --action rollback --version boosted-v1 --expected-generation 2 --reason "Return to previously released selection winner"
.venv\Scripts\python -m model_lab registry --action history
```

Rollback requires an earlier successful release. If another writer advances the generation, reread status and reassess; do not blindly retry with a guessed number. A failed transaction leaves both pointer and event log unchanged.

If artifact validation fails, stop the server, inspect the named version/manifest and compare against the accepted repository files. Restore the exact trusted version from a known checkout, then rerun tests. Do not edit hashes merely to make a corrupted artifact load. Version names are immutable within an existing registry.

## Refit and verify

```powershell
.venv\Scripts\python -m unittest discover -s tests -v
.venv\Scripts\python scripts/verify_rebuild.py
.venv\Scripts\python -m model_lab review
```

The rebuild runs in an isolated copy, preserving the interactive registry and original artifact bytes. It compares 8,860 held-out rows across two models and both probability representations. `python -m model_lab train` is intended for a fresh unregistered workspace; it refuses if `runtime/registry.sqlite` exists. Future experiments should receive new version IDs and a reviewed config instead of overwriting a registered version.

`python -m model_lab.source` can re-download the exact accepted source. A changed download hash fails before replacing files; normal operation uses the included snapshot and needs no network.

## Browser verification and capture

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python scripts/browser_review.py
.venv\Scripts\python scripts/browser_review.py --capture
```

Keep the local server running during those commands. Windows capture uses installed Microsoft Edge; Linux uses the installed Chromium. Capture requires `ffmpeg` in PATH and writes actual screenshots plus an MP4 to `docs/evidence/`. The script waits for chart animation and checks all five views at 390px width. Ctrl+C stops the interactive server; the validation drill always closes its own server.

CI uses Ubuntu 24.04/Python 3.13. It repeats model/source tests, an independent refit, real HTTP drills and headless browser tests. Package/browser installation requires network; evaluation does not download data or call an API.

# Legacy TaskTracker API

A monolithic Python HTTP API server (`legacy_app.py`) built with the Python standard library (`http.server` + `sqlite3`).

## Start Server

```bash
python legacy_app.py --port 8080 --db tracker.db
```

## Run Integration Tests

```bash
python -m unittest discover -s tests -v
```

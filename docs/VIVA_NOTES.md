# Notes for explaining the project (presentation / viva)

## One-minute summary
Applications send their logs to one server through a REST API. The server cleans and standardizes each log, stores it in a database, checks alert rules, and pushes the new log to the dashboard through a WebSocket. Users search, filter and chart the logs in the browser.

## Walk through one log (say this while showing the code)
1. `backend/app/api/routes.py` -> `ingest_json()` receives the request and the API key is checked in `security.py`.
2. `processors/parser.py` -> `parse_entry()` turns JSON or text into a standard `NormalizedLog` (level, service, time, message, extracted fields, fingerprint). Bad entries raise `LogParseError` and are counted as rejected.
3. `services/log_service.py` -> `ingest()` saves valid logs (SQLAlchemy model in `models/entities.py`).
4. `alerts/engine.py` -> `evaluate_logs()` checks the rules and creates or updates an alert.
5. `api/routes.py` -> `_publish()` sends the log and alert over the WebSocket (`services/realtime.py`).
6. The React app (`frontend/src`) shows it: `services/hooks.js` receives the live stream, pages call `services/api.js`.

## Questions you may be asked
- **Why FastAPI?** Quick to write, validates input automatically, built-in docs, supports WebSockets.
- **Why store a fingerprint?** To group the same error even when numbers differ - used for "repeated error" alerts and "most frequent errors".
- **Why SQLite and PostgreSQL?** SQLite for easy demos and tests; PostgreSQL for production. SQLAlchemy hides the difference.
- **Why WebSocket and not polling?** Server pushes new logs instantly; less load.
- **How does anomaly detection work?** Compare the latest 5-minute log count with the average and spread (standard deviation) of earlier buckets. Far above normal = spike.
- **How is it secured?** API key (constant-time compare), validation, size limits, no secrets in code, safe SQL, CSV formula protection.
- **Limitations (be honest):** one API key for everyone, no user login, time-series stats are computed in Python so very large datasets (millions of rows) would need SQL-side bucketing or a time-series database, no e-mail/Slack notifications yet.

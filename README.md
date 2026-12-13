# Log Aggregation System
### Centralized log collection, monitoring, analysis and alerting platform

Many applications write logs. Checking each one separately is slow. This project collects the logs of all your applications in **one place**, so you can search them, watch them live, see charts, and get alerts when something breaks.

![Overview dashboard](docs/screenshots/overview.png)

---

## 1. Problem statement

A real company runs many services (login, payments, database, gateway...). Each writes thousands of log lines in its own format on its own server. When something fails, engineers must open many servers and files to find out why. This is slow, and problems are found late.

## 2. Project objectives

- Accept logs from any application through a simple REST API (JSON or plain text).
- Convert every format into one standard format and check that it is valid.
- Store all logs centrally with their history.
- Let users search and filter them quickly.
- Show live activity and statistics on a dashboard.
- Raise alerts automatically for ERROR and CRITICAL events and keep an alert history.

## 3. Key features

| Area | What you get |
|------|--------------|
| Collection | `POST /api/v1/ingest` (JSON object, list, or `{"logs":[...]}`), `POST /api/v1/ingest/text` (plain text lines), API key protected |
| Processing | Parse JSON + text formats, normalize levels (`WARN`->`WARNING`, `FATAL`->`CRITICAL`, numeric levels), timestamp parsing (ISO, epoch), invalid-entry rejection, field extraction (IP, user, HTTP status, duration, exception, request id), error fingerprints |
| Storage | SQLAlchemy models, SQLite (demo) or PostgreSQL (production), indexed columns, retention policy |
| Search | Keyword, level, service, date/time filters, pagination, detail view, CSV/JSON export |
| Real time | WebSocket live feed, auto-refreshing dashboard |
| Alerts | Rules (`level`, `threshold`, `repeated`), de-duplication, acknowledge/resolve, history, editable rules and thresholds |
| Analytics | Volume over time, error trend, service comparison, error distribution, most frequent errors, volume anomaly detection |
| Demo mode | 1,500+ realistic sample logs for 5 services plus a live log simulator. No external servers needed |
| Extras | Docker log collector, file forwarder, Python `logging` handler example |

## 4. Technology stack and why each one was chosen

| Technology | What it does here | Why this one |
|-----------|-------------------|--------------|
| **Python + FastAPI** | REST API and WebSocket server | Fast, easy to read, automatic input validation and automatic API docs at `/docs` |
| **SQLAlchemy** | Talks to the database from Python | One code base works with SQLite and PostgreSQL |
| **SQLite** | Demo/test database | Zero installation, a single file |
| **PostgreSQL** | Production database | Reliable with many writers and large data |
| **Pydantic** | Validates data coming in and going out | Rejects bad input before it touches the database |
| **Regular expressions + JSON parsing** | Log processor | Logs are text; regex is the standard tool for pulling data out of text |
| **WebSockets** | Pushes new logs to the browser instantly | The browser does not have to keep asking "anything new?" |
| **React + Vite** | Dashboard | Component-based UI, fast development server |
| **Tailwind CSS** | Styling and dark theme | Consistent design without writing much CSS |
| **Chart.js** | Charts | Free, light, interactive |
| **Docker + Compose** | Runs everything with one command | Same setup on every machine |
| **Pytest** | Automated tests | Simple and powerful |

Everything is free and open source and runs on a normal CPU.

## 5. System architecture

```mermaid
flowchart LR
    A1[Auth Service] -->|JSON / text| API
    A2[Payment Service] -->|JSON / text| API
    A3[API Gateway] -->|JSON / text| API
    A4[Docker containers<br/>docker_collector.py] --> API
    A5[Log files<br/>file_forwarder.py] --> API

    subgraph Backend [FastAPI backend]
      API[Ingestion API<br/>API key check] --> P[Log processor<br/>parse - validate - normalize - extract]
      P --> DB[(SQLite / PostgreSQL)]
      P --> AE[Alert engine]
      AE --> DB
      DB --> Q[Search and stats APIs]
      P --> WS[WebSocket hub]
      AE --> WS
    end

    Q -->|REST| UI[React dashboard]
    WS -->|live logs and alerts| UI
```

### Workflow of one log entry

```mermaid
sequenceDiagram
    participant App as Application
    participant API as Ingestion API
    participant Proc as Log processor
    participant DB as Database
    participant Alert as Alert engine
    participant UI as Dashboard

    App->>API: POST /api/v1/ingest (X-API-Key)
    API->>API: check API key, size and batch limits
    API->>Proc: parse each entry
    Proc-->>API: normalized log (or error for invalid entry)
    API->>DB: store valid logs
    API->>Alert: evaluate rules on new logs
    Alert->>DB: create or update alert
    API-->>UI: WebSocket: new log + new alert
    API-->>App: 202 {accepted, rejected, errors}
    UI->>API: GET /logs, /stats/... (search, charts)
```

### Data model

```mermaid
erDiagram
    LOGS {
      int id PK
      datetime timestamp
      datetime received_at
      string level
      string service
      text message
      string source
      string fingerprint
      json fields
      text raw
    }
    ALERT_RULES ||--o{ ALERTS : creates
    ALERT_RULES {
      int id PK
      string name
      string kind
      string level
      string service
      int threshold
      int window_seconds
      string severity
      bool enabled
    }
    ALERTS {
      int id PK
      int rule_id FK
      string severity
      string service
      string title
      string status
      int count
      datetime created_at
    }
    SETTINGS {
      string key PK
      string value
    }
```

## 6. Project folder structure

```
log-aggregation-system/
├── backend/
│   ├── app/
│   │   ├── api/routes.py          REST + WebSocket endpoints
│   │   ├── models/entities.py     database tables
│   │   ├── schemas/schemas.py     request/response shapes (validation)
│   │   ├── processors/parser.py   log processing engine
│   │   ├── services/              storage/search, stats, settings, demo data, realtime hub
│   │   ├── alerts/engine.py       alert rules engine
│   │   ├── config.py, database.py, security.py, main.py
│   └── requirements.txt
├── frontend/
│   ├── src/{components,pages,charts,services}
│   └── package.json
├── sample_logs/        1,500+ sample logs (JSONL, JSON array, plain text, invalid examples)
├── database/           README + reference schema.sql (SQLite file is created here)
├── docker/             Dockerfiles and nginx config
├── tests/              pytest suite (65 tests)
├── scripts/            PowerShell scripts + helper Python tools
├── docs/               extra notes and screenshots
├── .env.example
├── docker-compose.yml
└── README.md
```

## 7. Installation on Windows (VS Code + PowerShell)

**You need:** [Python 3.10+](https://www.python.org/downloads/) (tick "Add python.exe to PATH") and [Node.js 18+](https://nodejs.org/). Docker is optional.

Open the project folder in VS Code, open a terminal (`Ctrl+``) and run:

```powershell
# allow scripts for this terminal window only
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# one-time setup: creates .env, a Python virtual environment, installs everything
.\scripts\setup.ps1
```

## 8. Run the project

### Demo mode (easiest, no database server needed)

```powershell
.\scripts\run_demo.ps1
```

This opens two windows (backend and frontend) and your browser at **http://localhost:5173**. On first start the backend fills a SQLite database with about 1,500 sample logs and then keeps generating new logs every second, so charts and alerts move by themselves.

Or start the two parts yourself in two terminals:

```powershell
.\scripts\run_backend.ps1      # API  -> http://localhost:8000  (docs: http://localhost:8000/docs)
.\scripts\run_frontend.ps1     # UI   -> http://localhost:5173
```

### Connect your own applications

Set `DEMO_MODE=false` and `DEMO_LIVE=false` in `.env`, change `API_KEY`, restart the backend, then send logs (see section 11).

### Docker (PostgreSQL + backend + frontend)

```powershell
Copy-Item .env.example .env        # then edit passwords and API_KEY in .env
docker compose up --build
```
Open **http://localhost:8080**. The API is also on http://localhost:8000.

### Optional collectors

```powershell
python scripts\docker_collector.py                       # forward logs of running Docker containers
python scripts\file_forwarder.py C:\path\app.log --service my-app    # follow a log file
python scripts\example_client.py                         # a Python app using the logging module
```

## 9. Dashboard pages

| Page | Purpose |
|------|---------|
| Overview | Totals, errors, warnings, critical, live activity graph, live feed, open alerts |
| Log Explorer | Search box, level chips, service filter, date/time range, pagination, detail panel, CSV/JSON export |
| Services | All connected services with health indicators and counts. Click one to see its logs |
| Alerts | Active alerts (acknowledge / resolve), history, severity, create/edit/delete rules |
| Analytics | Volume chart, error trend, error distribution, service comparison, anomaly check, most frequent errors |
| Settings | API key, retention days (with "delete old logs now"), alert thresholds |

## 10. API documentation

Interactive documentation is generated automatically at **http://localhost:8000/docs**. All `/api/v1/*` endpoints need the header `X-API-Key`. The WebSocket takes `?api_key=`.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check (no key needed) |
| POST | `/api/v1/ingest` | Ingest one log, a list, or `{"logs":[...]}`. Returns `{accepted, rejected, errors, alerts_created}` |
| POST | `/api/v1/ingest/text?service=NAME` | Plain text, one log per line |
| GET | `/api/v1/logs` | Search. Params: `search`, `level` (repeatable), `service` (repeatable), `start`, `end`, `page`, `page_size`, `order` |
| GET | `/api/v1/logs/{id}` | One log with all details |
| GET | `/api/v1/logs/export?format=csv\|json` | Export with the same filters |
| GET | `/api/v1/services/names` | Distinct service names |
| GET | `/api/v1/stats/overview` | Totals and counts per level |
| GET | `/api/v1/stats/timeseries` | `hours`, `bucket_minutes`, `service` |
| GET | `/api/v1/stats/services` | Per-service statistics and health |
| GET | `/api/v1/stats/top-errors` | Most frequent errors |
| GET | `/api/v1/stats/error-distribution` | Errors per service |
| GET | `/api/v1/stats/anomalies` | Log-volume spikes |
| GET | `/api/v1/alerts` | `status` (`open`/`active`/`acknowledged`/`resolved`), `severity` |
| POST | `/api/v1/alerts/{id}/acknowledge` / `resolve` | Change alert status |
| GET/POST | `/api/v1/alert-rules` | List / create rules |
| PUT/DELETE | `/api/v1/alert-rules/{id}` | Update / delete a rule |
| GET/PUT | `/api/v1/settings` | Read / change retention and thresholds |
| POST | `/api/v1/settings/purge` | Delete logs older than the retention period now |
| WS | `/ws/logs?api_key=KEY` | Live stream: `{"type":"log"\|"alert","data":{...}}` |

### Accepted log fields

| Meaning | Accepted names |
|---------|----------------|
| message (required) | `message`, `msg`, `text`, `log`, `event`, `description` |
| service (required, or use `?service=`) | `service`, `app`, `application`, `service_name`, `logger`, `component` |
| level | `level`, `severity`, `loglevel`, `levelname`, `lvl` (optional: guessed from the message when missing) |
| time | `timestamp`, `time`, `ts`, `@timestamp`, `datetime` (default: now) |

Any other fields are kept in `fields`.

## 11. Sample API requests

**PowerShell**
```powershell
$headers = @{ "X-API-Key" = "demo-api-key-change-me" }

# send one log
$body = @{ service = "checkout-app"; level = "ERROR"; message = "Card declined (status 402)" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/ingest -Headers $headers -ContentType "application/json" -Body $body

# plain text
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/ingest/text?service=legacy" -Headers $headers -ContentType "text/plain" `
  -Body "2026-12-13 10:15:30 ERROR legacy: Disk almost full"

# search: errors from the payment service containing "declined"
Invoke-RestMethod -Headers $headers -Uri "http://localhost:8000/api/v1/logs?search=declined&level=ERROR&service=payment-service"

# send the sample files (1,500 logs)
.\scripts\send_sample_logs.ps1
```

**curl**
```bash
curl -X POST http://localhost:8000/api/v1/ingest \
  -H "X-API-Key: demo-api-key-change-me" -H "Content-Type: application/json" \
  -d '[{"service":"auth-service","level":"WARN","message":"3 failed logins for user=7"},
       {"service":"auth-service","level":"FATAL","message":"Signing key missing"}]'
```

**Python**: see `scripts/example_client.py` (a `logging.Handler` that ships logs to this server).

## 12. Alert rules

| Type | Fires when | Built-in example |
|------|-----------|------------------|
| `level` | one log is at or above a level | "Critical event", "Error logged" |
| `threshold` | N logs at or above a level arrive within a window | "Error burst": 10 errors in 300 s for one service |
| `repeated` | the **same** error repeats N times in a window | "Repeated error": 5 times |

The same problem keeps updating one alert (its counter goes up) instead of filling the list with copies. Change the numbers on the Settings page or edit rules on the Alerts page.

**How "same error" works:** numbers, IPs and IDs in a message are replaced by placeholders and hashed into a *fingerprint*. `Timeout after 300ms` and `Timeout after 950ms` get the same fingerprint.

**Anomaly detection:** the log count of each recent 5-minute bucket is compared with the average of earlier buckets (z-score). A bucket far above normal is flagged.

## 13. Database configuration

| Mode | Setting |
|------|---------|
| SQLite (default) | nothing to set; file `database/logs.db` |
| PostgreSQL | `DATABASE_URL=postgresql+psycopg2://USER:PASSWORD@HOST:5432/DBNAME` in `.env` |

All timestamps are stored as UTC and shown in your local time in the browser. See `database/README.md` and `database/schema.sql`.

## 14. Security

- Ingestion and every data endpoint require an API key (`API_KEY` environment variable, compared in constant time). Nothing secret is hardcoded; `.env` is git-ignored and `docker-compose.yml` refuses to start without passwords.
- Input validation with Pydantic and the log parser: size limits (5 MB body, 1,000 entries per request), control characters removed, bad level/timestamp/service rejected per entry.
- Database access uses SQLAlchemy parameters (no SQL injection); search text is escaped so `%` and `_` are plain characters; CSV export neutralizes spreadsheet formulas.
- Errors are logged on the server; clients get a generic message.
- The demo key `demo-api-key-change-me` is **for demos only**. Change it before real use, and put the service behind HTTPS (for example a reverse proxy).
- The dashboard sends its key from the browser, so use this build on a trusted network. A production deployment should add user login.

## 15. Testing

```powershell
.\scripts\run_tests.ps1
```
or `python -m pytest -v` from the project root with the virtual environment active.

The 65 tests cover: ingestion API, API key security, parsing, normalization, validation, database storage, search and filtering, pagination, export, severity categorization, alert generation (all 3 rule types), alert status changes, dashboard statistics APIs, anomaly detection, settings, retention, and the WebSocket stream.

## 16. Verification status of this delivery

Run in the build environment (Linux, Python 3.12, Node 22): all 65 tests pass; the real server ran in demo mode with SQLite; ingestion (JSON and text), search, alerts and the WebSocket stream (direct and through the Vite proxy) were exercised; the frontend production build succeeds; all six pages loaded in a real browser (Chromium) with no script errors, search/level filters and the Acknowledge button worked.

**Not run in the build environment:** the Docker/Compose setup, PostgreSQL, the Docker log collector, and the PowerShell scripts (no Docker or Windows available). They follow standard patterns, but if one fails on your machine, check that Docker is running or that `.env` exists, and see Troubleshooting.

## 17. Troubleshooting

| Problem | Fix |
|---------|-----|
| `running scripts is disabled` | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| Dashboard shows "Invalid API key" | Settings page -> enter the same value as `API_KEY` in `.env` |
| "Live stream offline" | Backend not running, or wrong API key |
| Port 8000 / 5173 in use | Stop the other program, or change the port in the run scripts and `frontend/vite.config.js` |
| Fresh data wanted | Stop the backend and delete `database\logs.db` |

## 18. Future enhancements

User login and roles, e-mail / Slack / webhook notifications, full-text search engine (OpenSearch), log-level sampling for very high volume, Kubernetes manifests, saved searches, multi-tenant API keys, ML-based anomaly detection.

## 19. Screenshots

| | |
|---|---|
| ![Log Explorer](docs/screenshots/log-explorer.png) | ![Services](docs/screenshots/services.png) |
| ![Alerts](docs/screenshots/alerts.png) | ![Analytics](docs/screenshots/analytics.png) |
| ![Settings](docs/screenshots/settings.png) | ![Mobile](docs/screenshots/mobile-overview.png) |

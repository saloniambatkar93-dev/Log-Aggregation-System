# Database

Tables are created automatically on start-up by SQLAlchemy (`backend/app/models/entities.py`). `schema.sql` shows the same structure for reference or manual PostgreSQL setup.

| Mode | How |
|------|-----|
| SQLite (default, demo) | Nothing to do. The file `database/logs.db` is created on first run. |
| PostgreSQL | Set `DATABASE_URL=postgresql+psycopg2://USER:PASSWORD@HOST:5432/DBNAME` in `.env`, or use `docker compose up`. |

Why two databases? SQLite needs no installation, so demo and tests work anywhere. PostgreSQL handles many writers and large data, so it is the production choice. SQLAlchemy lets the same code run on both.

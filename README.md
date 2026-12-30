# Server-Monitor

Disk monitoring for the COMMERCIAL FIRE PROTECTION servers.

| Folder | What it is |
|---|---|
| `probe/` | A small program on every server. It reads the disk usage (`df`) and sends it to the NOC every hour. |
| `noc/` | The NOC: a FastAPI web app at https://cnoc.fireprotected.com. It stores the reports, shows the dashboard (Microsoft sign-in) and sends a Slack report 3 times a day. |
| `deploy/` | Service files and the Apache settings for the servers. |
| `docs/` | [DEPLOY.md](docs/DEPLOY.md): servers, deploying, rollback, new servers. [CHECKLIST.md](docs/CHECKLIST.md): manual checks before a deploy. |

## The NOC's code

```
noc/
  main.py        starts the app: routers, login guard, session cookie
  core/          settings, database connection, locks (security.py), templates
  models/        database tables (SQLAlchemy)
  migrations/    database changes (Alembic)
  schemas/       the shape of data in and out (Pydantic)
  repositories/  database queries
  services/      the logic: status rules, saving reports, sign-in, Slack messages
  routers/       the endpoints: pages, api, probe, auth, system
  scripts/       send_slack_report (started by cron)
  tests/         pytest
```

A request goes `routers/` → `services/` → `repositories/` → `models/` → database.

## Running the NOC on a Mac

```
cd noc
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # then fill in the values (never commit .env)
alembic upgrade head          # creates cnoc.db
fastapi dev main.py           # http://localhost:8000
```

Before every commit: `ruff check .` and `pytest`. GitHub runs both on every push (Python 3.12, like the server).

# ReqTrace

## Problem

Small software teams need to record what clients approved and see what a proposed
change will affect. ReqTrace is designed to keep that history alongside requirements,
architecture, and tests.

## Demo scenario

A team approves requirements for a salon booking app. When the client asks for
appointment reminders, the team can review the affected design and tests before
approving a new baseline.

## Screenshots

The current backend exposes a health endpoint and interactive API documentation.

## Architecture diagram

See [Architecture](docs/architecture.md) for the planned system and data flows.

## Quick start

Use Python 3.12. From the repository root:

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

In PowerShell, activate with `./.venv/Scripts/Activate.ps1`. Open
[the health endpoint](http://127.0.0.1:8000/health) or
[the API docs](http://127.0.0.1:8000/docs).

For database development, run `docker compose up -d db` from the repository root.
Copy `backend/.env.example` to `backend/.env` and replace the example JWT secret.
The health endpoint runs independently of PostgreSQL.

## Tests

From `backend/`, run `python -m pytest`, `python -m ruff check .`, and
`python -m ruff format --check .`.

## Evaluation

Evaluation starts once the requirements audit and trace workflows are implemented.

## Project structure

- `backend/app/` has the FastAPI entry point, settings, session dependency, and early models.
- `backend/tests/` has the health endpoint test.
- `docs/` describes the planned architecture.
- `docker-compose.yml` defines the local PostgreSQL service.

## Limitations

This is an initial backend scaffold. The frontend, authentication, migrations, and
requirements workflows are pending.

## Licence

The repository does not currently declare a licence.

## AI usage

Built with ML AI Code. ReqTrace's planned AI workflow stages suggestions for human
review before a service applies any approved change.

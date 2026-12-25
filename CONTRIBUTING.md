# Contributing

## Branching
Trunk-based: `main` stays releasable. Work on `feat/…`, `fix/…` or `docs/…` branches and merge by pull request once CI is green.

## Before a pull request
    cd backend && ruff check . && ruff format --check . && pytest
    cd frontend && npm run lint && npm test && npm run build

## Conventions
Conventional commit prefixes (`feat:`, `fix:`, `docs:`, `test:`, `chore:`). Status changes go through `services/workflow.py`; SQL lives in `database/repositories.py` where it is reused.
Schema changes need `alembic revision --autogenerate -m "…"`.

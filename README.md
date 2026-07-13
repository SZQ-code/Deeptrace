# DeepTrace

DeepTrace is a controllable, recoverable, and evidence-grounded multi-agent research system.
It uses explicit workflow state, bounded tool use, claim-to-evidence links, and measurable
quality checks instead of relying on an unconstrained agent loop.

## Current status

V1 implementation is in progress. Phases 1–2 are complete: strict domain contracts,
vendor-neutral fake providers, the FastAPI health API, and a bounded LangGraph workflow with
plan approval, evidence normalization, supplemental research, report revision, quality scoring,
and JSON-safe checkpoint resume.

## Backend development

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m mypy src
```

Run the API:

```powershell
.\.venv\Scripts\python -m uvicorn deeptrace.main:app --reload
```

Then open `http://127.0.0.1:8000/api/v1/health`.

No API key is required for the default Fake Provider path.

## Design

- [V1 design specification](docs/superpowers/specs/2026-07-13-deeptrace-v1-design.md)
- [Implementation plan](docs/superpowers/plans/2026-07-13-deeptrace-v1-implementation.md)

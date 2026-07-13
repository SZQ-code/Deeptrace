# DeepTrace

[中文](README.md) · [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Evaluation](reports/evaluation/deeptrace-v1-offline.md) · [Demo script](docs/DEMO_SCRIPT.md)

DeepTrace is a controllable, resumable, evidence-grounded deep research agent. It coordinates Planner, Researcher, Verifier, Writer, and Auditor roles in a bounded LangGraph workflow, while deterministic application code owns budgets, evidence ingestion, claim-to-evidence mapping, and citation audits.

The project is designed as an AI Agent / LLM application engineering portfolio project. Its focus is the complete engineering loop around an agent: structured contracts, tool boundaries, human approval, failure recovery, live events, measurable quality, and reproducible delivery.

## V1 highlights

- Explicit LangGraph orchestration with hard limits for search, supplemental research, report revisions, runtime, and tokens.
- Automatic and plan-review modes, plus pause, resume, cancellation, checkpoints, and startup recovery.
- Swappable DeepSeek, Tavily, and deterministic Fake providers behind the same typed contracts.
- A deterministic Evidence Engine for URL canonicalization, content fingerprints, deduplication, source classification, and stable evidence IDs.
- Citation audits covering existence, claim support, source diversity, and conflict disclosure.
- FastAPI REST/SSE, PostgreSQL domain persistence and LangGraph checkpoints, and a React/TypeScript research console.
- A fixed 10-case offline snapshot evaluation with JSON and Markdown reports and no API-key requirement.
- A health-gated Docker Compose stack containing `web`, `api`, and `db`.

## Stack

| Area | Technologies |
| --- | --- |
| Agent runtime | Python 3.12, LangGraph, Pydantic |
| LLM and search | DeepSeek API, Tavily Search, Fake providers |
| API and streaming | FastAPI, REST, SSE, Uvicorn |
| Persistence and recovery | PostgreSQL 17, Alembic, LangGraph PostgreSQL Checkpointer |
| Frontend | React 19, TypeScript, Vite, responsive CSS |
| Quality and delivery | Pytest, Vitest, Playwright, Ruff, Mypy, Docker Compose, Nginx |

## Quick start

The default Fake-provider path requires no `.env` file and no API keys:

```powershell
cd D:\Goodcodes\Deeptrace
docker compose up --build -d --wait
docker compose ps
```

Open:

- Console: <http://127.0.0.1:5174>
- API health: <http://127.0.0.1:8000/api/v1/health>
- Swagger UI: <http://127.0.0.1:8000/docs>

Stop the stack while retaining PostgreSQL data:

```powershell
docker compose down
```

## Real providers

```powershell
Copy-Item .env.example .env
```

Set `DEEPTRACE_LLM_PROVIDER=deepseek`, `DEEPTRACE_SEARCH_PROVIDER=tavily`, and the two API key variables in `.env`, then run:

```powershell
docker compose up --build -d --wait api web
```

Missing credentials do not prevent API startup. Health output exposes a safe `missing_credentials` status, and real research requests receive an actionable `503` response without leaking secret values.

## Offline evaluation

```powershell
cd D:\Goodcodes\Deeptrace\backend
.\.venv\Scripts\python.exe -m deeptrace.evaluation --output-dir ..\reports\evaluation
```

The current `v1` offline snapshot regression passes 10/10 cases with 100% citation coverage, citation support, source diversity, and task completeness. These numbers measure the deterministic evidence and citation pipeline on repository snapshots; they are not a claim about live DeepSeek/Tavily quality or model accuracy.

The final V1 verification also passes 38 Pytest tests, 4 Vitest tests, and 1 Playwright browser E2E flow.

## Verification

```powershell
cd D:\Goodcodes\Deeptrace\backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy src

cd ..\frontend
npm test
npm run build
npm run test:e2e
```

See [Architecture](docs/ARCHITECTURE.md), [Demo script](docs/DEMO_SCRIPT.md), and the [V1 design specification](docs/superpowers/specs/2026-07-13-deeptrace-v1-design.md) for the detailed contracts and trade-offs.

## V1 scope

V1 is a single-user local demonstration. It does not include authentication, multi-tenancy, public cloud deployment, arbitrary shell execution, a generic tool marketplace, long-term memory, or cross-task RAG. Live-provider evaluation is intentionally not claimed because no real API credentials were configured for this release verification.

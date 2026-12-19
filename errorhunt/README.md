# ErrorHunt AI — Find. Understand. Remember. Resolve.
HackWithHyderabad 4.0. AI incident investigation with persistent Hindsight memory.

## Status (honest)
| Area | Status |
|---|---|
| FastAPI backend, auth (JWT), incidents, filters, log upload | Built, tested with mocks |
| 5-agent pipeline on Groq (tool-calling Memory Specialist) | Built; **not yet run against live Groq** |
| Hindsight Retain / Recall / Reflect (`hindsight-client`) | Built against verified SDK signatures; **not yet run against live Hindsight** |
| Memory on/off comparison API | Built (real measured durations; no accuracy score) |
| Log sanitising (secret redaction, injection flagging) | Built, tested |
| Band | **Not integrated.** Band desktop must be run by the team; SDK unverified |
| PostgreSQL migrations (Alembic) | Pending (tables auto-created at startup) |
| Prototype website (`frontend/prototype/index.html`) | Built. **Demo mode only**: static page, synthetic data, simulated agents; not connected to the backend, Groq or Hindsight |
| Production frontend (React/Vite) | Pending |
| Memory Explorer / Insights UI | Pending (APIs: /api/memory/*) |

Tests in `backend/tests` use a **mock LLM and mock Hindsight client** — they prove our logic, not the external services.

## Run
```
cp .env.example .env   # fill GROQ_API_KEY, HINDSIGHT_BASE_URL, HINDSIGHT_API_KEY
docker compose up --build
# seed 15 SYNTHETIC incidents (run on your machine; DB is exposed on localhost:5432)
cd backend && pip install -r requirements.txt
DATABASE_URL=postgresql+psycopg://errorhunt:errorhunt@localhost:5432/errorhunt python ../scripts/seed_demo.py --retain
```
Local tests: `cd backend && pip install -r requirements.txt && pytest`

## Key endpoints
`POST /api/auth/register|login`, `POST/GET /api/incidents`, `POST /api/incidents/{id}/investigate?use_memory=`,
`POST /api/incidents/{id}/compare`, `POST /api/incidents/{id}/feedback` (retains verified outcome in Hindsight),
`GET /api/memory/status|recall`, `POST /api/memory/reflect`, `GET /api/analytics/summary`.
Docs at `/docs`.

## Safety
Only engineer-verified feedback is retained; AI hypotheses are labelled unverified. Remediation always requires human approval; nothing is executed.

## Prototype website
Open `frontend/prototype/index.html` in a browser (no build step). It is a clearly labelled demo-mode simulation of the dashboard, investigation flow, Memory Explorer and memory on/off comparison.

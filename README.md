# Retry Ledger

A payment recovery decision system built for the Razorpay AI Buildathon 2026 — Track 03: AI Revenue Recovery.

When a payment fails, Retry Ledger evaluates recovery actions using calibrated machine learning, applies deterministic safety and policy controls, executes the approved action in safe stub mode, and records the complete decision trail.

**SIMULATED — NOT REAL REVENUE.** All monetary figures in this project are estimates from a documented synthetic simulator and do not represent real production revenue.

## Key Features

- Deterministic payment-failure perception with LLM fallback only for ambiguous decline codes
- Five calibrated, per-action ML models (scikit-learn) estimating recovery probability
- Expected Value (EV) based decisioning
- A deterministic, seven-rule policy engine that can override the ML-preferred action
- Safe stub execution with accurate Razorpay semantics (no real payment actions)
- Append-only, application-level audit trail
- Offline policy evaluation via Inverse Propensity Scoring (IPS) and Doubly Robust (DR) estimation
- Bootstrap 95% confidence intervals on all policy-value estimates
- Fully reproducible, seeded data/training/evaluation pipeline
- Docker Compose deployment (frontend, backend, PostgreSQL)
- PostgreSQL-backed persistence

## Architecture
```bash
Perception
↓
Decision / Expected Value
↓
Control / Policy
↓
Execution
↓
Audit
```

A separate **Offline Evaluation** layer consumes the logged decision data to estimate policy value (IPS/DR) independently of the live decision pipeline, without ever running experimental policies against real traffic.

- **Perception**: resolves a payment-failure's decline code through a deterministic lookup table; unrecognized codes fall back to an LLM classifier that can only output a structured cause category, confidence, and rationale — it never selects an action or touches money.
- **Decision / EV**: five independently trained, calibrated models (one per candidate action) estimate probability of success; Expected Value is computed for each action.
- **Control / Policy**: a deterministic engine of seven rules evaluates EV-ranked actions and selects the highest-ranked action that satisfies every rule — it can override the ML's top preference.
- **Execution**: carries out the approved action through a safe, stub-mode executor; the interface is architected for real Razorpay test-mode integration but no live credentials or calls are used in this deployment.
- **Audit**: records every decision and execution event, append-only at the application layer.

## How the Decision Works

For each candidate action, Expected Value is calculated as:
```bash
retry-ledger/
├── backend/ # FastAPI application
│ ├── app/
│ │ ├── api/ # HTTP route handlers
│ │ ├── perception/ # deterministic + LLM cause classification
│ │ ├── decision/ # EV engine
│ │ ├── policy/ # deterministic policy rules + engine
│ │ ├── execution/ # stub/Razorpay executor
│ │ ├── orchestration/ # pipeline wiring
│ │ ├── audit/ # append-only audit ledger
│ │ └── db/ # models, migrations
│ ├── tests/
│ └── Dockerfile
├── simulator/ # synthetic bank-failure data generator
├── ml/ # feature engineering, training, offline evaluation
│ ├── artifacts/ # trained models, metrics (DVC-tracked)
│ └── tests/
├── data/ # raw + split datasets (DVC-tracked)
├── frontend/ # React/Vite dashboard
│ ├── src/
│ │ ├── pages/ # Live Decision, Decisions List, Decision Detail, Metrics
│ │ ├── components/
│ │ └── api/
│ ├── Dockerfile
│ └── nginx.conf
├── .github/workflows/ # CI pipeline
├── docker-compose.yml
└── mlruns/ # MLflow experiment tracking
```

## Local Development

**Backend** (from `backend/`):
```bash
python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Frontend** (from `frontend/`):
```bash
npm install
npm run dev
```
Open `http://localhost:5173`.

**Database**: `docker compose up -d postgres` from the project root, or run PostgreSQL yourself and set `DATABASE_URL` accordingly.

## Docker Deployment

From the project root:
```bash
docker compose up -d --build
```

This starts three services:
- `postgres` — PostgreSQL with persistent named-volume storage
- `backend` — FastAPI, with the trained ML artifacts baked directly into the image at build time (no host bind mount required for deployment)
- `frontend` — the production Vite build, served via nginx with SPA fallback routing

Frontend: `http://localhost:3000`. Backend: `http://localhost:8000`.

## Environment Variables

| Variable | Component | Notes |
|---|---|---|
| `DATABASE_URL` | backend | PostgreSQL connection string |
| `APP_ENV` | backend | `development` / `test` |
| `LOG_LEVEL` | backend | e.g. `INFO` |
| `GROQ_API_KEY` | backend | optional; empty by default, LLM fallback path only |
| `MODEL_NAME` | backend | LLM model identifier for the Groq-compatible endpoint |
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` | backend | optional; not required, stub execution mode needs no credentials |
| `CORS_ALLOWED_ORIGINS` | backend | comma-separated list of allowed frontend origins |
| `VITE_API_BASE_URL` | frontend | **build-time** variable — the backend URL the frontend calls; must be set before `npm run build` / the Docker image build |

Copy `.env.example` to `.env` in each of `backend/` and `frontend/` and adjust values as needed. Never commit real secrets.

## API

| Endpoint | Description |
|---|---|
| `GET /health` | Liveness check |
| `POST /events/payment_failed` | Submits a payment-failure event; runs the full Perception → Decision → Policy → Execution → Audit pipeline and returns the resulting decision and execution result |
| `GET /decisions` | Paginated, filterable list of past decisions (filters: `merchant_id`, `final_action`) |
| `GET /decisions/{payment_id}` | Full trace for one decision: payment event, EV table, policy trace, and audit trail |
| `GET /metrics/comparison` | Serves the locked offline evaluation artifacts (model quality + policy value), unmodified |

## Testing

**120 passed, 0 failed, 0 skipped**

- Backend: 111 passed
- Simulator: 2 passed
- ML: 7 passed

Run locally:
```bash
cd backend && pytest -v
cd .. && python -m pytest simulator/tests/ -v
python -m pytest ml/tests/ -v
```

## Production / Buildathon Limitations

- Execution runs in safe **stub/test mode** — no real payment actions are ever taken, and no real Razorpay credentials are required.
- All evaluation figures are **simulated**, not derived from real transaction data.
- **No DVC remote** is configured; reproducibility is demonstrated through the seeded pipeline and CI, not remote data storage.
- No automated frontend test suite exists; frontend behavior was verified manually.
- The `retry_after_24h` action model shows weaker predictive quality on its validation split — documented, not hidden.
- Offline IPS/DR evaluation does **not** prove production superiority over the baseline at the current sample size — confidence intervals overlap and DR reverses the point-estimate ranking.
- The audit trail's append-only guarantee is enforced at the application layer, not the database layer.
- A real production deployment would require genuine Razorpay credentials wired into the existing (currently unused) adapter interface, and further live validation before trusting these offline estimates operationally.

## Demo Flow (5–10 minutes)

1. **Live Decision View** — introduce the pipeline
2. **Scenario 1** — low-risk payment, automated recovery, no override
3. **Scenario 2** — high-value AFA transaction, policy overrides ML, escalates to a human
4. **Decisions List** — browse historical decisions
5. **Decision Detail** — full trace and audit history for one decision
6. **Metrics Dashboard** — the honest evaluation finding: a modest estimated advantage that current evidence cannot yet prove is statistically real

## License

See [LICENSE](./LICENSE).
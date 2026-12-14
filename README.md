# MediBridge AI — Phase 1

MediBridge AI is a full-stack pharmaceutical supply-chain workspace for hospital networks. Phase 2 adds hospital ownership controls, medicine catalogue management, FEFO inventory, expiry alerts, auditable stock movements, daily consumption records, and live inventory pages while preserving the Phase 1 authentication and 3D shell.

## Stack

- **Frontend:** React, Vite, TypeScript, Tailwind CSS, React Three Fiber, Drei
- **Backend:** FastAPI, SQLAlchemy, Alembic, JWT, bcrypt
- **Database:** PostgreSQL 16 via Docker Compose

## Prerequisites

- Node.js 20+
- Python 3.11+
- Docker Desktop

## Setup

```powershell
docker compose up -d db
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env
```

Update `backend/.env` with a strong `JWT_SECRET_KEY` before deployment. The included values are development-only.

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

The API is available at `http://127.0.0.1:8001`. OpenAPI docs are at `/docs`.

To bootstrap the first development administrator, run this private CLI command from `backend`:

```powershell
python -m app.cli create-admin
```

It prompts for the admin email and name, then uses hidden password prompts for the password and confirmation. The command creates an `ADMIN` with no hospital association, refuses to create a second admin, and does not expose an HTTP registration route for admins. Apply the Alembic migrations first and keep the command available only to trusted operators.

To create the Phase 2 demo dataset after the database is available:

```powershell
cd backend
python seed.py
```

This creates 3 hospitals, 10 medicines, multiple batches with active/expiring dates, and an admin account: `admin@medibridge.demo` / `AdminDemo123!`. These are synthetic credentials for local development only.

To add the expanded experimental inventory dataset without changing existing users or inventory, run:

```powershell
cd backend
python seed_demo_data.py
```

The idempotent demo seeder adds 10 synthetic medicines, 3 uniquely named hospitals, 20 batches, stock-in/stock-out history, and daily consumption records. It includes expired, expiring-soon, healthy, low, excess, and zero-stock scenarios for dashboard testing. Re-running it skips records already identified by their deterministic names, batch numbers, transaction notes, and consumption keys.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## API endpoints

- `GET /api/health` — database-backed health check
- `POST /api/auth/register` — create a hospital account and hospital record
- `POST /api/auth/login` — receive a short-lived JWT bearer token
- `GET /api/auth/me` — return the authenticated user
- `GET/POST/PUT/DELETE /api/hospitals` — admin CRUD; hospital users can only read their own hospital
- `GET/POST /api/medicines` — catalogue browse; only admins can add medicines
- `GET/POST /api/inventory/batches` — expiry-aware inventory batches with duplicate protection
- `GET/POST /api/inventory/transactions` — FEFO stock-out, stock-in, adjustment, and audit history
- `GET/POST /api/inventory/consumption` — daily medicine consumption records

Registration accepts `ADMIN` and `HOSPITAL` roles. Hospital accounts require hospital name, city, and state. Passwords are bcrypt-hashed and JWT expiration is configurable through the backend environment.

Inventory APIs enforce hospital ownership for every hospital-scoped request. Admins may pass `hospital_id` to manage the network. Batch uniqueness is enforced at the database level per hospital and medicine. Stock mutations run in one SQLAlchemy transaction, reject negative or expired stock-out, and select the earliest non-expired batches first when no batch is supplied. `LOW_STOCK_THRESHOLD` and `EXPIRY_WARNING_DAYS` control alert calculations.

## Tests and production build

```powershell
cd backend
pytest

cd ..\frontend
npm run build
```

The backend test suite uses an isolated SQLite database for fast tests while production configuration defaults to PostgreSQL. The application creates the initial tables on startup; Alembic is included for future migration revisions.

The Phase 2 migration is `backend/alembic/versions/20261213_0001_phase2_inventory.py`. Apply migrations with `alembic upgrade head` from `backend` when using a database managed through Alembic.

## Security notes

- `.env` files are ignored by Git; only `.env.example` files are committed.
- Change `JWT_SECRET_KEY` for every deployed environment.
- CORS is limited to `FRONTEND_ORIGIN`.
- Password inputs enforce a minimum length of eight characters and are never returned from the API.

## Scope

This repository intentionally stops at Phase 2. Shipment workflows, notifications, and advanced supply-chain analytics are not implemented yet.


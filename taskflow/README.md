# TaskFlow

TaskFlow is a full-stack project management workspace with a React/Vite frontend and FastAPI + SQLite backend. It includes JWT authentication, projects, tasks, members, dashboard metrics, activity logs, and analytics.

## Run locally

```bash
pnpm install
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --host 0.0.0.0 --port 3000
```

For frontend-only development, use `pnpm dev` (Vite on port 3000) and set `VITE_API_URL=http://localhost:8000`. For the integrated experience, build the frontend with `pnpm build` and run FastAPI; it serves the generated `dist` directory when present.

The API seeds a demo workspace on first start. Demo credentials: `demo@taskflow.app` / `demo1234`. Change the password in a real deployment. SQLite is created at `TASKFLOW_DB` or `./taskflow.db`.

## Structure

`frontend/` contains the Vite application, `backend/` contains the FastAPI service and SQLite schema, and `public/manus-routes.json` contains the page manifest used by the managed preview.

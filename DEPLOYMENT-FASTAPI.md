# Deploy the FastAPI + HTML/CSS/JS app

This is a **separate** deployment from the Streamlit app. The Streamlit
deployment, `requirements.txt`, `app.py`, and `src/dashboard/ui/` are not
modified by it and stay available as the reference implementation.

## What runs

One FastAPI process serves `/api/*` and the React build in `web/`. The
Docker image builds the frontend in a Node stage, then copies the output
into the Python image. It reuses the existing repositories, services, AI
workflows, prompts, exports, and SQLite history store.

- One uvicorn worker
- In-memory, tab-scoped sessions
- Generation jobs in a two-thread pool, polled by the browser
- `data/app.sqlite3` for generation history (ephemeral on Render free)

## Frontend stack

React 18, React Router v6, React Query, Tailwind CSS v4, and shadcn/ui
components (Radix primitives and cmdk). Vite builds the app into `web/`,
which FastAPI serves. The old plain HTML/CSS/JS files are gone.

## Local

First-time setup:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"
.venv/Scripts/python.exe -m pip install -r requirements-api.txt
cd frontend
npm ci
npm run build
cd ..
.venv/Scripts/python.exe -m uvicorn dashboard.api.main:app --port 8000
```

For frontend development with hot reload:

```bash
# terminal 1: API
.venv/Scripts/python.exe -m uvicorn dashboard.api.main:app --port 8000

# terminal 2: React dev server
cd frontend
npm run dev
```

Vite serves <http://localhost:5173> and proxies `/api` to port 8000.
`npm run build` writes the production files to `web/`, which is what
FastAPI and the Docker image serve. React Router routes (`/history`,
`/settings`) fall back to the same `index.html` on the server.

Open <http://localhost:8000>. Without Metabase credentials the app uses
the synthetic sample data and shows the sample banner, exactly like the
Streamlit app.

Run the tests:

```bash
.venv/Scripts/python.exe -m pytest -q
```

## Render free

1. Push the branch that contains `Dockerfile`, `render.yaml`, and
   `frontend/`. The Docker build runs `npm ci` and `npm run build`.
2. In Render: **New → Blueprint**, connect
   `HuzaifaZaidi/AgenticAI_Content_dashboard`, and select the branch in
   `render.yaml` (currently `HuzaifaZaidi/Version3`).
3. Set the two secret values when Render asks:
   - `METABASE_URL`
   - `METABASE_API_KEY`

   Use the same values currently held in Streamlit Community Cloud
   secrets. Do not put them in the repository or in `.env`.
4. Deploy. Render provides an `https://….onrender.com` URL and the health
   check is `/api/health`.
5. Open the URL and verify:
   - the sidebar says **Data: LIVE Metabase** (or **SAMPLE** with the
     warning if the credentials are wrong);
   - **Settings** says `Status: Not configured`;
   - enter a DeepSeek key, and the status becomes
     `Configured for this session`;
   - select a cohort, expand to a lesson, generate, preview, download,
     and check **Generation History**.

The [Render CLI](https://render.com/docs/cli) can also deploy the
blueprint with `render blueprint launch`, after `render login`.

## Free-tier behaviour

- The service sleeps after inactivity. The first request pays a cold
  start, in-memory sessions (including the DeepSeek key) are lost, and
  the SQLite history resets on every spin-down or deploy.
- A page refresh also loses the session key, matching Streamlit.
- Polling keeps the instance awake during a generation. Closing the tab
  mid-job loses that job; retry after reopening.
- Durable history needs a paid instance with a persistent disk.

## Security

- The Metabase key and DeepSeek keys stay server-side. The browser only
  receives generated artifacts.
- The app is public, with no login, like the Streamlit deployment today.
- Per-IP request limits and per-session generation limits guard the
  public URL.
- A strict Content-Security-Policy allows only same-origin scripts and
  styles; generated HTML is sanitised and previewed in a sandboxed iframe.

## Cutover

Keep the Streamlit app deployed until the new app passes the parity
checklist in `docs/superpowers/plans/2026-11-12-parity-checklist.md`.
Neither app writes to Strapi or the source databases.

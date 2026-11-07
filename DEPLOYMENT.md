# Deploy to Streamlit Community Cloud

The repository contains code only. Secrets live in the Streamlit Cloud app's
**Secrets** panel; the local `.env` file is gitignored, never committed, and
not used in the deployed app.

## 1. Push `main`

```bash
git push origin main
```

The app deploys from the `main` branch and `app.py` at the repository root.

## 2. Create the app

1. Sign in at <https://share.streamlit.io>.
2. Choose **New app** → **Deploy a public app from GitHub**.
3. Repository: `HuzaifaZaidi/AgenticAI_Content_dashboard`
4. Branch: `main`
5. Main file path: `app.py`

## 3. Add secrets

Open **Advanced settings → Secrets** and paste TOML values. Replace every
placeholder with the real value; do not commit this block.

```toml
DEEPSEEK_API_KEY = "your-deepseek-key"
DEEPSEEK_MODEL = "deepseek-flash"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"

METABASE_URL = "https://your-metabase-host"
METABASE_API_KEY = "your-metabase-key"

HTML_CDN_BASE_URL = ""

APP_ENV = "production"
```

`APP_ENV = "production"` makes the Settings page read-only. To change the
model or key later, edit these secrets and reboot the app; do not try to edit
the container's filesystem.

## 4. Deploy and verify

Click **Deploy**. In the app:

- The sidebar should say **Data: LIVE Metabase**.
- The counts line should show the live totals.
- **Settings** should show `Status: Configured` and `Status: Editing is
  disabled in production`, with no editable form.

If the sidebar says **Data: SAMPLE**, `METABASE_URL` or `METABASE_API_KEY` is
missing or wrong; the banner shows the connection error.

## Behaviour in production

| Item | Behaviour |
|---|---|
| Secrets | Read from Streamlit Cloud secrets via `st.secrets`; environment variables win if both exist |
| Settings page | Read-only; shows whether the key is configured and the current model |
| Generation history | SQLite on the container filesystem; resets on reboot/redeploy |
| Source databases | Read-only `SELECT` queries only |
| API key | Never rendered, logged, or committed |

## Security notes

- `.env` and `.streamlit/secrets.toml` are gitignored.
- GitHub Actions or repository secrets are for CI; the running app reads the
  Streamlit Cloud secrets panel.
- If a key is ever exposed, rotate it in DeepSeek and update the Cloud secret.
- The Settings page never displays an existing key. It only shows
  `Configured` / `Not configured` and accepts a replacement.

## Local development

Keep using `.env` (copy `.env.example`). With `APP_ENV` unset or
`development`, the Settings page remains editable and writes to the local
gitignored `.env`.

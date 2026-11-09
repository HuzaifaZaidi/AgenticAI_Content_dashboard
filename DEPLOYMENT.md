# Deploy Alma Content Studio to Streamlit Community Cloud

The repository contains code only. There is **no DeepSeek API key** in the
repo, in the local `.env`, or in the deployment secrets. Each user enters their
own key in the app's **Settings** page; it lives only in that browser session.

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

## 3. Add app secrets — no DeepSeek key

Open **Advanced settings → Secrets** and add only the app-level configuration.
Replace every placeholder with the real value; do not commit this block.

```toml
DEEPSEEK_MODEL = "deepseek-flash"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"

METABASE_URL = "https://your-metabase-host"
METABASE_API_KEY = "your-metabase-key"

HTML_CDN_BASE_URL = ""
```

Do **not** add `DEEPSEEK_API_KEY`. The app never reads a DeepSeek key from the
environment, `st.secrets`, or `.env`; each user supplies their own key in
Settings. If an old `DEEPSEEK_API_KEY` is still in the Cloud secrets, delete it.

`METABASE_API_KEY` is app-level data access, not a DeepSeek key. `DEEPSEEK_MODEL`
and `DEEPSEEK_BASE_URL` are only defaults; users can change the model in
Settings for their session.

## 4. Deploy and verify

Click **Deploy**. In the app:

- The sidebar should say **Data: LIVE Metabase**.
- The counts line should show the live totals.
- Open **Settings**: it should say `Status: Not configured`. Enter any valid
  DeepSeek key and model, save, and the status becomes
  `Configured for this session`.
- Return to **Curriculum**, select a lesson, and Generate should be enabled.
- Open the app in a **second browser session** (or incognito): it should start
  at `Status: Not configured`, proving one user's key is not shared.

If the sidebar says **Data: SAMPLE**, `METABASE_URL` or `METABASE_API_KEY` is
missing or wrong; the banner shows the connection error.

## Behaviour in production

| Item | Behaviour |
|---|---|
| DeepSeek API key | Entered per browser session in Settings; never written to disk, never committed, never shared between users |
| Settings page | Always editable; the key is a password field and is never displayed |
| Provider | Built per session and deliberately **not cached**, because `st.cache_resource` is shared across sessions |
| Metabase credentials | App-level, from Streamlit Cloud secrets |
| Generation history | SQLite on the container filesystem; resets on reboot/redeploy |
| Source databases | Read-only `SELECT` queries only |
| App name | Alma Content Studio |

## Security notes

- `.env` and `.streamlit/secrets.toml` are gitignored; there is no DeepSeek key
  in either the repo or its history.
- The key exists only in server memory for the current browser session. It is
  never rendered, logged, or sent anywhere except the DeepSeek API.
- A reload or reboot clears the session key; the user enters it again.
- There is no app login. Anyone with the Cloud link can use the curriculum and
  enter their own key. The curriculum data is read-only and contains no
  student data. If the link itself must be private, add access control at the
  hosting layer.

## Local development

Copy `.env.example` for non-secret configuration (model, base URL, Metabase).
Do not put a DeepSeek key in `.env`. Run the app, open **Settings**, and enter
your key for that session:

```bash
.venv/Scripts/python.exe -m streamlit run app.py
```

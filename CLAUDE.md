# CLAUDE.md

## Project

Project 4: Alma Content Studio (formerly Program Internal Dashboard) for
AlmaBetter. An internal tool to explore the existing curriculum, understand
student journeys, and generate reviewable HTML lessons and MCQ quizzes using
DeepSeek. Source data is read-only. Nothing is published back to Strapi.

Current phase: Phase 3 (build). Design and plan are in `docs/superpowers/`.
See `notes.md` for decisions, verified facts, and open questions. Update it
whenever a decision is made.

## Read first

- `notes.md` — decision log, verified schema facts, open questions.
- `references/Team Projects - Build and Learn with AI.md` — requirements and
  checkpoints. Read sections selectively.
- `references/schema.json` — 1.6 MB, 567 tables. **Never read it whole.**
  Query it with Python. `references/schema-graph.html` is for humans in a
  browser, not for model context.

## Hard rules

- Source databases are strictly read-only. No INSERT, UPDATE, DELETE, ALTER,
  DROP, TRUNCATE, or CREATE. No exceptions.
- Never print, log, or commit secrets. Credentials live in
  `~/.claude/settings.json`, never in this repository.
- Ask before installing packages, connecting to external systems, or adding
  dependencies.
- Do not send student-identifiable data to external AI models.
- Do not publish generated content to Strapi.
- Never claim success without verification. Never edit a test to hide a
  failure.

## Working style

- One step at a time. Explain what, why, and how before acting.
- The user is learning agentic AI: explain concepts in plain language, define
  jargon on first use, and say why one approach was chosen over alternatives.
- Make small commits. Tell the user what is being committed before committing.
- Do not make significant architectural decisions without discussion.
- State uncertainty plainly. Do not invent database relationships or metrics.

## Commands

```bash
# Install (once)
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"

# Run the app
.venv/Scripts/python.exe -m streamlit run app.py

# Test
.venv/Scripts/python.exe -m pytest -q
```

Never install packages globally. Never commit `.env` or `.venv`.

Streamlit reruns `app.py` on save but keeps already-imported modules in memory.
After editing anything under `src/`, restart the Streamlit server.

## Claude Code setup status

- Custom subagent: `.claude/agents/code-reviewer.md` (review only)
- Custom skill: not created yet
- Project hook: `.claude/hooks/guard.py` on PreToolUse for Bash and Read.
  Blocks global pip installs, staging or reading `.env`, and commits with
  `.env` staged. Orca's global hooks are also registered.
- MCP server: `.mcp.json` defines `app-db-readonly`, a read-only SQLite tool
  with a SELECT-only guard. Project MCP servers need approval in a new session.

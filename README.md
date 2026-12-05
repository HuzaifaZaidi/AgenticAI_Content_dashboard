# Alma Content Studio

**An AI-assisted curriculum exploration and content-generation dashboard built with Streamlit, DeepSeek, and Metabase.**

Alma Content Studio helps program and curriculum teams explore structured course content, inspect lesson resources, generate lesson material and multiple-choice quizzes, review the generated output, and export it for further use.

The application uses a **read-only connection to source curriculum data**. Generated content and generation history are stored separately in an app-owned SQLite database; the application does not publish changes back to Strapi.

---

## Overview

Curriculum content is distributed across courses, cohorts, tracks, modules, chapters, and lessons. Finding the right lesson and creating consistent learning material manually can be time-consuming.

Alma Content Studio provides a single interface to:

- Browse curriculum structure through a hierarchical explorer.
- Navigate from course and cohort to linked tracks, modules, chapters, and lessons.
- Inspect lesson activities and available learning resources.
- Generate HTML lesson material from an available lesson source using DeepSeek.
- Generate structured MCQ quizzes with configurable question counts.
- Review generated lesson and quiz output in the application.
- Export lesson content as HTML and quizzes as Excel workbooks.
- Review previous generations and their metadata in a history view.

## Key Features

### 1. Curriculum Explorer

- Explore curriculum through a hierarchical, course-first navigation flow.
- Browse courses/curricula, cohorts, tracks, modules, chapters, and lessons.
- Expand only the branches needed for navigation.
- Search for a cohort across courses.
- View lesson identifiers and associated activities.
- Distinguish live Metabase data from synthetic sample data in the interface.
- Keep the source curriculum connection read-only.

### 2. Lesson Source Resolution

A lesson may have content in Markdown or reference external learning resources. Before generation, the application attempts to resolve usable source material.

Supported source types include:

- Lesson Markdown content
- Google Colab notebooks
- GitHub Gists
- Notion pages
- HTML learning pages
- Assignment and project activity descriptions as fallback material

The resolver follows a defined source priority and falls back when a linked source cannot be retrieved or does not provide usable content. Lessons without a usable source cannot be generated from.

### 3. AI Lesson Generation

- Select a lesson from the curriculum explorer.
- Resolve its source material.
- Send the source and generation instructions to DeepSeek.
- Generate structured HTML lesson content.
- Sanitize generated HTML before preview and export.

### 4. AI Quiz Generation

- Generate multiple-choice questions from the selected lesson's source material.
- Choose preset question counts or a custom count.
- Validate the generated quiz structure.
- Enforce four distinct options per question, a valid correct-answer index, and explanations.
- Retry once when the generated response fails validation.
- Shuffle answer options deterministically and remap the correct-answer index.

The quiz generator uses structured validation to reduce malformed or incomplete outputs.

### 5. Review and Export

Generated material can be reviewed in the dashboard before export.

- Preview generated lesson HTML.
- Review quiz questions, choices, correct answers, explanations, and difficulty.
- Download lesson output as a standalone HTML file.
- Export quizzes as Excel workbooks in the configured TMC-compatible format.

### 6. Generation History

The application stores generation records in its own SQLite database, separate from the source curriculum systems.

History records include generation metadata such as lesson, generation type, model, prompt version, source information, token usage, timestamp, and generated output.

### 7. Read-only MCP Database Tool

The repository also includes an optional MCP server for inspecting the app's SQLite generation database.

- Exposes a read-only query tool.
- Accepts one SELECT statement per request.
- Rejects write and DDL statements.
- Opens SQLite in read-only mode.
- Limits returned rows.

This MCP server is a development/inspection utility, not a requirement for running the Streamlit dashboard.

---

## Architecture

The application is organized into UI, service, AI provider, repository, and storage layers.

```text
                    Streamlit Application
                             |
              +--------------+--------------+
              |              |              |
          Curriculum       History        Settings
          Explorer          View        Model / API Key
              |
       Explorer Service
              |
       Repository Interface
              |
       +------+------+
       |             |
   Metabase       Sample Data
   Repository     Repository
       |
 Read-only curriculum data


             Lesson Generation Workflow
                         |
                  Select Lesson
                         |
                 Resolve Source
                         |
              +----------+----------+
              |                     |
        Lesson Generator       Quiz Generator
              |                     |
          DeepSeek API           DeepSeek API
              |                     |
       HTML Validation       Quiz Schema Validation
       / Sanitization        / Retry / Answer Mapping
              |                     |
       Lesson Preview         Quiz Preview
              |                     |
         HTML Export           Excel Export


             Application-owned Storage
                         |
                     SQLite
                         |
              Generation History


          Optional MCP Inspection Server
                         |
                  SQLite Read-only
                    SELECT Tool
```

### Design Decisions

| Decision | Rationale |
|---|---|
| Streamlit UI | Provides an interactive Python dashboard without a separate frontend application |
| Repository abstraction | Separates curriculum data access from the UI and allows live and sample data sources |
| Read-only source access | Protects existing curriculum systems from accidental modification |
| Workflow-based AI generation | Lesson and quiz generation have fixed steps, so deterministic workflows are simpler to test and operate than an autonomous agent |
| Pydantic validation | Enforces predictable structures for generated content |
| App-owned SQLite | Keeps generation history separate from read-only source databases |
| Per-session API key | Prevents one public app user's DeepSeek key from being reused by another session |

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Language | Python 3.12+ |
| UI | Streamlit |
| LLM | DeepSeek |
| LLM API integration | OpenAI-compatible Python client |
| Data validation | Pydantic |
| Curriculum source | Metabase API |
| Source systems | Strapi and related curriculum data |
| App storage | SQLite |
| HTML processing | Bleach |
| Notebook processing | Python JSON and source extraction |
| Excel export | OpenPyXL |
| Testing | Pytest |
| Optional integration | Model Context Protocol (MCP) |
| Development workflow | Git, Claude Code, project-level hooks and instructions |
| Deployment | Streamlit Community Cloud |

---

## Project Structure

```text
AgenticAI_Content_dashboard/
|
|-- app.py
|-- pyproject.toml
|-- requirements.txt
|-- runtime.txt
|-- .env.example
|-- DEPLOYMENT.md
|-- CLAUDE.md
|-- notes.md
|
|-- data/
|   |-- sample_curriculum.json
|
|-- docs/
|   |-- problem-statement.md
|   |-- PROJECT_GUIDE.html
|
|-- prompts/
|   |-- lesson_v1.md
|   |-- quiz_v1.md
|   |-- quiz_v2.md
|   |-- quiz_v3.md
|
|-- samples/
|   |-- course_lessons_probe.csv
|   |-- journey_path_probe.csv
|   |-- journey_track_probe.csv
|
|-- src/dashboard/
|   |-- ai/
|   |   |-- deepseek.py
|   |   |-- provider.py
|   |   |-- schemas.py
|   |
|   |-- repositories/
|   |   |-- base.py
|   |   |-- factory.py
|   |   |-- metabase.py
|   |   |-- metabase_client.py
|   |   |-- sample.py
|   |
|   |-- services/
|   |   |-- explorer.py
|   |   |-- export_service.py
|   |   |-- html_sanitizer.py
|   |   |-- lesson_generator.py
|   |   |-- quiz_generator.py
|   |   |-- sources.py
|   |   |-- tree.py
|   |
|   |-- storage/
|   |   |-- db.py
|   |
|   |-- ui/
|       |-- curriculum.py
|       |-- history.py
|       |-- settings.py
|
|-- tests/
|   |-- test_config.py
|   |-- test_explorer.py
|   |-- test_export.py
|   |-- test_lesson_generator.py
|   |-- test_quiz_generator.py
|   |-- test_metabase_repository.py
|   |-- ...
|
|-- references/
|-- .claude/
```

---

## Getting Started

### Prerequisites

- Python 3.12 or later
- Git
- A DeepSeek API key for AI generation
- Metabase URL and API key for live curriculum data (optional when using sample data)

### 1. Clone the repository

```bash
git clone https://github.com/HuzaifaZaidi/AgenticAI_Content_dashboard.git
cd AgenticAI_Content_dashboard
```

### 2. Create and activate a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For development and testing, install the project with its development dependencies:

```bash
pip install -e ".[dev]"
```

### 4. Configure the application

Copy the example environment file:

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

Configure non-secret defaults as needed:

```env
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash
APP_DB_PATH=data/app.sqlite3
AI_TIMEOUT_SECONDS=60

METABASE_URL=
METABASE_API_KEY=
HTML_CDN_BASE_URL=
```

**DeepSeek key handling:** The application asks each user to enter their own DeepSeek API key in the Settings page. The key is kept in that browser session and is not read from `.env` or Streamlit Cloud secrets. Do not commit API keys or secrets.

**Live curriculum data:** Configure `METABASE_URL` and `METABASE_API_KEY` through the environment or deployment secrets to enable the live Metabase repository. If live Metabase configuration is unavailable, the application uses the included synthetic sample curriculum and identifies that source in the UI.

### 5. Run the dashboard

```bash
python -m streamlit run app.py
```

Open the local URL printed by Streamlit, normally:

```text
http://localhost:8501
```

### 6. Configure AI generation

1. Open the **Settings** page in the dashboard.
2. Enter your DeepSeek API key.
3. Select or confirm the model.
4. Save the settings for the current browser session.
5. Navigate to **Curriculum**, select a lesson with a usable source, and start generation.

---

## Running Tests

Run the test suite from the repository root:

```bash
python -m pytest -q
```

The tests cover key application areas, including configuration, repository behavior, curriculum exploration, source resolution, lesson and quiz generation, HTML sanitization, export, storage, and the read-only MCP query guard.

Some tests use mocks or sample data; a passing test suite does not by itself verify access to a live Metabase instance or a live DeepSeek API.

---

## Deployment

The application is configured for Streamlit Community Cloud.

High-level deployment steps:

1. Push the repository to GitHub.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/).
3. Create a new app from `HuzaifaZaidi/AgenticAI_Content_dashboard`.
4. Select branch `main` and main file `app.py`.
5. Configure non-secret application settings in Streamlit Cloud secrets.
6. Deploy and verify the data source and session-specific AI configuration.

See [DEPLOYMENT.md](DEPLOYMENT.md) for the detailed deployment procedure and verification checklist.

---

## Security and Data Handling

- Source curriculum data is accessed in read-only mode.
- The application does not publish or write generated content back to Strapi.
- DeepSeek API keys are entered by each user in the Settings page and held in session state.
- Never commit `.env`, Streamlit secrets, API keys, or database credentials.
- The optional MCP server only exposes a constrained, read-only SELECT interface to the app-owned SQLite database.
- The application is an internal-tool prototype; deployment access controls should be configured according to the sensitivity of the curriculum data.

---

## Current Limitations

- AI generation requires a valid DeepSeek API key entered in the current browser session.
- Live curriculum exploration requires reachable Metabase configuration; otherwise the app falls back to synthetic sample data.
- A lesson needs a usable source before generation can run.
- External source retrieval depends on the availability and accessibility of the referenced resource.
- SQLite generation history is stored on the application filesystem. On ephemeral hosting, it may be reset by container restart or redeployment.
- The application does not publish content to Strapi.
- The app does not provide user authentication or role-based access control by itself.
- The optional MCP server is a local development/inspection utility.

## Future Improvements

Potential areas for further development include:

- More comprehensive automated evaluation of generated lesson and quiz quality.
- Persistent storage for generation history across deployments.
- Additional source adapters and clearer source diagnostics.
- Richer review and editing workflows.
- Stronger deployment access controls for internal use.
- Operational monitoring for model usage, latency, and generation failures.

---

## Author

**Huzaifa Zaidi**

- GitHub: [@HuzaifaZaidi](https://github.com/HuzaifaZaidi)
- Project: [AgenticAI_Content_dashboard](https://github.com/HuzaifaZaidi/AgenticAI_Content_dashboard)

---

*This repository is an AI-assisted curriculum exploration and content-generation project. The AI generation steps are implemented as validated workflows rather than an autonomous multi-agent system.*

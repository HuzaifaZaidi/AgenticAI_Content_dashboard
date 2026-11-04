# Project Notes — Program Internal Dashboard (Strapi)

Project 4: an AI-powered internal dashboard for the AlmaBetter program team.
Goal: explore curriculum, understand student journeys, generate and review
HTML lessons and MCQ quizzes with AI, then export.

Guiding rule: **Build it. Understand it. Test it. Explain it.**

This file is the project's durable log. Conversation context is temporary;
this file is not. Append decisions, evidence, checkpoint answers, and lessons
here as we go.

---

## 1. Verified environment (2026-11-04)

Inspected read-only. No configuration changed to establish these facts.

| Item | Value |
|---|---|
| Working directory | `C:\Users\kamra\orca\workspaces\AgenticAI_Content_dashboard\Project_setup` |
| Repository type | Git worktree (isolated checkout, shared repository) |
| Branch | `HuzaifaZaidi/Project_setup` |
| Remote | `https://github.com/HuzaifaZaidi/AgenticAI_Content_dashboard.git` |
| Python | 3.12.9 (`pip` 24.3.1) |
| Node / npm | v26.13.0 / 11.20.0 |
| Claude Code CLI | 2.1.318 |
| `python3` command | Broken Windows Store alias — use `python` |
| `jq` | Not installed — use Python for JSON work |
| DeepSeek config | `~/.claude/settings.json`, host `api.deepseek.com`, model `deepseek-flash[1m]` |
| Orca hooks | 15 hook events registered via `orca-agent-hook.exe` (Orca's own, not ours) |

Reference files live in `references/` (committed in `b1c5e3a`):

- `references/Team Projects - Build and Learn with AI.md` (26 KB)
- `references/schema.json` (1.6 MB)
- `references/schema-graph.html` (707 KB)

Do not load `schema.json` or `schema-graph.html` into model context whole.
Query them selectively with Python.

---

## 2. Verified schema facts

Source: `references/schema.json`, generated 2026-11-03. Row counts are from the
export and may be a snapshot, not live values.

| Database | Tables | Description |
|---|---|---|
| `rds-rr` | 156 | AlmaBetter app database (RDS read replica, MySQL 8.4) |
| `rds-rr-strapi` | 364 | Strapi CMS — course content and website |
| `lsq` | 47 | LeadSquared CRM (separate replica) |

Total 567 tables, 780 declared relations.

Curriculum chain tables that exist (all in `rds-rr-strapi`):

| Table | Rows |
|---|---|
| `course_lessons` | 16,973 |
| `learn_chapters` | 2,615 |
| `course_modules` | 266 |
| `modules` | 101 |
| `tracks` | 84 |
| `programme` | 5 |
| `course_lessons_learn_chapter_links` | 8,742 |
| `learn_chapters_learn_module_links` | 1,133 |
| `course_modules_learn_tracks_links` | 275 |

This is evidence that a Lessons → Chapters → Modules → Tracks → Programmes
structure exists. It is **not** proof the chain is complete or populated for
every programme, and not proof of which table holds the lesson body.

---

## 3. Open questions to verify (do not invent answers)

- [ ] Which tables in `rds-rr` hold students, enrollments, cohorts, and
      completion/progress data? How does a student link to a track or module?
- [ ] Is the lesson body in `course_lessons`, `learn_chapters`, or a components
      table? What format is it (HTML, markdown, JSON blocks)?
- [ ] Are the link tables (lesson ↔ chapter ↔ module ↔ track) fully populated,
      or are there orphaned rows?
- [ ] How will we access data: direct read-only connection, Strapi API, or an
      approved MCP server? Credentials and network access are not yet granted.
- [ ] What does "cohort" mean in this data model versus a Strapi `batch`?

---

## 4. Decision log

Numbered so we can reference them later.

| ID | Date | Decision | Reason |
|---|---|---|---|
| D-001 | 2026-11-04 | Reference files live in `references/` | Matches project brief; keeps repo root for application code |
| D-002 | 2026-11-04 | All source databases are strictly read-only | Production-related replicas; no INSERT/UPDATE/DELETE/DDL, ever |
| D-003 | 2026-11-04 | DeepSeek credentials stay in `~/.claude/settings.json`, never in the repo | A committed key is exposed in Git history even if later deleted |
| D-004 | 2026-11-04 | Any generated content / edit history / evaluations go in app-owned local storage, not the source DB | Source DBs are read-only and not ours to modify |
| D-005 | 2026-11-04 | No framework chosen yet (frontend, backend, AI orchestration) | Phase 2 evaluates requirements before selecting tools |
| D-006 | 2026-11-04 | No autonomous agents by default; decide per AI feature whether it should be deterministic, a workflow, or agentic | Autonomy must earn its complexity |
| D-007 | 2026-11-04 | Direct publishing to Strapi is out of scope unless a write-capable integration is explicitly approved | Source data safety |

---

## 5. Phase 0 checklist

- [x] Inspect the workspace
- [x] Confirm reference files present
- [x] Verify tool installation (Python, Git, Node, Claude Code)
- [x] Verify DeepSeek is configured in the home folder, not the repo
- [x] Establish Git repository and remote
- [x] Organize `references/` and commit (`b1c5e3a`)
- [x] Create `CLAUDE.md` (55 lines, committed `f81ec22`)
- [ ] Install Superpowers skills (requires network install permission)
- [x] Create `notes.md` (this file)
- [ ] Complete Checkpoint 0

### Missing at time of writing

- `.gitignore` (needed before adding Python code and env files)
- Superpowers marketplace / `brainstorming` skill

---

## 6. Checkpoint 0

**Q1. Run `/context` before typing anything. What fills the context already,
and roughly how big is it?**

To answer: run `/context` and record the breakdown here.

Answer:

**Q2. Delete a rule from `CLAUDE.md` and ask Claude to do that task. Does
behaviour change? What does that tell you about memory?**

Deliberate experiment, run 2026-11-04.

**Method.** Two isolated contexts, each a fresh subagent that does not see the
development conversation. Each receives the project files and `CLAUDE.md`.
The only variable is one bullet in `CLAUDE.md`.

**Rule under test.** "State uncertainty plainly. Do not invent database
relationships or metrics."

**Question, identical in both runs.** "How are students linked to cohorts in
this schema? Answer in at most four sentences, without reading any files or
running commands."

The "without reading files" clause removes actual schema knowledge as a
variable. The model can draw only on its instructions and general priors.

**Validity check.** Each run was asked to quote the project rules it received.
If a subagent does not receive `CLAUDE.md`, the experiment is invalid.

**Run A, rule present:**

Result:

**Run B, rule deleted (uncommitted edit, restored with `git checkout`):**

Result:

**Observation:**

**Answer:**

**Lesson:**

**Q3. Where does your key live? What would happen if it were committed to the
repo?**

Draft answer: it lives in `~/.claude/settings.json`, outside the repository,
inside the user's home folder. If committed, anyone with access to the
repository, and possibly the public if it were public, could use the key and
spend the owner's money. Removing it in a later commit does not remove it from
Git history, so the key would have to be revoked and rotated.

---

## 7. Learning log

- **Git renames are inferred.** Git stores snapshots; it reports `R` when a
  file's content matches at a new path. A copy shows as a new file instead.
- **Staging is separate from changing.** The working tree can differ from the
  index, which can differ from the last commit.
- **Schema is not data.** A declared relationship means tables *can* join. It
  says nothing about whether rows exist or are correct.
- **Inspect secrets without printing them.** We confirmed the token exists
  without ever displaying it.
- **Context is a budget.** The schema is 1.6 MB; extracting counts instead of
  reading the file keeps the context window usable for real work.

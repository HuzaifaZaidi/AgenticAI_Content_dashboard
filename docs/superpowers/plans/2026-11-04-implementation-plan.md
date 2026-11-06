# Implementation Plan — Program Internal Dashboard

Date: 2026-11-04. Follows
`docs/superpowers/specs/2026-11-04-program-dashboard-design.md`.

Rule for every task: **write the test first, then the code, then commit.**
No task is done until its tests pass and the manual check works.

## 1. AI call sheet

Pricing from DeepSeek's public pricing page, `deepseek-flash`, peak rates:
input $0.30 per 1M tokens, output $1.20 per 1M tokens. Off-peak is half.

| # | Call | Input | Output (JSON shape) | Model | Est. tokens in/out | Cost per run (peak) | Runs | On failure |
|---|---|---|---|---|---|---|---|---|
| 1 | Lesson generator | Lesson Markdown (capped), track/module/chapter names | `{title, objectives[], sections[{heading, body_html}], key_takeaways[], full_html}` | deepseek-flash | 2k–4k / 1.5k–3k | $0.0024–$0.0048 | Per lesson, on demand | One retry with the validation error; then show error, keep source |
| 2 | Quiz generator | Same input | `{questions[{question, options[4], correct_index, correct_explanation, incorrect_explanation, difficulty}]}` | deepseek-flash | 2k–4k / 1k–2k | $0.0018–$0.0036 | Per lesson, on demand | Same |
| 3 | Evaluator (not in MVP) | Generated artifact + source | `{scores{}, failures[], notes}` | deepseek-flash | 3k–6k / 0.3k–0.8k | ~$0.002–$0.003 | Per artifact, optional | Record "not evaluated"; never blocks human review |

**Cost at 1,000 lessons/day (calls 1 + 2), peak:** about $4.20–$8.40 per day,
**$126–$252 per month**. Off-peak: half. Most expensive call: the lesson
generator, because its output is largest. Reduce it by capping section count
and lesson length, not by splitting into many calls.

**If one call had to be removed:** the evaluator. Human review plus automated
structural checks cover most of its value. Removing either generator removes
the product's purpose.

## 2. Workflow vs agent

Both shipped calls are workflows: code decides every step (fetch, prompt,
parse, validate, retry, render). There is no tool selection and no branching on
model judgment. The evaluator, if added, is also a workflow.

## 3. Context design

- **Must see:** the lesson Markdown, its position (track/module/chapter names),
  the output schema, and the content rules.
- **Must never see:** student names, emails, enrollment or progress data,
  author identities, other lessons, credentials.
- **Tools:** none. The model cannot fetch anything; all context is in the prompt.

## 4. Tasks

### P1 — Skeleton and configuration
Files: `pyproject.toml`, `.gitignore`, `src/dashboard/config.py`, `tests/`.
Test: config reads environment with safe defaults and never logs secrets.
Done: `pytest` passes; `streamlit run` shows a placeholder page.

### P2 — Models and sample repository
Files: `src/dashboard/models.py`, `repositories/base.py`,
`repositories/sample.py`, `tests/fixtures/curriculum_sample.json`,
`tests/test_sample_repository.py`.
Test: tree assembles in order; journeys reverse-derive from a track; a track
with no journeys returns an empty list, not an error.
Fixtures are clearly marked **synthetic**, not real curriculum.
Done: the repository contract passes against fixtures.

### P3 — Explorer UI
Files: `src/dashboard/ui/explorer.py`, `app.py`, service tests.
Test: service builds the track tree; selecting a track loads only its modules
(no eager lesson fetch); the journey panel is derived.
Done: sidebar navigates tracks, modules, chapters, and lessons from fixtures.

### P4 — Lesson view
Files: `ui/lesson_view.py`.
Test: Markdown renders; empty content shows a clear message.
Done: selecting a lesson shows its path and source.

### P5 — AI provider interface
Files: `ai/provider.py`, `ai/deepseek.py`, `tests/test_provider.py`.
Test: fake provider returns valid and invalid JSON; timeout raises a typed
error; no network in tests.
Done: `complete_json(system, user, schema)` works with the fake and with
DeepSeek when a key is present.

### P6 — Lesson generator
Files: `prompts/lesson_v1.md`, `services/lesson_generator.py`,
`ai/schemas.py`, `services/html_sanitizer.py`.
Test: schema validation; sanitizer removes `script`, `iframe`, event handlers;
one retry on invalid output; second failure surfaces an error.
Done: generate a lesson from a real sample, preview sanitized HTML.

### P7 — Quiz generator
Files: `prompts/quiz_v1.md`, `services/quiz_generator.py`, `ui/quiz_view.py`.
Test: exactly 4 options; `correct_index` 0–3; explanations required; duplicate
options rejected; HTML in questions escaped.
Done: rendered 4-option quiz with correct/incorrect explanations.

### P8 — Export
Files: `services/export_service.py`, `tests/test_export.py`.
Test: TMC headers match the reference file exactly; `CorAns` is 1-based;
extra options blank; HTML export is standalone; filenames are safe.
Done: downloads produce importable `.xlsx` and `.html`.

### P9 — Persistence and approval
Files: `storage/db.py`, `services/approval.py`, migrations in code.
Test: generation rows record model, prompt version, tokens, latency; approval
is required before export; edits create a new row, never overwrite history.
Done: restarting the app preserves generations and approvals.

### P10 — Evaluation harness
Files: `evals/cases/`, `evals/runner.py`, `evals/checks.py`.
Test: runner executes a fake case end to end; structural checks fail on a
deliberately broken artifact.
Done: 20–50 golden cases can be run in Phase 4.

## 5. Definition of done (every task)

1. Test written first and passing.
2. Manual check performed and described.
3. No secrets or student data in code, logs, or commits.
4. `notes.md` updated if a decision changed.
5. One small commit with a clear message.

## 6. Risks

| Risk | Mitigation |
|---|---|
| No MySQL credentials | Sample repository; one interface to swap |
| Model ID or pricing changes | Verify before P5; costs measured, not assumed |
| Prompt quality | Golden set in Phase 4; prompt versioning |
| Streamlit reruns losing state | Keep state in `st.session_state`; logic stays in services |
| Large journeys (1,000+ lessons) | Lazy loading; never fetch children eagerly |
| Unsafe generated HTML | Allowlist sanitizer; test adversarial inputs |

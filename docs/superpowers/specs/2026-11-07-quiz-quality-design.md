# Quiz quality: concept questions, not document recall

Date: 2026-11-07
Status: proposed

## Why

Live quizzes test the lesson document instead of the subject. All 8 questions
in the first live quiz (lesson 3933, "Business Metrics 101") referred to the
lesson's own structure:

- "According to the lesson, what are business metrics?"
- "The module's theme is summarized by which idea?"
- "Under the Primary Goal, learners should be able to differentiate between
  which two items?"
- "By the end of the module, learners should be equipped to do what with the
  most effective metrics?"

A learner who understands business metrics but has never seen this document
cannot answer them. They reward memorising the agenda.

Cause: `prompts/quiz_v2.md` only requires questions to be "answerable from the
provided lesson source alone". It never says to test the subject or to avoid
referring to the document. The source itself opens with a session agenda
("Session Flow", "Learning Objective", "Theme", "Primary Goal"), so the model
treats that agenda as testable content.

A second limit: both `services/sources.py` (`MAX_SOURCE_CHARS`) and
`services/quiz_generator.py` (`MAX_CONTENT_CHARS`) cut the source at 20,000
characters. Lesson 3933 is longer, so its dashboard-metrics and case-study
sections never reach the model.

## Goals

- Questions test concepts taught in the lesson: definitions, why they matter,
  relationships, comparisons, and applied judgements.
- Every question stands alone. A learner who never saw the lesson can read and
  answer it.
- Explanations explain the concept, not the document, and avoid "the lesson
  says" wording wherever that is possible.
- A deliberate mix of concept recall and short applied scenarios.
- The document-recall failure in questions cannot reach the UI, even if the
  model ignores the prompt.

## Non-goals

- Changing the quiz schema, option shuffling, difficulty handling, TMC export,
  or the UI.
- Grading question quality beyond the meta-language check. There is no
  evaluation harness (P10) and this change does not build one.

## Anti-goals

- Questions that name the lesson, module, session, source, instructor, or
  "learners".
- Questions that ask what the document says, lists, emphasises, or is organised
  around.
- Inventing facts the source does not contain.

## Approach

Chosen: **B — prompt v3 plus a validation guard.**

Alternatives considered:

- **A, prompt only:** cheap, but the model demonstrably follows the agenda and
  there is no guarantee against drift. Rejected because it cannot guarantee the
  fix.
- **C, two AI calls (extract concepts, then write questions):** strongest
  isolation from the document, but doubles tokens and latency, and adds a
  second prompt to maintain. Rejected for now; revisit if quality is still
  poor after B.

## Design

### 1. New prompt `prompts/quiz_v3.md`

`PROMPT_VERSION` becomes `quiz_v3` and the generator loads the new file.
Rules added to the System section:

- Test the subject taught by the source, not the source itself.
- Ignore navigation and meta material: session flow, agenda, learning
  objectives, theme, primary goals, "what did we learn", summaries, activity
  instructions, and instructor notes. They are not quiz content.
- Never ask what the lesson, module, chapter, session, source, instructor, or
  "learners" say, mention, name, list, emphasise, or are organised around.
- Every question must make sense to someone who has never seen the lesson. Do
  not use "according to the lesson", "in this session", "the module", "the
  source", "as shown", or similar.
- Ask about the concept itself: what it is, why it matters, how two concepts
  differ, which concept fits a situation, what follows from it.
- Mix concept questions with applied scenarios. A scenario is a short
  realistic situation answerable from the source; do not invent facts.
- Explanations explain the subject, not the document. Avoid "the lesson
  says/states/lists" and similar wording. Where a source reference is truly
  unavoidable, keep it neutral; this is a preference, not a hard ban.
- `correct_explanation` and `incorrect_explanation` may be identical when one
  explanation covers both why the answer is right and why the others are
  wrong. Do not manufacture a difference just to fill both fields.
- The existing grounding, four-option, single-correct, and difficulty rules
  stay. The requirement that `incorrect_explanation` works for any of the
  three wrong options stays, but the same text may also serve as
  `correct_explanation`.

### 2. Validation guard in `services/quiz_generator.py`

A new pure function checks each generated question and returns the first
matched meta phrase, or `None`. Patterns (case-insensitive) target
document-referential sentences, not topic words, so a legitimate question such
as "What is the primary goal of a KPI?" is not rejected:

- `according to the (lesson|source|module|chapter|session|instructor)`
- `the (lesson|module|chapter|session|source|instructor) (says|states|mentions|
  describes|lists|names|defines|emphasises|explains|covers|is summarised)`
- `(in|from) (this|the) (lesson|module|chapter|session|source)` at a sentence
  start or after a verb
- `(learning objective|session flow)`
- `(module|lesson|session)'s (theme|objective|goal)`
- `(theme|objective) is summarised by`
- `by the end of the (module|lesson|session)`
- `(learners|students) should`
- `explicitly (named|mentioned|listed|stated)`
- `as (shown|mentioned|stated|discussed) (in|above|earlier)`
- `what did we learn`

Only the `question` text is checked. Explanations are prompt-guided, not
validated: some lessons may make a source reference unavoidable, and a hard
rejection would block those quizzes entirely.

If any question matches, generation raises `ValueError` with the question
number and matched phrase. The existing one-retry loop appends that reason to
the retry prompt, so the model sees the offending question and the rule. If the
retry also matches, `QuizGenerationError` surfaces the reason. No new retry
mechanism is added.

### 3. Do not repeat an identical explanation in the quiz view

The schema already allows the two explanations to be the same. The UI currently
renders both unconditionally (`ui/curriculum.py:87-88`). When they are equal,
show the "If incorrect" line only if it differs from the correct explanation.
The Excel export keeps both columns as-is; the sheet contract does not change.

### 4. Raise the source cap from 20,000 to 40,000 characters

Both `services/sources.py:MAX_SOURCE_CHARS` and
`services/quiz_generator.py:MAX_CONTENT_CHARS` become 40,000, kept equal. This
lets the later sections of long lessons reach the model. Cost is bounded: at
most 20,000 extra characters, roughly 5,000 input tokens per call.

## Tests

- Every meta pattern is rejected; a set of legitimate concept questions passes.
- A fake provider returning a meta question first and a valid quiz second
  produces a retry whose prompt contains the matched phrase, then succeeds.
- Two meta attempts raise `QuizGenerationError`.
- The prompt file contains the no-meta rules, the explanation guidance, and the
  version is `quiz_v3`.
- Identical explanations render once in the quiz view; different explanations
  render twice. The Excel export still writes both fields.
- A source longer than 40,000 characters is truncated to exactly 40,000 in
  both the resolver and the quiz generator.
- The full existing suite stays green.

## Left to the builder

Exact pattern wording and the test fixtures for legitimate questions. Any
pattern that misfires on a real quiz can be narrowed without changing this
design.

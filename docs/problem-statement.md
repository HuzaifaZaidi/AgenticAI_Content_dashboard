# Problem Statement — Phase 1

Status: draft for confirmation, 2026-11-04.

## Who

- **Primary (assumed):** curriculum designers on AlmaBetter's program team.
  They write and improve lessons and quizzes, and currently do it manually.
- **Secondary:** program managers who need to see how tracks, modules,
  chapters, and lessons fit together.
- **Not users:** learners. This is an internal tool with no student-facing
  surface.

The primary-user role is an assumption: the stated pain is "slow content
creation," which points at curriculum designers rather than managers.

## Problem

1. Writing lesson HTML and MCQ quizzes is slow and manual.
2. Strapi curriculum is spread across tracks, modules, chapters, and lessons.
   The hierarchy is hard to browse and the relationships are hard to verify.
3. Generated content needs review, editing, validation, and a consistent
   structure before anyone can trust it.

## Success for the MVP

1. **Explore.** A read-only tree or graph view of real Strapi curriculum,
   navigable by hierarchy. Final visual design is open for discussion.
2. **Generate.** Select a real lesson and produce an HTML lesson and an MCQ
   quiz with DeepSeek.
3. **Review.** HTML preview, editing, structural and safety validation, quiz
   validation, and human approval.
4. **Export.** Download the approved content.
5. **Safety.** No writes to Strapi. No student-identifiable data sent to the
   model.

## Explicitly out of scope for the MVP

- Publishing or writing back to Strapi.
- Student journey analytics beyond what the data actually supports.
- User accounts, roles, and multi-tenancy.
- Generating whole modules or chapters. Start with one lesson; revisit later.

## Must be verified before design is final

- Which table holds the lesson body, and what format it is
  (`course_lessons` vs `learn_chapters`).
- How the hierarchy is actually populated, including orphaned links.
- How read-only database access will be granted (credentials not yet issued).
- Whether any student progress data exists and is safe to display in aggregate.

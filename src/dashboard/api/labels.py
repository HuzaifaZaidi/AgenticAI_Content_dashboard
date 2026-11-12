"""Display labels, copied from the Streamlit UI rules.

Duplicate names are never merged; they are disambiguated with ids so two
different nodes cannot look identical.
"""

from __future__ import annotations

from collections import Counter

from dashboard.models import Cohort, Course, Track

UNASSIGNED_COURSE_ID = 0
UNASSIGNED_COURSE_NAME = "Cohorts without a verified curriculum"
COHORT_PLACEHOLDER = "— choose a cohort —"


def course_labels(courses: list[Course]) -> dict[int, str]:
    counts = Counter(course.name for course in courses)
    return {
        course.id: (
            course.name
            if counts[course.name] == 1
            else f"{course.name} · #{course.id}"
        )
        for course in courses
    }


def track_labels(tracks: list[Track]) -> dict[int, str]:
    counts = Counter(track.name for track in tracks)
    labels: dict[int, str] = {}
    for track in tracks:
        base = track.name or f"Track #{track.id}"
        if counts[track.name] == 1:
            labels[track.id] = base
            continue
        parts = [base]
        if track.track_type:
            parts.append(track.track_type)
        parts.append(f"#{track.id}")
        labels[track.id] = " · ".join(parts)
    return labels


def find_labels(
    pairs: list[tuple[Course, Cohort]],
) -> dict[tuple[int, str], str]:
    cohort_counts = Counter(cohort.name for _course, cohort in pairs)
    course_counts = Counter(course.name for course, _cohort in pairs)
    labels: dict[tuple[int, str], str] = {}
    for course, cohort in pairs:
        base = cohort.name or f"Cohort {cohort.id[:8]}"
        label = f"{base} — {course.name}"
        if course_counts[course.name] > 1:
            label += f" · course #{course.id}"
        if cohort_counts[cohort.name] > 1:
            label += f" (#{cohort.id[:8]})"
        labels[(course.id, cohort.id)] = label
    return labels

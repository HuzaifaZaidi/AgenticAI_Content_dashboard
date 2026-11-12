from dashboard.api.labels import course_labels, find_labels, track_labels
from dashboard.models import Cohort, Course, Track


def test_unique_course_name_is_unchanged():
    assert course_labels([Course(id=1, name="Course")]) == {1: "Course"}


def test_duplicate_course_names_get_ids():
    labels = course_labels(
        [Course(id=1, name="Course"), Course(id=2, name="Course")]
    )

    assert labels == {1: "Course · #1", 2: "Course · #2"}


def test_unique_track_name_is_unchanged():
    labels = track_labels(
        [Track(id=1, course_id=1, name="Track")]
    )

    assert labels == {1: "Track"}


def test_duplicate_track_names_get_type_and_id():
    labels = track_labels(
        [
            Track(id=1, course_id=1, name="AI", track_type="specialisation"),
            Track(id=2, course_id=1, name="AI", track_type="elective"),
        ]
    )

    assert labels == {
        1: "AI · specialisation · #1",
        2: "AI · elective · #2",
    }


def test_cohort_label_names_the_course():
    labels = find_labels(
        [(Course(id=1, name="Course"), Cohort(id="c1", name="Cohort", course_id=1))]
    )

    assert labels == {(1, "c1"): "Cohort — Course"}


def test_duplicate_course_and_cohort_names_are_disambiguated():
    pairs = [
        (Course(id=1, name="Course"), Cohort(id="c1", name="Cohort", course_id=1)),
        (Course(id=2, name="Course"), Cohort(id="c1", name="Cohort", course_id=2)),
    ]

    labels = find_labels(pairs)

    assert labels[(1, "c1")] == "Cohort — Course · course #1 (#c1)"
    assert labels[(2, "c1")] == "Cohort — Course · course #2 (#c1)"


def test_unnamed_cohort_gets_an_id_fallback():
    labels = find_labels(
        [(Course(id=1, name="Course"), Cohort(id="abcdef123456", name="", course_id=1))]
    )

    assert labels[(1, "abcdef123456")] == "Cohort abcdef12 — Course"

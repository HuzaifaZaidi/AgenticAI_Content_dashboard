import json

import pytest

from dashboard.models import CurriculumCounts
from dashboard.repositories.base import NotFoundError
from dashboard.repositories.metabase import MetabaseCurriculumRepository


class FakeMetabaseClient:
    def __init__(self, responses):
        self.responses = responses
        self.queries = []

    def query(self, database, sql):
        self.queries.append((database, sql))
        for marker, rows in self.responses.items():
            if marker in sql:
                return rows
        raise AssertionError(f"unexpected query: {sql[:160]}")


def make_repo():
    responses = {
        "FROM cohort": [
            ["c1", "Cohort A", "data-science", "2025-01-10"],
            ["c2", "Cohort B", "web3", "2025-02-10"],
            ["c3", "Cohort C", "data-science", "2025-03-10"],
            ["c4", "Cohort D", "web3", "2025-04-10"],
        ],
        "FROM components_course_cohorts": [
            [1, "c1", "Cohort A"],
            [2, "c2", "Cohort B"],
            [5, "c-missing", "Component Only"],
            [6, "c3", "Cohort C"],
            [7, "c4", "Cohort D"],
        ],
        "FROM user_journeys_components": [
            [3, 1],
            [4, 2],
            [5, 5],
            [6, 6],
            [7, 7],
        ],
        "FROM user_journeys_learn_content_links": [
            [3, 2],
            [3, 3],
            [4, 3],
            [5, 2],
        ],
        "FROM user_journeys_alma_x_learn_content_links": [
            [6, 3],
        ],
        "FROM course_contents": [
            [2, "Content Two", "content-two", "t47\nt44\nt64\nobsolete\nt65\nt66"],
            [3, "Content Three", "content-three", "t70"],
        ],
        "FROM tracks_learn_content_links": [
            [44, 2],
            [47, 2],
            [64, 2],
            [65, 2],
            [66, 2],
            [68, 2],
            [69, 2],
            [70, 3],
        ],
        "FROM tracks": [
            [1, "Track One", "foundation", "t1", "m2\nm1"],
            [33, "AI Engineering", "specialisation", "t33", ""],
            [44, "Frontend Engineering", "foundation", "t44", "m3"],
            [47, "AI Engineering", "specialisation", "t47", "m47"],
            [64, "AI Engineering", "specialisation", "t64", "m64"],
            [65, "Data", "foundation", "t65", "m65"],
            [66, "Agentic", "industry", "t66", "m66"],
            [68, "Unordered Track", "industry", "t68", "m68"],
            [69, "Zzz Empty Track", "foundation", "t69", ""],
            [70, "Other Content Track", "foundation", "t70", "m70"],
        ],
        "SELECT id, name, slug, chapter_order FROM course_modules": [
            [3, "Module 3", "m3", "c67"],
            [10, "Module One", "m1", "c2\nc1"],
            [11, "Module Two", "m2", ""],
            [47, "Module 47", "m47", ""],
            [64, "Module 64", "m64", ""],
            [65, "Module 65", "m65", ""],
            [66, "Module 66", "m66", ""],
            [68, "Module 68", "m68", ""],
            [70, "Module 70", "m70", ""],
            [99, "Unlinked Module", "m99", ""],
        ],
        "FROM course_modules_learn_tracks_links": [
            [3, 44],
            [10, 1],
            [11, 1],
            [47, 47],
            [64, 64],
            [65, 65],
            [66, 66],
            [68, 68],
            [70, 70],
            [99, 33],
        ],
        "FROM learn_chapters_learn_module_links": [
            [67, 3],
            [100, 10],
            [101, 10],
            [102, 11],
            [470, 47],
            [640, 64],
            [650, 65],
            [660, 66],
            [680, 68],
            [700, 70],
            [990, 99],
        ],
        "SELECT DISTINCT l.learn_chapter_id": [
            [67],
            [100],
            [101],
            [102],
            [470],
            [640],
            [650],
            [660],
            [680],
            [700],
            [990],
        ],
        "FROM learn_chapters WHERE id IN": [
            [67, "JavaScript Fundamentals", "c67", "l47"],
            [100, "Chapter One", "c1", "l2\nl1"],
            [101, "Chapter Two", "c2", ""],
            [102, "Chapter Three", "c3", ""],
            [470, "Chapter 47", "c47", ""],
            [640, "Chapter 64", "c64", ""],
            [650, "Chapter 65", "c65", ""],
            [660, "Chapter 66", "c66", ""],
            [680, "Chapter 68", "c68", ""],
            [700, "Chapter 70", "c70", ""],
            [990, "Chapter 99", "c99", ""],
        ],
        "COUNT(DISTINCT": [[7]],
        "FROM course_lessons c WHERE c.id": [
            [
                1000,
                "Lesson One",
                "l1",
                "### Lesson",
                "course-videos/x.mp4",
                "https://cdn/x.m3u8",
                "colab_1.html",
                "",
                "https://gist/1",
                "https://colab/1",
                "3801a19a561780cf95d5e862b2f2fe85",
                "",
                "",
            ]
        ],
        "course_lessons_learn_assessment_links l JOIN learn_assessments": [
            [5, "Python Basics", "quiz", 10]
        ],
        "course_lessons_peer_review_assessment_links l JOIN learn_assessments": [],
        "course_lessons_learn_assignment_links l JOIN learn_assignments": [
            ["Calculator", "https://assign/1", "Build a calculator."]
        ],
        "course_lessons_coding_assessment_links l JOIN coding_assessments": [],
        "course_lessons_learn_project_links l JOIN learn_projects": [],
        "learn_assessments_components": [["A000GX70XW57"]],
        "FROM assessment_details": [
            [json.dumps([{"q": index} for index in range(30)])]
        ],
        "FROM user_journeys j": [[9001, "dataScience", "pro_live"]],
        "FROM course_lessons c JOIN": [
            [1000, "Lesson One", "l1"],
            [1001, "Lesson Two", "l2"],
        ],
    }
    client = FakeMetabaseClient(responses)
    return MetabaseCurriculumRepository(client), client


def test_courses_are_course_contents_not_master_tracks():
    repo, _ = make_repo()

    assert [course.name for course in repo.list_courses()] == [
        "Content Three",
        "Content Two",
    ]
    assert repo.get_course(2).id == 2


def test_only_tracks_linked_to_the_course_content_are_returned():
    repo, _ = make_repo()

    assert [track.id for track in repo.list_tracks(2)] == [
        47,
        44,
        64,
        65,
        66,
        68,
        69,
    ]
    assert 33 not in [track.id for track in repo.list_tracks(2)]


def test_linked_track_without_authored_lessons_is_still_listed():
    repo, _ = make_repo()

    assert 69 in [track.id for track in repo.list_tracks(2)]
    assert repo.list_modules(69) == []


def test_obsolete_track_order_slugs_are_ignored():
    repo, _ = make_repo()

    assert [track.id for track in repo.list_tracks(2)] == [
        47,
        44,
        64,
        65,
        66,
        68,
        69,
    ]


def test_unlisted_tracks_fall_back_after_ordered_tracks():
    repo, _ = make_repo()

    # 68 and 69 have slugs absent from track_order, so they sort last by name.
    assert [track.id for track in repo.list_tracks(2)][-2:] == [68, 69]


def test_duplicate_track_names_keep_distinct_ids():
    repo, _ = make_repo()

    tracks = repo.list_tracks(2)
    assert [track.id for track in tracks if track.name == "AI Engineering"] == [
        47,
        64,
    ]


def test_cohorts_come_from_the_journey_component_chain():
    repo, _ = make_repo()

    assert [cohort.name for cohort in repo.list_cohorts(2)] == [
        "Cohort A",
        "Component Only",
    ]
    assert [cohort.name for cohort in repo.list_cohorts(3)] == [
        "Cohort C",
        "Cohort B",
        "Cohort A",
    ]


def test_alma_x_journey_link_recovers_a_cohort():
    repo, _ = make_repo()

    assert "Cohort C" in [cohort.name for cohort in repo.list_cohorts(3)]


def test_unassigned_cohorts_are_listed():
    repo, _ = make_repo()

    assert [cohort.name for cohort in repo.list_unassigned_cohorts()] == [
        "Cohort D"
    ]
    assert repo.list_unassigned_cohorts()[0].course_id is None


def test_cohort_linked_to_two_contents_appears_under_both():
    repo, _ = make_repo()

    for course_id in (2, 3):
        cohort = next(
            cohort
            for cohort in repo.list_cohorts(course_id)
            if cohort.name == "Cohort A"
        )
        assert cohort.course_id == course_id


def test_component_without_an_rr_cohort_row_keeps_its_component_name():
    repo, _ = make_repo()

    cohort = next(
        cohort
        for cohort in repo.list_cohorts(2)
        if cohort.name == "Component Only"
    )
    assert cohort.course_type == ""
    assert cohort.start_date == ""


def test_unknown_course_raises():
    repo, _ = make_repo()

    with pytest.raises(NotFoundError):
        repo.list_cohorts(999)
    with pytest.raises(NotFoundError):
        repo.get_course(999)


def test_tracks_without_a_master_name_are_kept():
    repo, _ = make_repo()

    assert 47 in [track.id for track in repo.list_tracks(2)]


def test_track_type_is_exposed():
    repo, _ = make_repo()

    tracks = {track.id: track for track in repo.list_tracks(2)}
    assert tracks[44].track_type == "foundation"
    assert tracks[44].name == "Frontend Engineering"


def test_counts_are_reachable_only():
    repo, _ = make_repo()

    assert repo.counts() == CurriculumCounts(
        cohorts=5,
        courses=2,
        tracks=8,
        modules=7,
        chapters=7,
        lessons=7,
    )


def test_notion_id_is_a_visibility_source():
    _, client = make_repo()

    assert any("notion_id" in sql for _, sql in client.queries)


def test_order_uses_slug_lists_with_fallback():
    repo, _ = make_repo()

    assert [module.name for module in repo.list_modules(1)] == [
        "Module Two",
        "Module One",
    ]
    assert [chapter.name for chapter in repo.list_chapters(10)] == [
        "Chapter Two",
        "Chapter One",
    ]


def test_list_lessons_orders_and_caches():
    repo, client = make_repo()

    lessons = repo.list_lessons(100)
    assert [lesson.name for lesson in lessons] == [
        "Lesson Two",
        "Lesson One",
    ]

    repo.list_lessons(100)
    assert (
        sum(1 for _, sql in client.queries if "FROM course_lessons c" in sql) == 1
    )


def test_get_lesson_exposes_sources():
    repo, _ = make_repo()

    lesson = repo.get_lesson(1000)

    assert lesson.content == "### Lesson"
    assert "notion" in {source.kind for source in lesson.sources}
    assert "reading" in lesson.materials


def test_activities_only_include_present_rows_and_links():
    repo, _ = make_repo()

    activities = repo.list_lesson_activities(1000)

    assert [activity.kind for activity in activities] == [
        "reading",
        "video",
        "html",
        "gist",
        "colab",
        "notion",
        "quiz",
        "assignment",
    ]
    assert activities[0].url == ""
    assert activities[1].url == "https://cdn/x.m3u8"
    assert activities[2].url == ""
    assert activities[3].url == "https://gist/1"
    assert activities[4].url == "https://colab/1"
    assert activities[5].url.startswith("https://www.notion.so/")
    assert "30 questions" in activities[6].detail
    assert activities[7].url == "https://assign/1"


def test_journeys_are_derived_from_visible_lessons():
    repo, _ = make_repo()

    assert [journey.name for journey in repo.list_journeys_for_track(1)] == [
        "dataScience · pro_live (#9001)"
    ]


def test_journey_query_uses_columns_that_exist_in_user_journeys():
    repo, client = make_repo()
    repo.list_journeys_for_track(1)

    sql = next(
        statement
        for _, statement in client.queries
        if "FROM user_journeys j" in statement
    )
    assert "j.name" not in sql
    assert "j.goal_type" in sql
    assert "j.plan_type" in sql

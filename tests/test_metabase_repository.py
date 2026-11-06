import json

from dashboard.models import CurriculumCounts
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
            ["c1", "Cohort A", 1, "data-science", "2025-01-10"],
            ["c2", "Cohort B", 2, "web3", "2025-02-10"],
            ["c3", "Cohort C", 3, "data-science", "2024-12-10"],
            ["c4", "Cohort D", 4, "data-science", "2025-03-10"],
        ],
        "FROM tracks": [
            [1, "Track One", "Master A", "foundation", "m2\nm1"],
            [2, "Track Two", "Master B", "specialisation", ""],
            [3, "Track Three", "Master A", "industry", ""],
            [4, "Orphan", None, "industry", ""],
        ],
        "SELECT id, name, slug, chapter_order FROM course_modules": [
            [10, "Module One", "m1", "c2\nc1"],
            [11, "Module Two", "m2", ""],
            [20, "Module B", "cb", ""],
            [30, "Orphan Module", "om", ""],
        ],
        "FROM course_modules_learn_tracks_links": [
            [10, 1],
            [11, 1],
            [20, 2],
            [30, 4],
        ],
        "FROM learn_chapters_learn_module_links": [
            [100, 10],
            [101, 10],
            [102, 11],
            [200, 20],
            [300, 30],
        ],
        "SELECT DISTINCT l.learn_chapter_id": [
            [100],
            [101],
            [102],
            [200],
            [300],
        ],
        "FROM learn_chapters WHERE id IN": [
            [100, "Chapter One", "c1", "l2\nl1"],
            [101, "Chapter Two", "c2", ""],
            [102, "Chapter Three", "c3", ""],
            [200, "Chapter B", "cb", ""],
            [300, "Orphan Chapter", "om", ""],
        ],
        "COUNT(DISTINCT": [[4]],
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
        "FROM user_journeys": [[9001, "dataScience", "pro_live"]],
        "FROM course_lessons c JOIN": [
            [1000, "Lesson One", "l1"],
            [1001, "Lesson Two", "l2"],
        ],
    }
    client = FakeMetabaseClient(responses)
    return MetabaseCurriculumRepository(client), client


def test_cohorts_and_masters_are_reachable():
    repo, _ = make_repo()

    assert [cohort.name for cohort in repo.list_cohorts()] == [
        "Cohort B",
        "Cohort A",
        "Cohort C",
    ]
    assert repo.get_course(1).name == "Master A"


def test_track_type_is_exposed():
    repo, _ = make_repo()
    track = repo.list_tracks(1)[0]

    assert track.track_type == "foundation"
    assert track.name == "Track One"


def test_counts_are_reachable_only():
    repo, _ = make_repo()

    assert repo.counts() == CurriculumCounts(
        cohorts=3,
        courses=2,
        tracks=2,
        modules=3,
        chapters=4,
        lessons=4,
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


def test_null_master_track_is_excluded():
    repo, _ = make_repo()

    assert "Cohort D" not in [cohort.name for cohort in repo.list_cohorts()]
    assert repo.counts().tracks == 2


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
        if "FROM user_journeys" in statement
    )
    assert "j.name" not in sql
    assert "j.goal_type" in sql
    assert "j.plan_type" in sql

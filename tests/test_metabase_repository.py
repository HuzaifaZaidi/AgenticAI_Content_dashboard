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
        "FROM course_lessons c": [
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

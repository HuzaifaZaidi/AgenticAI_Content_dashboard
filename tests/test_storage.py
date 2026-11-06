from dashboard.storage.db import GenerationStore


def save(store, kind="lesson", lesson_id=1, name="Intro to Python") -> int:
    return store.save_generation(
        lesson_id=lesson_id,
        lesson_name=name,
        kind=kind,
        prompt_version="lesson_v1" if kind == "lesson" else "quiz_v2",
        model="deepseek-flash",
        source_kind="notion",
        tokens_in=100,
        tokens_out=200,
        output_json='{"ok": true}',
    )


def test_saved_generation_round_trips(tmp_path):
    store = GenerationStore(tmp_path / "app.sqlite3")

    generation_id = save(store, kind="quiz", name="Loops")
    row = store.get_generation(generation_id)

    assert row["lesson_name"] == "Loops"
    assert row["kind"] == "quiz"
    assert row["prompt_version"] == "quiz_v2"
    assert row["tokens_in"] == 100
    assert row["output_json"] == '{"ok": true}'


def test_history_is_newest_first(tmp_path):
    store = GenerationStore(tmp_path / "app.sqlite3")
    first = save(store, name="First")
    second = save(store, kind="quiz", name="Second")

    rows = store.list_recent()

    assert [row["id"] for row in rows] == [second, first]


def test_data_survives_a_new_store_instance(tmp_path):
    path = tmp_path / "app.sqlite3"
    generation_id = save(GenerationStore(path))

    reopened = GenerationStore(path)

    assert reopened.get_generation(generation_id) is not None


def test_approval_is_recorded(tmp_path):
    store = GenerationStore(tmp_path / "app.sqlite3")
    generation_id = save(store)

    assert store.is_approved(generation_id) is False
    store.approve(generation_id)

    assert store.is_approved(generation_id) is True
    row = store.list_recent()[0]
    assert row["approved_at"] is not None


def test_store_does_not_hold_a_file_lock(tmp_path):
    path = tmp_path / "app.sqlite3"
    store = GenerationStore(path)
    save(store)

    # Fails on Windows if the store leaked an open connection.
    path.unlink()
    assert not path.exists()


def test_approving_twice_does_not_duplicate(tmp_path):
    store = GenerationStore(tmp_path / "app.sqlite3")
    generation_id = save(store)

    store.approve(generation_id)
    store.approve(generation_id)

    assert store.is_approved(generation_id) is True

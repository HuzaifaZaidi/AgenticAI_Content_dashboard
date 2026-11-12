from tests.api.test_generation import make_client, start, wait_for_job


def test_history_starts_empty(settings):
    client, headers = make_client(settings)

    body = client.get("/api/history", headers=headers).json()

    assert body == {"rows": []}


def test_history_matches_generation_rows(settings):
    client, headers = make_client(settings)
    job_id = start(client, headers)
    wait_for_job(client, headers, job_id)

    body = client.get("/api/history", headers=headers).json()

    assert [row["kind"] for row in body["rows"]] == ["quiz", "lesson"]
    row = body["rows"][0]
    assert row["lesson_name"] == "Lesson"
    assert row["prompt_version"] in ("lesson_v1", "quiz_v3")
    assert row["model"] == "fake-model"
    assert row["tokens_in"] == 10
    assert row["tokens_out"] == 20
    assert row["created_at"]

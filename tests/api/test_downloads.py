from tests.api.test_generation import make_client, start, wait_for_job


def test_download_html_is_standalone_and_sanitised(settings):
    client, headers = make_client(settings)
    job_id = start(client, headers)
    wait_for_job(client, headers, job_id)

    response = client.get(
        f"/api/jobs/{job_id}/download/html", headers=headers
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["content-disposition"].endswith('.html"')
    assert response.text.startswith("<!doctype html>")
    assert "<script>" not in response.text


def test_download_quiz_is_an_xlsx_with_the_lesson_group(settings):
    client, headers = make_client(settings)
    job_id = start(client, headers)
    wait_for_job(client, headers, job_id)

    response = client.get(
        f"/api/jobs/{job_id}/download/quiz", headers=headers
    )

    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith('.xlsx"')
    assert response.content[:2] == b"PK"


def test_download_from_another_session_is_404(settings):
    client, headers = make_client(settings)
    job_id = start(client, headers)
    wait_for_job(client, headers, job_id)

    other = client.post("/api/session").json()["token"]
    response = client.get(
        f"/api/jobs/{job_id}/download/html",
        headers={"X-Session-Token": other},
    )

    assert response.status_code == 404


def test_download_of_a_kind_that_was_not_generated_is_409(settings):
    client, headers = make_client(settings)
    job_id = start(client, headers, generate_quiz=False)
    wait_for_job(client, headers, job_id)

    response = client.get(
        f"/api/jobs/{job_id}/download/quiz", headers=headers
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "not_ready"

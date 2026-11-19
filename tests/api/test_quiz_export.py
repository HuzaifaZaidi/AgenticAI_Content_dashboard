from io import BytesIO

from openpyxl import load_workbook

from dashboard.ai.provider import AIResult
from tests.api.test_generation import DATA, make_client, start, wait_for_job


def question(number: int) -> dict:
    return {
        "question": f"Concept {number}?",
        "options": [
            f"Answer {number}A",
            f"Answer {number}B",
            f"Answer {number}C",
            f"Answer {number}D",
        ],
        "correct_index": number % 4,
        "correct_explanation": "That is correct.",
        "incorrect_explanation": "That is not correct.",
        "difficulty": "easy",
    }


class MultiProvider:
    def complete_json(self, *, system, user):
        return AIResult(
            data={**DATA, "questions": [question(1), question(2), question(3)]},
            model="fake-model",
            tokens_in=1,
            tokens_out=2,
        )


def generated_quiz(settings, *, generate_html=False):
    client, headers = make_client(settings, provider=MultiProvider())
    job_id = start(
        client,
        headers,
        generate_html=generate_html,
        question_count=3,
    )
    wait_for_job(client, headers, job_id)
    return client, headers, job_id


def test_curated_workbook_contains_only_accepted_questions(settings):
    client, headers, job_id = generated_quiz(settings)

    response = client.post(
        f"/api/jobs/{job_id}/quiz/export",
        headers=headers,
        json={"accepted_indices": [0, 2]},
    )

    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith('.xlsx"')

    worksheet = load_workbook(BytesIO(response.content)).active
    assert worksheet.max_row == 3  # header + two accepted questions
    assert worksheet.cell(row=2, column=1).value == "Lesson"
    assert worksheet.cell(row=2, column=3).value == "Concept 1?"
    assert worksheet.cell(row=3, column=3).value == "Concept 3?"


def test_curated_json_contains_only_accepted_questions(settings):
    client, headers, job_id = generated_quiz(settings)

    response = client.post(
        f"/api/jobs/{job_id}/quiz/export/json",
        headers=headers,
        json={"accepted_indices": [1]},
    )

    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith('.json"')
    body = response.json()
    assert [item["question"] for item in body["questions"]] == ["Concept 2?"]


def test_empty_selection_is_rejected(settings):
    client, headers, job_id = generated_quiz(settings)

    response = client.post(
        f"/api/jobs/{job_id}/quiz/export",
        headers=headers,
        json={"accepted_indices": []},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "no_questions"


def test_out_of_range_selection_is_rejected(settings):
    client, headers, job_id = generated_quiz(settings)

    response = client.post(
        f"/api/jobs/{job_id}/quiz/export",
        headers=headers,
        json={"accepted_indices": [0, 9]},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_selection"


def test_export_from_another_session_is_404(settings):
    client, _headers, job_id = generated_quiz(settings)

    other = client.post("/api/session").json()["token"]
    response = client.post(
        f"/api/jobs/{job_id}/quiz/export",
        headers={"X-Session-Token": other},
        json={"accepted_indices": [0]},
    )

    assert response.status_code == 404


def test_export_without_a_generated_quiz_is_409(settings):
    client, headers = make_client(settings, provider=MultiProvider())
    job_id = start(
        client,
        headers,
        generate_html=True,
        generate_quiz=False,
        question_count=3,
    )
    wait_for_job(client, headers, job_id)

    response = client.post(
        f"/api/jobs/{job_id}/quiz/export",
        headers=headers,
        json={"accepted_indices": [0]},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "not_ready"

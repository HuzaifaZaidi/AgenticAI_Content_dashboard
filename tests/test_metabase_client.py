import json

import pytest

from dashboard.repositories.metabase_client import MetabaseClient, MetabaseError


def make_client(status, body):
    def transport(url, data, headers, timeout):
        return status, body

    return MetabaseClient(
        "https://example.test", "super-secret", transport=transport
    )


def test_client_parses_200_and_202_rows():
    body = json.dumps({"data": {"rows": [[1, "a"]]}})

    assert make_client(200, body).query(2, "SELECT 1") == [[1, "a"]]
    assert make_client(202, body).query(2, "SELECT 1") == [[1, "a"]]


def test_client_raises_typed_error_without_the_key():
    client = make_client(400, '{"error":"Could not connect"}')

    with pytest.raises(MetabaseError) as excinfo:
        client.query(2, "SELECT 1")

    assert "super-secret" not in str(excinfo.value)
    assert "400" in str(excinfo.value)


def test_client_rejects_the_2000_row_cap():
    body = json.dumps({"data": {"rows": [[1]] * 2000}})

    with pytest.raises(MetabaseError, match="2000"):
        make_client(200, body).query(2, "SELECT 1")

"""Read-only Metabase API client.

Every call is a native `SELECT` dataset query. The API key is sent only in
the request header and is never included in an error message.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable

MAX_RESPONSE_ROWS = 2000

Transport = Callable[[str, bytes, dict[str, str], float], tuple[int, str]]


class MetabaseError(Exception):
    """A Metabase request failed or returned unusable data."""


def _urllib_transport(
    url: str, data: bytes, headers: dict[str, str], timeout: float
) -> tuple[int, str]:
    request = urllib.request.Request(
        url, data=data, headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        raise MetabaseError(f"Metabase is unreachable: {exc.reason}") from exc
    except TimeoutError as exc:
        raise MetabaseError("Metabase request timed out") from exc


class MetabaseClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = 120.0,
        transport: Transport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout
        self._transport = transport or _urllib_transport

    def query(self, database: int, sql: str) -> list[list]:
        payload = {
            "database": database,
            "type": "native",
            "native": {"query": sql, "template-tags": {}},
            "parameters": [],
        }
        url = self._base_url + "/api/dataset"
        headers = {
            "Content-Type": "application/json",
            "X-API-KEY": self._api_key,
        }
        try:
            status, body = self._transport(
                url, json.dumps(payload).encode("utf-8"), headers, self._timeout
            )
        except MetabaseError:
            raise
        except Exception as exc:
            raise MetabaseError(
                f"Metabase request failed: {type(exc).__name__}"
            ) from exc

        if status not in (200, 202):
            raise MetabaseError(
                f"Metabase query failed: HTTP {status}: {body[:200]}"
            )

        try:
            data = json.loads(body).get("data") or {}
        except (json.JSONDecodeError, AttributeError) as exc:
            raise MetabaseError("Metabase returned malformed JSON") from exc

        rows = data.get("rows") or []
        if len(rows) >= MAX_RESPONSE_ROWS:
            raise MetabaseError(
                f"query returned the {MAX_RESPONSE_ROWS}-row response limit; "
                "narrow it"
            )
        return rows

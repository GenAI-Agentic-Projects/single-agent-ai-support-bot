from typing import Any

import httpx

from app.config import Settings, settings


class OpenTextClientError(RuntimeError):
    """Base exception for OpenText search client failures."""


class OpenTextHTTPError(OpenTextClientError):
    """Raised when OpenText returns a non-success HTTP status."""

    def __init__(self, status_code: int) -> None:
        super().__init__(f"OpenText search request failed with HTTP {status_code}")
        self.status_code = status_code


class OpenTextTimeoutError(OpenTextClientError):
    """Raised when an OpenText search request times out."""


class OpenTextClient:
    MAX_RESULTS_LIMIT = 50

    def __init__(
        self,
        config: Settings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        resolved_config = config or settings
        self.search_url = resolved_config.opentext_search_url.strip()
        if not self.search_url:
            raise ValueError("OPENTEXT_SEARCH_URL is required")

        self._http = http_client or httpx.Client(
            timeout=httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=5.0)
        )

    def search(
        self,
        text: str,
        start: int = 1,
        max_results: int = 5,
    ) -> dict[str, Any]:
        if not text.strip():
            raise ValueError("text must not be blank")
        if start < 1:
            raise ValueError("start must be at least 1")
        if not 1 <= max_results <= self.MAX_RESULTS_LIMIT:
            raise ValueError(
                f"max_results must be between 1 and {self.MAX_RESULTS_LIMIT}"
            )

        try:
            response = self._http.get(
                self.search_url,
                params={
                    "action": "Query",
                    "Text": text,
                    "FieldText": "",
                    "Start": start,
                    "MaxResults": max_results,
                    "Summary": "Context",
                    "Combine": "Simple",
                    "responseformat": "json",
                },
            )
        except httpx.TimeoutException as error:
            raise OpenTextTimeoutError("OpenText search request timed out") from error
        except httpx.RequestError as error:
            raise OpenTextClientError("OpenText network request failed") from error

        if not response.is_success:
            raise OpenTextHTTPError(response.status_code)

        try:
            payload = response.json()
        except ValueError as error:
            raise OpenTextClientError("OpenText search returned invalid JSON") from error

        if not isinstance(payload, dict):
            raise OpenTextClientError("OpenText search returned an unexpected JSON shape")

        return payload

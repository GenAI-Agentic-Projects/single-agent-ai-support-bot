import httpx
import pytest

from app.clients.opentext_client import (
    OpenTextClient,
    OpenTextClientError,
    OpenTextHTTPError,
    OpenTextTimeoutError,
)
from app.config import Settings


SEARCH_URL = "https://search.example.test/dah/"


def make_settings() -> Settings:
    return Settings(_env_file=None, opentext_search_url=SEARCH_URL)


def test_search_returns_raw_json_and_sends_parameters() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == httpx.URL(
            SEARCH_URL,
            params={
                "action": "Query",
                "Text": "authentication",
                "FieldText": "",
                "Start": 2,
                "MaxResults": 10,
                "Summary": "Context",
                "Combine": "Simple",
                "responseformat": "json",
            },
        )
        return httpx.Response(
            200,
            json={"autnresponse": {"response": {"$": "SUCCESS"}}},
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenTextClient(config=make_settings(), http_client=http_client)

    payload = client.search("authentication", start=2, max_results=10)

    assert payload["autnresponse"]["response"]["$"] == "SUCCESS"


def test_search_raises_for_non_success_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="unavailable")

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenTextClient(config=make_settings(), http_client=http_client)

    with pytest.raises(OpenTextHTTPError) as error:
        client.search("authentication")

    assert error.value.status_code == 503


def test_search_maps_network_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenTextClient(config=make_settings(), http_client=http_client)

    with pytest.raises(OpenTextTimeoutError):
        client.search("authentication")


def test_search_rejects_invalid_max_results() -> None:
    client = OpenTextClient(config=make_settings(), http_client=httpx.Client())

    with pytest.raises(ValueError, match="max_results"):
        client.search("authentication", max_results=51)


def test_search_rejects_invalid_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not-json")

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenTextClient(config=make_settings(), http_client=http_client)

    with pytest.raises(OpenTextClientError, match="invalid JSON"):
        client.search("authentication")

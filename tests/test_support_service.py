from collections.abc import Mapping
from typing import Any

from app.services.support_service import SupportService


class StubOpenTextClient:
    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.search_arguments: dict[str, Any] | None = None

    def search(
        self,
        text: str,
        start: int = 1,
        max_results: int = 5,
    ) -> dict[str, Any]:
        self.search_arguments = {
            "text": text,
            "start": start,
            "max_results": max_results,
        }
        return self.response


def idol_response(hits: list[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "autnresponse": {
            "response": {"$": "SUCCESS"},
            "responsedata": {"autn:hit": hits},
        }
    }


def test_search_normalizes_multiple_results() -> None:
    client = StubOpenTextClient(
        idol_response(
            [
                {
                    "autn:id": {"$": "123"},
                    "autn:title": {"$": "First result"},
                    "autn:summary": {"$": "First summary"},
                    "autn:database": {"$": "KnowledgeBase"},
                    "externalUrl": {"$": "https://example.test/first"},
                },
                {
                    "autn:id": {"$": "456"},
                    "autn:title": {"$": "Second result"},
                    "autn:reference": {"$": "https://example.test/second"},
                },
            ]
        )
    )

    resources = SupportService(client).search("authentication", max_results=10)

    assert len(resources) == 2
    assert resources[0].id == "123"
    assert resources[0].url == "https://example.test/first"
    assert resources[0].document_type == "KnowledgeBase"
    assert resources[1].id == "456"
    assert resources[1].url == "https://example.test/second"
    assert client.search_arguments == {
        "text": "authentication",
        "start": 1,
        "max_results": 10,
    }


def test_search_handles_missing_optional_fields() -> None:
    client = StubOpenTextClient(
        idol_response(
            [
                {
                    "autn:id": {"$": "789"},
                    "autn:title": {"$": "Sparse result"},
                }
            ]
        )
    )

    resources = SupportService(client).search("sparse")

    assert len(resources) == 1
    assert resources[0].summary is None
    assert resources[0].product is None
    assert resources[0].document_type is None
    assert resources[0].url is None


def test_search_returns_empty_list_for_empty_results() -> None:
    client = StubOpenTextClient(idol_response([]))

    resources = SupportService(client).search("no matches")

    assert resources == []


def test_malformed_records_do_not_discard_valid_results() -> None:
    client = StubOpenTextClient(
        idol_response(
            [
                {"autn:id": {"$": ""}, "autn:title": {"$": "Missing id"}},
                {"autn:id": {"$": "999"}},
                "not-an-object",
                {
                    "autn:id": {"$": "1000"},
                    "autn:title": {"$": "Valid result"},
                },
            ]
        )
    )

    resources = SupportService(client).search("mixed")

    assert [resource.id for resource in resources] == ["1000"]

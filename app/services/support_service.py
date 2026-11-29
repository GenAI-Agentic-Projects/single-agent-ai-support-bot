from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from app.clients.opentext_client import OpenTextClient
from app.models.support import SupportResource


class SupportService:
    def __init__(self, client: OpenTextClient) -> None:
        self._client = client

    def search(
        self,
        text: str,
        start: int = 1,
        max_results: int = 5,
    ) -> list[SupportResource]:
        response = self._client.search(
            text=text,
            start=start,
            max_results=max_results,
        )

        hits = self._extract_hits(response)
        resources: list[SupportResource] = []

        for hit in hits:
            resource = self._normalize_hit(hit)
            if resource is not None:
                resources.append(resource)

        return resources

    def _extract_hits(self, response: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        autn_response = response.get("autnresponse")
        if not isinstance(autn_response, Mapping):
            return []

        response_data = autn_response.get("responsedata")
        if not isinstance(response_data, Mapping):
            return []

        hits = response_data.get("autn:hit")
        if not isinstance(hits, list):
            return []

        return [hit for hit in hits if isinstance(hit, Mapping)]

    def _normalize_hit(
        self,
        hit: Mapping[str, Any],
    ) -> SupportResource | None:
        resource_id = self._optional_text(hit, "autn:id", "id")
        title = self._optional_text(hit, "autn:title", "title")
        if not resource_id or not title:
            return None

        external_url = self._optional_text(
            hit,
            "externalUrl",
            "autn:externalUrl",
            "externalURL",
        )
        reference = self._optional_text(hit, "autn:reference", "reference", "url")

        try:
            return SupportResource(
                id=resource_id,
                title=title,
                summary=self._optional_text(hit, "autn:summary", "summary"),
                product=self._optional_text(hit, "autn:product", "product"),
                document_type=self._optional_text(
                    hit,
                    "autn:database",
                    "document_type",
                    "documentType",
                ),
                source="OpenText",
                url=external_url or reference,
            )
        except ValidationError:
            return None

    def _optional_text(
        self,
        hit: Mapping[str, Any],
        *keys: str,
    ) -> str | None:
        for key in keys:
            if key not in hit:
                continue

            value = self._unwrap(hit[key])
            if isinstance(value, str):
                value = value.strip()
                if value:
                    return value

        return None

    def _unwrap(self, value: Any) -> Any:
        if isinstance(value, Mapping):
            wrapped = value.get("$")
            if wrapped is not None:
                return wrapped
        return value

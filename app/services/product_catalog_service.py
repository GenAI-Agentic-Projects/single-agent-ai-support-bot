from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from app.clients.product_catalog_client import ProductCatalogClient
from app.models.product import Product


class ProductCatalogService:
    MAX_RESULTS = 20

    def __init__(self, client: ProductCatalogClient) -> None:
        self._client = client

    def search_products(self, query: str) -> list[Product]:
        query = query.strip()
        if not query:
            raise ValueError("query must not be blank")

        payload = self._client.fetch_catalog()
        records = self._extract_records(payload)
        products: list[Product] = []

        normalized_query = query.casefold()
        for record in records:
            product = self._normalize_record(record)
            if product is None:
                continue

            if normalized_query in product.name.casefold():
                products.append(product)
                if len(products) >= self.MAX_RESULTS:
                    break

        return products

    def _extract_records(self, payload: Any) -> list[Mapping[str, Any]]:
        if isinstance(payload, list):
            records = payload
        elif isinstance(payload, Mapping):
            records = None
            for key in ("products", "items", "results", "data"):
                value = payload.get(key)
                if isinstance(value, list):
                    records = value
                    break
            if records is None:
                records = []
        else:
            records = []

        return [record for record in records if isinstance(record, Mapping)]

    def _normalize_record(
        self,
        record: Mapping[str, Any],
    ) -> Product | None:
        name = self._text(record, "name", "title", "productName", "product_name")
        if not name:
            return None

        url = self._text(record, "url", "externalUrl", "external_url", "href")
        identifier = self._text(
            record,
            "identifier",
            "id",
            "code",
            "productId",
            "product_id",
        )

        try:
            return Product(name=name, url=url, identifier=identifier)
        except ValidationError:
            return None

    def _text(self, record: Mapping[str, Any], *keys: str) -> str | None:
        for key in keys:
            if key not in record:
                continue

            value = record[key]
            if isinstance(value, Mapping):
                value = value.get("$")

            if isinstance(value, str):
                value = value.strip()
                if value:
                    return value

        return None

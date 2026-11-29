from typing import Any
from urllib.parse import urlparse

import httpx

from app.config import Settings, settings


class ProductCatalogError(RuntimeError):
    """Base exception for product catalogue failures."""


class ProductCatalogUnavailableError(ProductCatalogError):
    """Raised when no catalogue source is configured or it is unavailable."""


class ProductCatalogClient:
    def __init__(
        self,
        config: Settings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        resolved_config = config or settings
        self.catalog_url = resolved_config.opentext_product_catalog_url.strip()
        self._http = http_client or httpx.Client(
            timeout=httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=5.0)
        )

    def fetch_catalog(self) -> Any:
        if not self.catalog_url:
            raise ProductCatalogUnavailableError(
                "No OpenText product catalogue source is configured"
            )

        parsed = urlparse(self.catalog_url)
        if parsed.scheme != "https" or parsed.hostname not in {
            "my.opentext.com",
            "idol-pro.itcs.softwaregrp.com",
        }:
            raise ProductCatalogUnavailableError(
                "Product catalogue source is not an approved host"
            )

        try:
            response = self._http.get(self.catalog_url)
        except httpx.TimeoutException as error:
            raise ProductCatalogUnavailableError(
                "Product catalogue request timed out"
            ) from error
        except httpx.RequestError as error:
            raise ProductCatalogUnavailableError(
                "Product catalogue network request failed"
            ) from error

        if not response.is_success:
            raise ProductCatalogUnavailableError(
                f"Product catalogue request failed with HTTP {response.status_code}"
            )

        try:
            return response.json()
        except ValueError as error:
            raise ProductCatalogUnavailableError(
                "Product catalogue returned invalid JSON"
            ) from error

from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx

from app.config import Settings, settings


class ProductCatalogError(RuntimeError):
    """Base exception for product catalogue failures."""


class ProductCatalogUnavailableError(ProductCatalogError):
    """Raised when no catalogue source is configured or it is unavailable."""


class _ProductLinkParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self._base_url = base_url
        self._anchor_href: str | None = None
        self._anchor_text: list[str] = []
        self.records: list[dict[str, str]] = []
        self._seen_urls: set[str] = set()

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag.lower() != "a":
            return

        for name, value in attrs:
            if name.lower() == "href" and value:
                self._anchor_href = value
                self._anchor_text = []
                break

    def handle_data(self, data: str) -> None:
        if self._anchor_href is not None:
            text = " ".join(data.split())
            if text:
                self._anchor_text.append(text)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() != "a" or self._anchor_href is None:
            return

        name = " ".join(self._anchor_text).strip().rstrip("→").strip()
        parsed = urlparse(self._anchor_href)
        base_host = urlparse(self._base_url).hostname
        is_relative = parsed.hostname is None
        is_same_host = parsed.hostname == base_host

        if name and parsed.path.startswith("/support/products/"):
            if not (is_relative or is_same_host):
                self._anchor_href = None
                self._anchor_text = []
                return

            url = urljoin(f"{self._base_url}/", self._anchor_href)
            if url not in self._seen_urls:
                identifier = parsed.path.rstrip("/").rsplit("/", 1)[-1]
                self.records.append(
                    {"name": name, "url": url, "identifier": identifier}
                )
                self._seen_urls.add(url)

        self._anchor_href = None
        self._anchor_text = []


class ProductCatalogClient:
    def __init__(
        self,
        config: Settings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        resolved_config = config or settings
        self.catalog_url = resolved_config.opentext_product_catalog_url.strip()
        self.base_url = resolved_config.opentext_base_url.rstrip("/")
        self._http = http_client or httpx.Client(
            timeout=httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=5.0)
        )

    def fetch_catalog(self) -> list[dict[str, str]]:
        if not self.catalog_url:
            raise ProductCatalogUnavailableError(
                "No OpenText product catalogue source is configured"
            )

        parsed = urlparse(self.catalog_url)
        if parsed.scheme != "https" or parsed.hostname != "my.opentext.com":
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

        parser = _ProductLinkParser(self.base_url)
        try:
            parser.feed(response.text)
            parser.close()
        except (UnicodeDecodeError, AssertionError) as error:
            raise ProductCatalogUnavailableError(
                "Product catalogue HTML could not be parsed"
            ) from error

        if not parser.records:
            raise ProductCatalogUnavailableError(
                "Product catalogue HTML contained no parseable products"
            )

        return parser.records

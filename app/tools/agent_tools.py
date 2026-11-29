from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints, ValidationError

from app.clients.opentext_client import OpenTextClientError
from app.clients.product_catalog_client import ProductCatalogUnavailableError
from app.services.product_catalog_service import ProductCatalogService
from app.services.support_service import SupportService


ToolQuery = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]


class SearchProductsArguments(BaseModel):
    query: ToolQuery


class SearchSupportArguments(BaseModel):
    query: ToolQuery
    limit: int = Field(ge=1, le=50)


class AgentToolValidationError(ValueError):
    """Raised when a controlled agent tool receives invalid arguments."""


class AgentToolUpstreamError(RuntimeError):
    """Raised when a controlled agent tool's upstream service fails."""


class AgentTools:
    PRODUCT_RESULT_LIMIT = 20
    SUPPORT_RESULT_LIMIT = 50

    def __init__(
        self,
        product_service: ProductCatalogService,
        support_service: SupportService,
    ) -> None:
        self._product_service = product_service
        self._support_service = support_service

    def search_products(self, query: str) -> list[dict[str, Any]]:
        try:
            arguments = SearchProductsArguments(query=query)
            products = self._product_service.search_products(arguments.query)
        except ValidationError as error:
            raise AgentToolValidationError("Invalid product search arguments") from error
        except ValueError as error:
            raise AgentToolValidationError("Invalid product search arguments") from error
        except ProductCatalogUnavailableError as error:
            raise AgentToolUpstreamError(
                "The product catalogue is currently unavailable"
            ) from error

        return [
            product.model_dump(mode="json")
            for product in products[: self.PRODUCT_RESULT_LIMIT]
        ]

    def search_support(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        try:
            arguments = SearchSupportArguments(query=query, limit=limit)
        except ValidationError as error:
            raise AgentToolValidationError("Invalid support search arguments") from error

        if not 1 <= arguments.limit <= self.SUPPORT_RESULT_LIMIT:
            raise AgentToolValidationError(
                f"limit must be between 1 and {self.SUPPORT_RESULT_LIMIT}"
            )

        try:
            resources = self._support_service.search(
                text=arguments.query,
                start=1,
                max_results=arguments.limit,
            )
        except OpenTextClientError as error:
            raise AgentToolUpstreamError(
                "The support search service is currently unavailable"
            ) from error
        except ValueError as error:
            raise AgentToolValidationError("Invalid support search arguments") from error

        return [
            resource.model_dump(mode="json")
            for resource in resources[: self.SUPPORT_RESULT_LIMIT]
        ]

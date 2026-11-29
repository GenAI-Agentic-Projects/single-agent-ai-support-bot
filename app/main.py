import json
import logging
import time
import uuid
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.clients.opentext_client import OpenTextClient, OpenTextClientError
from app.clients.product_catalog_client import (
    ProductCatalogClient,
    ProductCatalogUnavailableError,
)
from app.models.product import Product
from app.models.support import SupportResource
from app.agent.support_agent import AgentResponse, SupportAgent
from app.services.product_catalog_service import ProductCatalogService
from app.services.support_service import SupportService
from app.tools.agent_tools import AgentTools

app = FastAPI()
logger = logging.getLogger("opentext-support")


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=200)


class ChatResponse(AgentResponse):
    pass


class ProductSearchResponse(BaseModel):
    query: str
    count: int
    results: list[Product]


def get_support_service() -> SupportService:
    return SupportService(OpenTextClient())


def get_product_catalog_service() -> ProductCatalogService:
    return ProductCatalogService(ProductCatalogClient())


def get_support_agent() -> SupportAgent:
    tools = AgentTools(
        product_service=get_product_catalog_service(),
        support_service=get_support_service(),
    )
    return SupportAgent(tools=tools)


@app.middleware("http")
async def add_request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    started = time.perf_counter()

    try:
        response = await call_next(request)
    except Exception:
        response = None
        logger.error(json.dumps({
            "event": "request_failed",
            "request_id": request_id,
            "method": request.method,
            "endpoint": request.url.path,
            "duration_ms": round((time.perf_counter() - started) * 1000, 2),
        }))
        raise

    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    logger.info(json.dumps({
        "event": "request_completed",
        "request_id": request_id,
        "method": request.method,
        "endpoint": request.url.path,
        "status": response.status_code,
        "duration_ms": duration_ms,
    }))
    return response


@app.get("/", include_in_schema=False)
def frontend() -> FileResponse:
    return FileResponse("frontend/index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.get("/api/support/search", response_model=list[SupportResource])
def search_support(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    limit: Annotated[int, Query(ge=1, le=50)] = 5,
    service: SupportService = Depends(get_support_service),
) -> list[SupportResource]:
    if not q.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="q must not be blank",
        )

    try:
        return service.search(text=q, max_results=limit)
    except OpenTextClientError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Upstream support search is unavailable",
        ) from None


@app.get("/api/products/search", response_model=ProductSearchResponse)
def search_products(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    service: ProductCatalogService = Depends(get_product_catalog_service),
) -> ProductSearchResponse:
    if not q.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="q must not be blank",
        )

    try:
        normalized_query = q.strip()
        results = service.search_products(normalized_query)[:limit]
        return ProductSearchResponse(
            query=normalized_query,
            count=len(results),
            results=results,
        )
    except ProductCatalogUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Upstream product catalogue is unavailable",
        ) from None


@app.post("/api/chat", response_model=ChatResponse)
def chat(
    http_request: Request,
    request: ChatRequest,
    agent: SupportAgent = Depends(get_support_agent),
) -> ChatResponse:
    if not request.question.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="question must not be blank",
        )

    try:
        result = agent.answer(request.question)
        logger.info(json.dumps({
            "event": "chat_completed",
            "request_id": getattr(http_request.state, "request_id", None),
            "endpoint": "/api/chat",
            "tool_used": result.tools_used,
            "result_count": len(result.sources),
            "success": True,
        }))
        return ChatResponse(
            answer=result.answer,
            sources=result.sources,
            tools_used=result.tools_used,
        )
    except ValueError:
        logger.warning(json.dumps({
            "event": "chat_completed",
            "request_id": getattr(http_request.state, "request_id", None),
            "endpoint": "/api/chat",
            "tool_used": [],
            "result_count": 0,
            "success": False,
            "status": 422,
        }))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid question",
        ) from None
    except Exception:
        logger.warning(json.dumps({
            "event": "chat_completed",
            "request_id": getattr(http_request.state, "request_id", None),
            "endpoint": "/api/chat",
            "tool_used": [],
            "result_count": 0,
            "success": False,
            "status": 503,
        }))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The support assistant is temporarily unavailable",
        ) from None


app.mount("/static", StaticFiles(directory="frontend", html=True), name="static")
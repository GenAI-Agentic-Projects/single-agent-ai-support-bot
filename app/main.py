from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status

from app.clients.opentext_client import OpenTextClient, OpenTextClientError
from app.models.support import SupportResource
from app.services.support_service import SupportService

app = FastAPI()


def get_support_service() -> SupportService:
    return SupportService(OpenTextClient())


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
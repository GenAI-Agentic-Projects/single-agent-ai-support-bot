from typing import Annotated

from pydantic import BaseModel, StringConstraints


RequiredString = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class SupportResource(BaseModel):
    id: RequiredString
    title: RequiredString
    source: RequiredString
    summary: str | None = None
    product: str | None = None
    document_type: str | None = None
    url: str | None = None

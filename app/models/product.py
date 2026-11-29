from typing import Annotated

from pydantic import BaseModel, StringConstraints


RequiredString = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class Product(BaseModel):
    name: RequiredString
    url: str | None = None
    identifier: str | None = None

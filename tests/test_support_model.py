import pytest
from pydantic import ValidationError

from app.models.support import SupportResource


def test_support_resource_complete_input() -> None:
    resource = SupportResource(
        id="1287292",
        title="Custom fields deleted if edited",
        summary="Custom fields deleted if edited.",
        product="ZENworks Service Desk",
        document_type="KnowledgeBase",
        source="OpenText",
        url="https://support.microfocus.com/kb/doc.php?id=7024142",
    )

    assert resource.id == "1287292"
    assert resource.title == "Custom fields deleted if edited"
    assert resource.summary == "Custom fields deleted if edited."
    assert resource.product == "ZENworks Service Desk"
    assert resource.document_type == "KnowledgeBase"
    assert resource.source == "OpenText"
    assert resource.url == "https://support.microfocus.com/kb/doc.php?id=7024142"


def test_support_resource_missing_optional_fields() -> None:
    resource = SupportResource(
        id="362923",
        title="Trend reports",
        source="OpenText",
    )

    assert resource.summary is None
    assert resource.product is None
    assert resource.document_type is None
    assert resource.url is None


@pytest.mark.parametrize("field", ["id", "title", "source"])
def test_support_resource_rejects_missing_required_fields(field: str) -> None:
    data = {
        "id": "123",
        "title": "Test resource",
        "source": "OpenText",
    }
    del data[field]

    with pytest.raises(ValidationError):
        SupportResource(**data)


@pytest.mark.parametrize("field", ["id", "title", "source"])
def test_support_resource_rejects_blank_required_fields(field: str) -> None:
    data = {
        "id": "123",
        "title": "Test resource",
        "source": "OpenText",
        field: "   ",
    }

    with pytest.raises(ValidationError):
        SupportResource(**data)

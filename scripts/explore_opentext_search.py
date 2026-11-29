import json
from collections.abc import Mapping

import httpx

SEARCH_URL = "https://idol-pro.itcs.softwaregrp.com/dah/"
SEARCH_PARAMS = {
    "action": "Query",
    "Text": "*",
    "FieldText": "",
    "Start": 1,
    "MaxResults": 5,
    "Summary": "Context",
    "Combine": "Simple",
    "responseformat": "json",
}
SAMPLE_FIELDS = (
    "id",
    "title",
    "summary",
    "reference",
    "database",
    "weight",
)
MAX_SAMPLE_VALUE_LENGTH = 500


def unwrap(value: object) -> object:
    if isinstance(value, Mapping):
        wrapped = value.get("$")
        if isinstance(wrapped, (str, int, float, bool)):
            return wrapped
    return value


def find_results(payload: object) -> list[Mapping[str, object]]:
    if not isinstance(payload, Mapping):
        return []

    autn_response = payload.get("autnresponse")
    if not isinstance(autn_response, Mapping):
        return []

    response_data = autn_response.get("responsedata")
    if not isinstance(response_data, Mapping):
        return []

    hits = response_data.get("autn:hit")
    if not isinstance(hits, list):
        return []

    return [hit for hit in hits if isinstance(hit, Mapping)]


def main() -> None:
    try:
        response = httpx.get(
            SEARCH_URL,
            params=SEARCH_PARAMS,
            timeout=20.0,
        )
    except httpx.HTTPError as error:
        print(f"Request failed: {error}")
        raise SystemExit(1) from error

    print(f"HTTP status: {response.status_code}")
    try:
        payload = response.json()
    except ValueError:
        print("Response is not JSON.")
        print(response.text[:MAX_SAMPLE_VALUE_LENGTH])
        print("Number of results returned: 0")
        print("Available fields: unavailable")
        print("Sample result: unavailable")
        raise SystemExit(1)

    if response.is_error:
        print("Number of results returned: 0")
        print("Available fields: unavailable")
        print("Sample result: unavailable")
        print(json.dumps(payload, indent=2)[:MAX_SAMPLE_VALUE_LENGTH])
        raise SystemExit(1)

    results = find_results(payload)
    print(f"Number of results returned: {len(results)}")

    if not results:
        print("No result objects found in the JSON response.")
        return

    result = results[0]
    available_fields = {
        field.removeprefix("autn:"): unwrap(value)
        for field, value in result.items()
        if field.startswith("autn:")
    }
    print(f"Available fields: {', '.join(sorted(available_fields))}")
    sample = {
        field: str(available_fields[field])[:MAX_SAMPLE_VALUE_LENGTH]
        for field in SAMPLE_FIELDS
        if field in available_fields and available_fields[field] is not None
    }
    print("Sample result:")
    print(json.dumps(sample, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
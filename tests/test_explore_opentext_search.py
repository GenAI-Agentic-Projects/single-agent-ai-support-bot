from scripts.explore_opentext_search import find_results, unwrap


def test_find_results_returns_idol_hits() -> None:
    payload = {
        "autnresponse": {
            "response": {"$": "SUCCESS"},
            "responsedata": {
                "autn:numhits": {"$": "1"},
                "autn:hit": [
                    {
                        "autn:id": {"$": "123"},
                        "autn:title": {"$": "Test document"},
                    }
                ],
            },
        }
    }

    results = find_results(payload)

    assert len(results) == 1
    assert unwrap(results[0]["autn:id"]) == "123"

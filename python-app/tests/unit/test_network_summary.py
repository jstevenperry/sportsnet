import pytest

from sportsneurd.application.network_summary import summarize_networks

pytestmark = pytest.mark.unit


def _network(train, evaluate):
    return {"yearsToTrainNetwork": train, "yearsToEvaluateNetwork": evaluate}


def test_empty_repository_has_empty_summary() -> None:
    assert summarize_networks("ncaabb", []) == {
        "sport": "ncaabb",
        "totalNetworks": 0,
        "networksByTrainingYear": [],
        "networksByEvaluationYear": [],
        "networksByTrainingYears": [],
        "networksByEvaluationYears": [],
    }


def test_counts_single_years_and_exact_year_collections() -> None:
    summary = summarize_networks(
        "ncaabb",
        [
            _network([2016, 2017, 2022], [2023]),
            _network([2022, 2017, 2016], [2023]),  # same set, different order
            _network([2016, 2017, 2022, 2023], [2021]),
            _network([2016], [2021, 2023]),
        ],
    )
    assert summary["totalNetworks"] == 4
    assert summary["networksByTrainingYear"] == [
        {"year": 2016, "networkCount": 4},
        {"year": 2017, "networkCount": 3},
        {"year": 2022, "networkCount": 3},
        {"year": 2023, "networkCount": 1},
    ]
    assert summary["networksByEvaluationYear"] == [
        {"year": 2021, "networkCount": 2},
        {"year": 2023, "networkCount": 3},
    ]
    # [2016, 2017, 2022] and [2016, 2017, 2022, 2023] must stay distinct.
    assert summary["networksByTrainingYears"] == [
        {"years": [2016], "networkCount": 1},
        {"years": [2016, 2017, 2022], "networkCount": 2},
        {"years": [2016, 2017, 2022, 2023], "networkCount": 1},
    ]
    assert summary["networksByEvaluationYears"] == [
        {"years": [2021], "networkCount": 1},
        {"years": [2021, 2023], "networkCount": 1},
        {"years": [2023], "networkCount": 2},
    ]


def test_duplicate_years_in_one_network_count_once_and_bad_years_are_ignored() -> None:
    summary = summarize_networks(
        "mlb", [_network([2020, 2020, True, "x"], None), {"networkId": "no-years"}]
    )
    assert summary["totalNetworks"] == 2
    assert summary["networksByTrainingYear"] == [{"year": 2020, "networkCount": 1}]
    assert summary["networksByTrainingYears"] == [{"years": [2020], "networkCount": 1}]
    assert summary["networksByEvaluationYear"] == []
    assert summary["networksByEvaluationYears"] == []

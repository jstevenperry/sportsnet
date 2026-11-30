"""Aggregate metrics over persisted network descriptors."""

from collections import Counter
from collections.abc import Iterable, Mapping


def summarize_networks(
    sport: str, descriptors: Iterable[Mapping[str, object]]
) -> dict[str, object]:
    """Count networks overall, per single year, and per exact year collection.

    A network is counted once for every distinct year it contains in the
    single-year counts, and once for its exact set of years in the collection
    counts, so ``[2016, 2017, 2022]`` and ``[2016, 2017, 2022, 2023]`` are
    different collections.
    """
    total = 0
    training_years: Counter[int] = Counter()
    evaluation_years: Counter[int] = Counter()
    training_sets: Counter[tuple[int, ...]] = Counter()
    evaluation_sets: Counter[tuple[int, ...]] = Counter()
    for descriptor in descriptors:
        total += 1
        training = _years(descriptor.get("yearsToTrainNetwork"))
        evaluation = _years(descriptor.get("yearsToEvaluateNetwork"))
        training_years.update(training)
        evaluation_years.update(evaluation)
        training_sets[training] += 1
        evaluation_sets[evaluation] += 1
    return {
        "sport": sport,
        "totalNetworks": total,
        "networksByTrainingYear": _single_year_counts(training_years),
        "networksByEvaluationYear": _single_year_counts(evaluation_years),
        "networksByTrainingYears": _year_set_counts(training_sets),
        "networksByEvaluationYears": _year_set_counts(evaluation_sets),
    }


def _years(value: object) -> tuple[int, ...]:
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(
        sorted(
            {
                year
                for year in value
                if isinstance(year, int) and not isinstance(year, bool)
            }
        )
    )


def _single_year_counts(counts: Counter[int]) -> list[dict[str, int]]:
    return [{"year": year, "networkCount": counts[year]} for year in sorted(counts)]


def _year_set_counts(counts: Counter[tuple[int, ...]]) -> list[dict[str, object]]:
    return [
        {"years": list(years), "networkCount": counts[years]}
        for years in sorted(counts)
        if years
    ]

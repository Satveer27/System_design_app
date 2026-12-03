from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from statistics import mean, median

BAND_WIDTH = Decimal(1)  # £m
MIN_BAND_SIZE = 5
LIST_SIZE = 5


@dataclass(frozen=True)
class Candidate:
    """A player of one position with his price and points over the window."""

    player_id: int
    price: Decimal
    points: int


@dataclass(frozen=True)
class Score:
    player_id: int
    price: Decimal
    points: int
    compared_with: float
    difference: float


def score(candidate: Candidate, compared_with: float) -> Score:
    return Score(
        candidate.player_id,
        candidate.price,
        candidate.points,
        compared_with,
        candidate.points - compared_with,
    )


def price_band_scores(candidates: list[Candidate]) -> list[Score]:
    """Each player against the median points of his £1m price band."""
    bands = defaultdict(list)
    for candidate in candidates:
        bands[candidate.price // BAND_WIDTH].append(candidate)
    return [
        score(candidate, median(member.points for member in band))
        for band in bands.values()
        if len(band) >= MIN_BAND_SIZE
        for candidate in band
    ]


def position_scores(candidates: list[Candidate]) -> list[Score]:
    """Each player against the mean points of the position."""
    if not candidates:
        return []
    average = mean(candidate.points for candidate in candidates)
    return [score(candidate, average) for candidate in candidates]


def best(scores: list[Score], rank: Callable[[Score], float]) -> list[Score]:
    return sorted(scores, key=lambda s: (rank(s), s.player_id))[:LIST_SIZE]


def underrated_in_price_band(candidates: list[Candidate]) -> list[Score]:
    """Cheaper than the position's median price and above the median of the band."""
    cutoff = median_price(candidates)
    cheap = [
        s
        for s in price_band_scores(candidates)
        if s.difference > 0 and s.price < cutoff
    ]
    return best(cheap, lambda s: -s.difference)


def overrated_in_price_band(candidates: list[Candidate]) -> list[Score]:
    """Dearer than the position's median price and below the median of the band."""
    cutoff = median_price(candidates)
    dear = [
        s
        for s in price_band_scores(candidates)
        if s.difference < 0 and s.price > cutoff
    ]
    return best(dear, lambda s: s.difference)


def underrated_vs_position(candidates: list[Candidate]) -> list[Score]:
    """Above the position's mean, the most points above it per £m first."""
    above = [s for s in position_scores(candidates) if s.difference > 0]
    return best(above, lambda s: -s.difference / float(s.price))


def overrated_vs_position(candidates: list[Candidate]) -> list[Score]:
    """Below the position's mean, the most points below it times price first."""
    below = [s for s in position_scores(candidates) if s.difference < 0]
    return best(below, lambda s: s.difference * float(s.price))


def median_price(candidates: list[Candidate]) -> Decimal:
    return (
        median(candidate.price for candidate in candidates)
        if candidates
        else Decimal(0)
    )

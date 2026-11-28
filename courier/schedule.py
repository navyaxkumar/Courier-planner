"""Arrival times, lateness, and deadline-aware route repair."""
from __future__ import annotations

from collections import defaultdict
from typing import Sequence

from .models import SHIFT_START_MIN, Parcel
from .routing import Matrix, tour_length

LATE_WEIGHT = {1: 5, 2: 3, 3: 1}  # an urgent minute late hurts five times more


def arrival_times(order: Sequence[str], depot: str, dist: Matrix,
                  speed_kmph: float, service_min: float) -> dict[str, float]:
    clock, here = float(SHIFT_START_MIN), depot
    times = {}
    for stop in order:
        clock += dist[here][stop] / speed_kmph * 60
        times[stop] = clock
        clock += service_min
        here = stop
    # Parcels addressed to the depot itself are handed over before leaving.
    times[depot] = float(SHIFT_START_MIN)
    return times


def lateness(order: Sequence[str], depot: str, dist: Matrix, parcels: Sequence[Parcel],
             speed_kmph: float, service_min: float) -> tuple[int, float]:
    """Return (number of late parcels, priority-weighted late minutes)."""
    times = arrival_times(order, depot, dist, speed_kmph, service_min)
    count, penalty = 0, 0.0
    for p in parcels:
        late = times[p.destination] - p.deadline
        if late > 1e-9:
            count += 1
            penalty += late * LATE_WEIGHT[p.priority]
    return count, penalty


def deadline_aware_route(base: Sequence[str], depot: str, dist: Matrix,
                         parcels: Sequence[Parcel], speed_kmph: float,
                         service_min: float, max_rounds: int = 50) -> list[str]:
    """Local search minimising (late parcels, weighted lateness, distance).

    Starts from the best of the given tour and the earliest-deadline-first tour,
    then tries relocating one stop or reversing one segment until no move helps.
    Heuristic: it does not guarantee the optimum.
    """
    if not base:
        return []
    earliest: dict[str, int] = defaultdict(lambda: 10 ** 9)
    for p in parcels:
        earliest[p.destination] = min(earliest[p.destination], p.deadline)

    def objective(order):
        count, penalty = lateness(order, depot, dist, parcels, speed_kmph, service_min)
        return (count, round(penalty, 6), round(tour_length(order, depot, dist), 6))

    edf = sorted(base, key=lambda s: (earliest[s], s))
    current = min([list(base), edf], key=objective)
    score = objective(current)
    n = len(current)
    for _ in range(max_rounds):
        improved = False
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                moved = current[:]
                moved.insert(j, moved.pop(i))
                candidates = [moved]
                if i < j:
                    candidates.append(current[:i] + current[i:j + 1][::-1] + current[j + 1:])
                for candidate in candidates:
                    value = objective(candidate)
                    if value < score:
                        current, score, improved = candidate, value, True
                        break
        if not improved:
            break
    return current

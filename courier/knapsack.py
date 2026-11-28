"""Parcel selection for one trip: 0/1 knapsack."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import gcd
from typing import Sequence

from .models import SHIFT_START_MIN, Parcel

PRIORITY_POINTS = {1: 100, 2: 60, 3: 30}
URGENCY_HORIZON_MIN = 480
MAX_DP_CELLS = 30_000_000


def parcel_score(parcel: Parcel) -> int:
    """Benefit of carrying a parcel on this trip (integer, higher is better).

    priority points + urgency (1 point per 10 min the deadline is closer than
    8 h after shift start) + 1 point per Rs 100 of value.
    """
    minutes_left = max(0, parcel.deadline - SHIFT_START_MIN)
    urgency = max(0, URGENCY_HORIZON_MIN - minutes_left) // 10
    return PRIORITY_POINTS[parcel.priority] + urgency + parcel.value // 100


@dataclass
class Selection:
    chosen: list[Parcel]
    score: int
    weight_g: int
    method: str
    table: list[list[int]] | None = None
    unit_g: int = 1
    capacity_units: int = 0


def scale_weights(parcels: Sequence[Parcel], capacity_g: int) -> tuple[int, list[int], int]:
    """Divide all weights by their gcd, which shrinks the DP table losslessly."""
    unit = 0
    for p in parcels:
        unit = gcd(unit, p.weight_g)
    unit = unit or 1
    weights = [p.weight_g // unit for p in parcels]
    # Flooring is exact: every subset weight is a multiple of the unit.
    return unit, weights, capacity_g // unit


def knapsack_dp(parcels: Sequence[Parcel], capacity_g: int) -> Selection:
    """Exact 0/1 knapsack, O(n * W) time and space, with back-tracking.

    table[i][w] = best score using the first i parcels with capacity w.
    """
    if capacity_g < 0:
        raise ValueError("capacity cannot be negative")
    unit, weights, cap = scale_weights(parcels, capacity_g)
    cap = min(cap, sum(weights))  # capacity beyond the total load is useless
    if (len(parcels) + 1) * (cap + 1) > MAX_DP_CELLS:
        raise ValueError("DP table too large; use coarser parcel weights (e.g. steps of 100 g)")
    scores = [parcel_score(p) for p in parcels]
    table = [[0] * (cap + 1)]
    for w_i, s_i in zip(weights, scores):
        prev = table[-1]
        row = prev[:]
        for w in range(w_i, cap + 1):
            take = prev[w - w_i] + s_i
            if take > row[w]:
                row[w] = take
        table.append(row)

    chosen: list[Parcel] = []
    w = cap
    for i in range(len(parcels), 0, -1):
        if table[i][w] != table[i - 1][w]:  # value changed => item i was taken
            chosen.append(parcels[i - 1])
            w -= weights[i - 1]
    chosen.reverse()
    return Selection(chosen, table[-1][cap], sum(p.weight_g for p in chosen),
                     "dynamic programming", table, unit, cap)


def knapsack_value_only(parcels: Sequence[Parcel], capacity_g: int) -> int:
    """Space-optimised DP: O(W) memory, best score only (no item list)."""
    _, weights, cap = scale_weights(parcels, capacity_g)
    cap = min(cap, sum(weights))
    best = [0] * (cap + 1)
    for parcel, w_i in zip(parcels, weights):
        s_i = parcel_score(parcel)
        for w in range(cap, w_i - 1, -1):  # downwards: each item used once
            if best[w - w_i] + s_i > best[w]:
                best[w] = best[w - w_i] + s_i
    return best[cap]


def knapsack_greedy(parcels: Sequence[Parcel], capacity_g: int) -> Selection:
    """1/2-approximation: better of (score/weight greedy) and (best single item)."""
    fitting = [p for p in parcels if p.weight_g <= capacity_g]
    chosen, load = [], 0
    for p in sorted(fitting, key=lambda p: (-parcel_score(p) / p.weight_g, p.parcel_id)):
        if load + p.weight_g <= capacity_g:
            chosen.append(p)
            load += p.weight_g
    total = sum(map(parcel_score, chosen))
    if fitting:
        single = max(fitting, key=parcel_score)
        if parcel_score(single) > total:
            chosen, load, total = [single], single.weight_g, parcel_score(single)
    return Selection(chosen, total, load, "greedy 1/2-approximation")


def knapsack_bruteforce(parcels: Sequence[Parcel], capacity_g: int) -> int:
    """O(2^n) exhaustive search, for testing only."""
    if len(parcels) > 20:
        raise ValueError("brute force is limited to 20 parcels")
    best = 0
    for size in range(len(parcels) + 1):
        for subset in combinations(parcels, size):
            if sum(p.weight_g for p in subset) <= capacity_g:
                best = max(best, sum(map(parcel_score, subset)))
    return best

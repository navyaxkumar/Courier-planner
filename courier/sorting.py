"""Sorting algorithms and the parcel priority order.

Merge sort is the planner's default: O(n log n) in every case and stable, so
parcels with equal keys keep their input order. The others exist so the
benchmark can justify that choice with measurements.
"""
from __future__ import annotations

import random
from typing import Any, Callable, Sequence

from .models import Parcel

Key = Callable[[Any], Any]


def parcel_key(parcel: Parcel) -> tuple:
    """Priority class first, then earliest deadline, then higher value."""
    return (parcel.priority, parcel.deadline, -parcel.value, parcel.parcel_id)


def merge_sort(items: Sequence, key: Key = lambda x: x) -> list:
    """Iterative (bottom-up) stable merge sort."""
    src = [(key(item), item) for item in items]
    n = len(src)
    dst = src[:]
    width = 1
    while width < n:
        for low in range(0, n, 2 * width):
            mid, high = min(low + width, n), min(low + 2 * width, n)
            i, j = low, mid
            for k in range(low, high):
                # "not right < left" keeps equal keys in original order.
                if i < mid and (j >= high or not src[j][0] < src[i][0]):
                    dst[k] = src[i]
                    i += 1
                else:
                    dst[k] = src[j]
                    j += 1
        src, dst = dst, src
        width *= 2
    return [item for _, item in src]


def quick_sort(items: Sequence, key: Key = lambda x: x, seed: int = 7) -> list:
    """Randomised three-way quicksort with an explicit stack (not stable)."""
    data = [(key(item), item) for item in items]
    rng = random.Random(seed)
    stack = [(0, len(data) - 1)]
    while stack:
        low, high = stack.pop()
        if low >= high:
            continue
        pivot = data[rng.randint(low, high)][0]
        lt, i, gt = low, low, high
        while i <= gt:
            if data[i][0] < pivot:
                data[lt], data[i] = data[i], data[lt]
                lt += 1
                i += 1
            elif pivot < data[i][0]:
                data[gt], data[i] = data[i], data[gt]
                gt -= 1
            else:
                i += 1
        stack.append((low, lt - 1))
        stack.append((gt + 1, high))
    return [item for _, item in data]


def heap_sort(items: Sequence, key: Key = lambda x: x) -> list:
    """In-place max-heap sort, O(n log n), not stable."""
    data = [(key(item), item) for item in items]

    def sift_down(root: int, end: int) -> None:
        while (child := 2 * root + 1) < end:
            if child + 1 < end and data[child][0] < data[child + 1][0]:
                child += 1
            if not data[root][0] < data[child][0]:
                return
            data[root], data[child] = data[child], data[root]
            root = child

    n = len(data)
    for start in range(n // 2 - 1, -1, -1):
        sift_down(start, n)
    for end in range(n - 1, 0, -1):
        data[0], data[end] = data[end], data[0]
        sift_down(0, end)
    return [item for _, item in data]


def insertion_sort(items: Sequence, key: Key = lambda x: x) -> list:
    """O(n^2) baseline, stable."""
    data = [(key(item), item) for item in items]
    for i in range(1, len(data)):
        current = data[i]
        j = i - 1
        while j >= 0 and current[0] < data[j][0]:
            data[j + 1] = data[j]
            j -= 1
        data[j + 1] = current
    return [item for _, item in data]


ALGORITHMS = {
    "merge": merge_sort,
    "quick": quick_sort,
    "heap": heap_sort,
    "insertion": insertion_sort,
}

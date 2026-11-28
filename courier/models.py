"""Data model and validated file loading (CSV parcels, JSON road graph)."""
from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

from .graph import Graph

SHIFT_START_MIN = 9 * 60  # couriers leave the depot at 09:00
PRIORITY_NAMES = {1: "URGENT", 2: "EXPRESS", 3: "STANDARD"}
REQUIRED_COLUMNS = ("parcel_id", "destination", "weight_kg", "priority", "deadline", "value")


class DataError(ValueError):
    """Raised when an input file is malformed."""


@dataclass(frozen=True)
class Parcel:
    parcel_id: str
    destination: str      # node id in the road graph
    weight_g: int         # integer grams, so the DP never sees floats
    priority: int         # 1 = urgent, 2 = express, 3 = standard
    deadline: int         # minutes after midnight
    value: int            # declared delivery value in rupees

    @property
    def weight_kg(self) -> float:
        return self.weight_g / 1000


def parse_clock(text: str) -> int:
    try:
        hours, minutes = (int(part) for part in text.strip().split(":"))
    except ValueError:
        raise DataError(f"bad time '{text}', expected HH:MM") from None
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        raise DataError(f"time out of range: '{text}'")
    return hours * 60 + minutes


def format_clock(minutes: float) -> str:
    total = int(math.ceil(minutes - 1e-9))
    return f"{total // 60:02d}:{total % 60:02d}"


def load_parcels(path: Path) -> list[Parcel]:
    parcels: list[Parcel] = []
    seen: set[str] = set()
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = set(REQUIRED_COLUMNS) - set(reader.fieldnames or [])
        if missing:
            raise DataError(f"{path}: missing columns {sorted(missing)}")
        for line, row in enumerate(reader, start=2):
            try:
                kg = float(row["weight_kg"])
                priority = int(row["priority"])
                value = int(row["value"])
                deadline = parse_clock(row["deadline"])
                pid = row["parcel_id"].strip()
                dest = row["destination"].strip()
            except (TypeError, ValueError, AttributeError) as error:
                raise DataError(f"{path} line {line}: {error}") from None
            if not pid or pid in seen:
                raise DataError(f"{path} line {line}: empty or duplicate parcel_id '{pid}'")
            if not math.isfinite(kg) or round(kg * 1000) <= 0:
                raise DataError(f"{path} line {line}: weight must be positive")
            if priority not in PRIORITY_NAMES:
                raise DataError(f"{path} line {line}: priority must be 1, 2 or 3")
            if value < 0:
                raise DataError(f"{path} line {line}: value cannot be negative")
            seen.add(pid)
            parcels.append(Parcel(pid, dest, round(kg * 1000), priority, deadline, value))
    return parcels


def load_graph(path: Path) -> tuple[Graph, str]:
    """Return (graph, depot_id)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        graph = Graph()
        for node in data["nodes"]:
            graph.add_node(node["id"], node.get("name", node["id"]),
                           float(node["x"]), float(node["y"]))
        for u, v, distance in data["edges"]:
            graph.add_edge(u, v, float(distance))
        depot = data["depot"]
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise DataError(f"{path}: invalid graph file ({error})") from None
    if depot not in graph.adj:
        raise DataError(f"{path}: depot '{depot}' is not a node")
    return graph, depot

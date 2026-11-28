"""Route map and packing diagram (needs matplotlib; the planner works without it)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from .graph import Graph
from .planner import Plan

SURFACE, INK, MUTED, ROAD = "#ffffff", "#191919", "#666666", "#dcdcdc"
BLUE, ORANGE = "#257de0", "#f47230"


def route_map(graph: Graph, plan: Plan, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 7), dpi=160)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    small = graph.node_count <= 30
    for u, neighbours in graph.adj.items():
        for v, w in neighbours.items():
            if u < v:
                (x1, y1), (x2, y2) = graph.pos[u], graph.pos[v]
                ax.plot([x1, x2], [y1, y2], color=ROAD, lw=1.1, zorder=1)
                if small:
                    ax.text((x1 + x2) / 2, (y1 + y2) / 2, f"{w:g}", fontsize=7, color=MUTED,
                            ha="center", va="center", zorder=3.5,
                            bbox=dict(fc=SURFACE, ec="none", pad=0.6))
    for a, b in zip(plan.full_path, plan.full_path[1:]):
        ax.annotate("", xy=graph.pos[b], xytext=graph.pos[a], zorder=3,
                    arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.8 if small else 1.1,
                                    shrinkA=7, shrinkB=7))
    others = [n for n in graph.adj if n not in plan.stops and n != plan.depot]
    if others:
        ax.scatter(*zip(*(graph.pos[n] for n in others)), s=45 if small else 10,
                   color=SURFACE, edgecolor=MUTED, zorder=4, label="other junction")
    order = plan.route.order
    if order:
        ax.scatter(*zip(*(graph.pos[n] for n in order)), s=240 if small else 70,
                   color=BLUE, zorder=5, label="delivery stop (number = visit order)")
        for i, stop in enumerate(order, 1):
            ax.text(*graph.pos[stop], str(i), color="white", fontsize=8 if small else 5,
                    ha="center", va="center", fontweight="bold", zorder=6)
    ax.scatter(*graph.pos[plan.depot], s=260 if small else 110, marker="s",
               color=ORANGE, zorder=7, label="depot")
    if small:
        for node, (x, y) in graph.pos.items():
            ax.annotate(f"{node}  {graph.names[node]}", (x, y), xytext=(0, -15),
                        textcoords="offset points", ha="center", va="top", fontsize=8, color=INK,
                        zorder=8, bbox=dict(fc=SURFACE, ec="none", pad=1, alpha=0.9))
    ax.set_title(f"Delivery route: {plan.route.distance_km:.2f} km, {len(order)} stops "
                 f"({plan.chosen_route})", color=INK, loc="left", fontsize=12)
    ax.set_xlabel("x (km)", color=MUTED)
    ax.set_ylabel("y (km)", color=MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_aspect("equal", adjustable="datalim")
    ax.margins(0.09)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=3, frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def packing_diagram(plan: Plan, path: Path) -> None:
    """Load stack drawn bottom-up; block height is proportional to weight."""
    if not plan.load_order or len(plan.load_order) > 25:
        return
    visit = {s: i for i, s in enumerate(plan.route.order, 1)}
    fig, ax = plt.subplots(figsize=(6.5, 7), dpi=160)
    fig.patch.set_facecolor(SURFACE)
    y = 0.0
    for p in plan.load_order:
        height = p.weight_kg
        ax.add_patch(Rectangle((0, y), 1, height, fc=BLUE, ec=SURFACE, lw=2))
        ax.text(1.04, y + height / 2,
                f"{p.parcel_id}   {p.weight_kg:g} kg   stop {visit.get(p.destination, 0)} ({p.destination})",
                va="center", fontsize=9, color=INK)
        y += height
    capacity = plan.capacity_g / 1000
    ax.add_patch(Rectangle((0, 0), 1, capacity, fill=False, ec=MUTED, lw=1.2, ls="--"))
    ax.text(0.5, capacity * 1.015, f"capacity {capacity:g} kg", ha="center", fontsize=9, color=MUTED)
    ax.set_xlim(-0.05, 2.5)
    ax.set_ylim(-capacity * 0.02, capacity * 1.07)
    ax.set_ylabel("cumulative weight (kg), bottom = loaded first", color=MUTED)
    ax.set_xticks([])
    ax.tick_params(colors=MUTED, labelsize=8)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title(f"Packing plan: {plan.selection.weight_g / 1000:g} of {capacity:g} kg used",
                 loc="left", color=INK, fontsize=12)
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)

"""
GBFS — Informed Search (độc lập, sử dụng search.GREEDY_BFS từ search.py)
Phụ trách: Phước Anh
Ứng dụng: Greedy Best-First Search ưu tiên nhánh có lợi nhuận kỳ vọng tức thời h(n) tốt nhất.
"""

from __future__ import annotations

import heapq
from itertools import count
import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

def _run_greedy_bfs(problem):
    """Greedy Best-First Search (theo search.py)."""
    counter = count()
    start = (problem.initial_state, None, None)
    pq = [(problem.get_heuristic(start[0]), next(counter), start)]
    reached = {start[0]: start}
    while pq:
        _, _, node = heapq.heappop(pq)
        if problem.is_goal(node[0]):
            path = []
            cur = node
            while cur is not None:
                path.append(cur)
                cur = cur[1]
            return path[::-1]
        for action, next_state in problem.get_successors(node[0]):
            if next_state not in reached:
                child = (next_state, node, action)
                reached[next_state] = child
                heapq.heappush(pq, (problem.get_heuristic(next_state), next(counter), child))
    return None

ALGO_INFO = {
    "id": "gbfs",
    "name": "GBFS",
    "group": "Informed Search",
    "owner": "Phước Anh",
    "description": "Greedy Best-First Search (search.GREEDY_BFS) tối ưu lợi ích tức thời h(n).",
}

_RARITY_BY_NAME = {r["name"].lower(): r for r in RARITIES}
_CAT_BY_ID = {c["id"]: c for c in CATEGORIES}


def _estimate_box_value(observation: dict[str, Any]) -> float:
    ref = observation.get("publicRefRange") or {"low": 250, "high": 900}
    low, high = ref["low"], ref["high"]
    item_count = 7
    has_high = None

    for info in observation.get("publicInfo", []):
        if info.get("key") == "item_count":
            m = re.search(r"(\d+)", info.get("text", ""))
            if m:
                item_count = int(m.group(1))
        elif info.get("key") == "high_tier_presence":
            has_high = "KHÔNG" not in info.get("text", "")

    known_val = 0.0
    known_ids = set()
    has_range_clue = False
    for c in observation.get("myPrivateClues", []):
        meta = c.get("meta") or {}
        if c.get("type") == "reveal_item" and meta.get("revealedItemId") not in known_ids:
            known_ids.add(meta["revealedItemId"])
            r_obj = _RARITY_BY_NAME.get(str(meta.get("rarityName", "")).lower(), RARITIES[0])
            c_obj = _CAT_BY_ID.get(meta.get("categoryId", "equipment"), CATEGORIES[2])
            known_val += r_obj["base_value"] * c_obj["multiplier"]
        elif c.get("type") == "value_range":
            has_range_clue = True
            low = max(low, int(meta.get("lowBound", low)))
            high = min(high, int(meta.get("highBound", high)))

    unknown = max(0, item_count - len(known_ids))
    item_est = known_val + unknown * (95.0 if has_high else 55.0)
    range_mid = (low + high) / 2.0
    if has_range_clue:
        return 0.65 * range_mid + 0.35 * item_est
    if known_ids:
        return 0.55 * item_est + 0.45 * ((ref["low"] + ref["high"]) / 2.0)
    return (ref["low"] + ref["high"]) / 2.0


def _estimate_clue_cap(observation: dict[str, Any]) -> float:
    title = ((observation.get("clueSummary") or {}).get("title") or "").lower()
    base = 40.0 if "giá trị" in title else (35.0 if "legendary" in title or "cao nhất" in title else 28.0)
    refund_cushion = GAME_CONFIG.get("clue_refund_per_clue", 10)
    rnd_factor = 1.0 if observation.get("round", 1) <= 2 else 0.85
    return min(observation["myBudget"] * 0.25, (base + refund_cushion) * rnd_factor)


class _AuctionGBFSProblem:
    def __init__(self, min_bid: int, step: int, budget: int, est_value: float):
        self.min_bid = min_bid
        self.step = max(1, step)
        self.budget = budget
        self.est_value = est_value
        self.initial_state = ("START", 0)
        self.nodes_expanded = 0

    def is_goal(self, state: tuple[str, int]) -> bool:
        return state[0] in ("BID", "PASS")

    def get_successors(self, state: tuple[str, int]) -> list[tuple[tuple[str, int], tuple[str, int]]]:
        self.nodes_expanded += 1
        if state[0] != "START":
            return []
        succs: list[tuple[tuple[str, int], tuple[str, int]]] = []
        if self.min_bid <= self.budget:
            for k in range(4):
                p = self.min_bid + k * self.step
                if p <= self.budget:
                    succs.append((("BID", p), ("BID", p)))
        succs.append((("PASS", 0), ("PASS", 0)))
        return succs

    def get_cost(self, action: Any) -> int:
        return 1

    def get_heuristic(self, state: tuple[str, int]) -> float:
        tag, price = state
        if tag == "START":
            return 0.0
        if tag == "PASS":
            return -2.0
        return -(self.est_value - price)


def _solve_with_gbfs(observation: dict, phase: str) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])
    step = int(auc["minIncrement"])

    est_val = _estimate_clue_cap(observation) if phase == "CLUE_AUCTION" else _estimate_box_value(observation) * 0.92
    problem = _AuctionGBFSProblem(min_bid, step, budget, est_val)
    path = _run_greedy_bfs(problem)
    ms = (time.perf_counter() - t0) * 1000.0

    if path and path[-1][0][0] == "BID":
        amt = int(path[-1][0][1])
        return {"type": "BID", "amount": amt}, {
            "nodesExpanded": problem.nodes_expanded,
            "decisionTimeMs": round(ms, 3),
            "status": "ACTIVE",
            "reason": f"GBFS chọn mức giá có biên lợi nhuận h(n)={est_val - amt:+.1f} xu → BID {amt}",
        }

    return {"type": "PASS"}, {
        "nodesExpanded": problem.nodes_expanded,
        "decisionTimeMs": round(ms, 3),
        "status": "ACTIVE",
        "reason": f"GBFS đánh giá ước lượng {est_val:.0f} < giá min {min_bid} → PASS",
    }


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_gbfs(observation, "CLUE_AUCTION")


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_gbfs(observation, "WAREHOUSE_AUCTION")

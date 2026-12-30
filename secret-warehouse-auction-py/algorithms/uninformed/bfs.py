"""
BFS — Uninformed Search (độc lập, sử dụng search.BFS từ search.py)
Phụ trách: Phước Anh
Ứng dụng: Duyệt theo chiều rộng không gian bước giá để tìm mức trả giá hợp lệ tối thiểu đạt mục tiêu lợi nhuận.
"""

from __future__ import annotations

from collections import deque
import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

def _run_bfs(problem):
    """Breadth-First Search (theo search.py)."""
    start = (problem.initial_state, None, None)  # (state, parent, action)
    if problem.is_goal(start[0]):
        return [start]
    frontier = deque([start])
    explored = set()
    while frontier:
        node = frontier.popleft()
        explored.add(node[0])
        for action, next_state in problem.get_successors(node[0]):
            if next_state not in explored and all(n[0] != next_state for n in frontier):
                child = (next_state, node, action)
                if problem.is_goal(next_state):
                    path = []
                    cur = child
                    while cur is not None:
                        path.append(cur)
                        cur = cur[1]
                    return path[::-1]
                frontier.append(child)
    return None

ALGO_INFO = {
    "id": "bfs",
    "name": "BFS",
    "group": "Uninformed Search",
    "owner": "Phước Anh",
    "description": "Duyệt theo chiều rộng (search.BFS) tìm chuỗi bước tăng giá ngắn nhất tới mục tiêu.",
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


class _AuctionBFSProblem:
    def __init__(self, min_bid: int, step: int, budget: int, target_cap: float):
        self.min_bid = min_bid
        self.step = max(1, step)
        self.budget = budget
        self.target_cap = target_cap
        self.initial_state = ("START", 0)
        self.nodes_expanded = 0

    def is_goal(self, state: tuple[str, int]) -> bool:
        tag, price = state
        return tag == "BID" and self.min_bid <= price <= min(self.budget, self.target_cap)

    def get_successors(self, state: tuple[str, int]) -> list[tuple[tuple[str, int], tuple[str, int]]]:
        self.nodes_expanded += 1
        tag, _ = state
        if tag in ("PASS", "BID"):
            return []
        succs: list[tuple[tuple[str, int], tuple[str, int]]] = []
        if self.min_bid <= self.budget:
            for k in range(3):
                p = self.min_bid + k * self.step
                if p <= self.budget:
                    succs.append((("BID", p), ("BID", p)))
        succs.append((("PASS", 0), ("PASS", 0)))
        return succs

    def get_cost(self, action: Any) -> int:
        return 1


def _solve_with_bfs(observation: dict, phase: str) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])
    step = int(auc["minIncrement"])

    cap = _estimate_clue_cap(observation) if phase == "CLUE_AUCTION" else min(budget, _estimate_box_value(observation) * 0.88)
    problem = _AuctionBFSProblem(min_bid, step, budget, cap)
    path = _run_bfs(problem)
    ms = (time.perf_counter() - t0) * 1000.0

    if path and len(path) >= 2 and path[-1][0][0] == "BID":
        bid_amt = int(path[-1][0][1])
        return {"type": "BID", "amount": bid_amt}, {
            "nodesExpanded": problem.nodes_expanded,
            "decisionTimeMs": round(ms, 3),
            "status": "ACTIVE",
            "reason": f"BFS tìm thấy bước giá đạt ngưỡng ≤ {cap:.0f} xu → BID {bid_amt} xu",
        }

    return {"type": "PASS"}, {
        "nodesExpanded": problem.nodes_expanded,
        "decisionTimeMs": round(ms, 3),
        "status": "ACTIVE",
        "reason": f"BFS không thấy mức giá ≤ {cap:.0f} xu (min={min_bid}) → PASS",
    }


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_bfs(observation, "CLUE_AUCTION")


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_bfs(observation, "WAREHOUSE_AUCTION")

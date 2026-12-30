"""
Simulated Annealing — Local Search (độc lập, sử dụng search.SIMULATED_ANNEALING từ search.py)
Phụ trách: Phước Anh
Ứng dụng: Tìm kiếm cục bộ kết hợp xác suất chấp nhận bước nhảy theo nhiệt độ T để tối ưu mức giá.
"""

from __future__ import annotations

import math
import random
import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

def _run_simulated_annealing(problem):
    """Simulated Annealing (theo search.py)."""
    current = problem.initial_state
    T = 100.0
    cooling = 0.95
    min_t = 0.01
    while T > min_t:
        if problem.is_goal(current):
            return current
        succs = problem.get_successors(current)
        if not succs:
            return current
        _, neighbor = random.choice(succs)
        delta = problem.get_heuristic(current) - problem.get_heuristic(neighbor)
        if delta > 0 or random.random() < math.exp(delta / T):
            current = neighbor
        T *= cooling
    return current

ALGO_INFO = {
    "id": "simulated_annealing",
    "name": "Simulated Annealing",
    "group": "Local Search",
    "owner": "Phước Anh",
    "description": "Tôi luyện mô phỏng (search.SIMULATED_ANNEALING) tối ưu hàm mục tiêu giá đấu.",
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


class _AuctionSAProblem:
    def __init__(self, min_bid: int, step: int, budget: int, est_value: float, phase: str):
        self.min_bid = min_bid
        self.step = max(1, step)
        self.budget = budget
        self.est_value = est_value
        self.phase = phase
        self.nodes_expanded = 0

        self.candidates: list[tuple[str, int]] = [("PASS", 0)]
        if min_bid <= budget:
            max_steps = min(8, (budget - min_bid) // self.step)
            for k in range(max_steps + 1):
                self.candidates.append(("BID", min_bid + k * self.step))
        self.initial_state = self.candidates[min(1, len(self.candidates) - 1)]

    def is_goal(self, state: tuple[str, int]) -> bool:
        return False

    def get_successors(self, state: tuple[str, int]) -> list[tuple[tuple[str, int], tuple[str, int]]]:
        self.nodes_expanded += 1
        idx = self.candidates.index(state) if state in self.candidates else 0
        nbrs = []
        for d in (-2, -1, 1, 2):
            ni = idx + d
            if 0 <= ni < len(self.candidates):
                s = self.candidates[ni]
                nbrs.append((s, s))
        return nbrs

    def get_cost(self, action: Any) -> int:
        return 1

    def get_heuristic(self, state: tuple[str, int]) -> float:
        tag, price = state
        if tag == "PASS":
            return 10.0 if self.phase == "WAREHOUSE_AUCTION" else 0.0
        profit = self.est_value - price
        if profit < 0:
            return abs(profit) * 2.5 + 20.0
        return -(profit * 0.8 + (price - self.min_bid) * 0.1)


def _solve_with_sa(observation: dict, phase: str) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])
    step = int(auc["minIncrement"])

    est_val = _estimate_clue_cap(observation) if phase == "CLUE_AUCTION" else _estimate_box_value(observation) * 0.90

    rng_state = random.getstate()
    random.seed(hash((observation.get("round", 1), min_bid, budget, phase)))
    try:
        problem = _AuctionSAProblem(min_bid, step, budget, est_val, phase)
        final_state = _run_simulated_annealing(problem)
    finally:
        random.setstate(rng_state)

    ms = (time.perf_counter() - t0) * 1000.0

    if final_state[0] == "BID" and min_bid <= final_state[1] <= budget:
        amt = int(final_state[1])
        return {"type": "BID", "amount": amt}, {
            "nodesExpanded": problem.nodes_expanded,
            "decisionTimeMs": round(ms, 3),
            "status": "ACTIVE",
            "reason": f"SA hội tụ sau làm nguội (ước lượng {est_val:.0f} xu) → BID {amt} xu",
        }

    return {"type": "PASS"}, {
        "nodesExpanded": problem.nodes_expanded,
        "decisionTimeMs": round(ms, 3),
        "status": "ACTIVE",
        "reason": f"SA đánh giá PASS tối ưu hơn (ước lượng {est_val:.0f}, min={min_bid})",
    }


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_sa(observation, "CLUE_AUCTION")


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_sa(observation, "WAREHOUSE_AUCTION")

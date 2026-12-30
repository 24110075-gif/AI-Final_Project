"""
Belief State BFS — Complex Environment (độc lập, sử dụng SENSORLESS_SEARCH từ search.py)
Phụ trách: Phước Anh
Ứng dụng: Duyệt trên tập niềm tin (Belief State) gồm các kịch bản giá trị Secret Box
          nhất quán với thông tin công khai và manh mối riêng để ra quyết định an toàn.
"""

from __future__ import annotations

import heapq
from itertools import count
import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

def _run_sensorless_belief_bfs(problem):
    """Belief-State Search (theo SENSORLESS_SEARCH trong search.py)."""
    counter = count()
    init_belief = problem.initial_belief_state
    pq = [(0, next(counter), init_belief, None)]  # (cost, id, belief, action)
    explored = set()
    while pq:
        cost, _, belief, act = heapq.heappop(pq)
        if belief in explored:
            continue
        if all(problem.is_goal(s) for s in belief):
            return act
        explored.add(belief)
        actions = sorted({a for s in belief for a, _ in problem.get_successors(s)})
        for a in actions:
            new_belief = set()
            for s in belief:
                nxt = [t for act_s, t in problem.get_successors(s) if act_s == a]
                new_belief.update(nxt if nxt else [s])
            fb = frozenset(new_belief)
            if fb not in explored:
                heapq.heappush(pq, (cost + 1, next(counter), fb, a))
    return None

ALGO_INFO = {
    "id": "belief_state_bfs",
    "name": "Belief State BFS",
    "group": "Complex Environment",
    "owner": "Phước Anh",
    "description": "Tìm kiếm trên tập niềm tin (search.SENSORLESS_SEARCH) xử lý môi trường thông tin ẩn.",
}

_RARITY_BY_NAME = {r["name"].lower(): r for r in RARITIES}
_CAT_BY_ID = {c["id"]: c for c in CATEGORIES}


def _extract_belief_bounds(observation: dict[str, Any]) -> tuple[float, float, float]:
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
    has_range = False
    for c in observation.get("myPrivateClues", []):
        meta = c.get("meta") or {}
        if c.get("type") == "reveal_item" and meta.get("revealedItemId") not in known_ids:
            known_ids.add(meta["revealedItemId"])
            r_obj = _RARITY_BY_NAME.get(str(meta.get("rarityName", "")).lower(), RARITIES[0])
            c_obj = _CAT_BY_ID.get(meta.get("categoryId", "equipment"), CATEGORIES[2])
            known_val += r_obj["base_value"] * c_obj["multiplier"]
        elif c.get("type") == "value_range":
            has_range = True
            low = max(low, int(meta.get("lowBound", low)))
            high = min(high, int(meta.get("highBound", high)))

    unknown = max(0, item_count - len(known_ids))
    item_est = known_val + unknown * (95.0 if has_high else 55.0)
    range_mid = (low + high) / 2.0
    if has_range:
        mid = 0.65 * range_mid + 0.35 * item_est
    elif known_ids:
        mid = 0.55 * item_est + 0.45 * ((ref["low"] + ref["high"]) / 2.0)
    else:
        mid = (ref["low"] + ref["high"]) / 2.0
    return float(low), float(mid), float(high)


def _estimate_clue_cap(observation: dict[str, Any]) -> float:
    title = ((observation.get("clueSummary") or {}).get("title") or "").lower()
    base = 40.0 if "giá trị" in title else (35.0 if "legendary" in title or "cao nhất" in title else 28.0)
    refund_cushion = GAME_CONFIG.get("clue_refund_per_clue", 10)
    rnd_factor = 1.0 if observation.get("round", 1) <= 2 else 0.85
    return min(observation["myBudget"] * 0.25, (base + refund_cushion) * rnd_factor)


class _BeliefAuctionProblem:
    def __init__(self, min_bid: int, budget: int, scenarios: list[tuple[str, float]]):
        self.min_bid = min_bid
        self.budget = budget
        self.initial_belief_state = frozenset((name, val, "NONE", 0) for name, val in scenarios)
        self.initial_state = next(iter(self.initial_belief_state))
        self.nodes_expanded = 0

    def is_goal(self, state: tuple[str, float, str, int]) -> bool:
        _, box_val, act, price = state
        if act == "BID":
            return price <= self.budget and price <= box_val * 0.92
        if act == "PASS":
            return self.min_bid > self.budget or self.min_bid > box_val * 0.92
        return False

    def get_successors(self, state: tuple[str, float, str, int]) -> list[tuple[str, tuple[str, float, str, int]]]:
        self.nodes_expanded += 1
        name, box_val, act, _ = state
        if act != "NONE":
            return []
        succs = [("PASS", (name, box_val, "PASS", 0))]
        if self.min_bid <= self.budget:
            succs.append(("BID", (name, box_val, "BID", self.min_bid)))
        return succs

    def get_cost(self, action: Any) -> int:
        return 1


def _solve_with_belief_bfs(observation: dict, phase: str) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])

    if phase == "CLUE_AUCTION":
        cap = _estimate_clue_cap(observation)
        scenarios = [("clue_low", cap * 0.95), ("clue_mid", cap * 1.05), ("clue_high", cap * 1.15)]
    else:
        low, mid, high = _extract_belief_bounds(observation)
        scenarios = [("box_low", max(low, mid * 0.85)), ("box_mid", mid), ("box_high", min(high, mid * 1.15))]

    problem = _BeliefAuctionProblem(min_bid, budget, scenarios)
    chosen = _run_sensorless_belief_bfs(problem)
    ms = (time.perf_counter() - t0) * 1000.0

    if chosen is not None:
        if chosen == "BID":
            return {"type": "BID", "amount": min_bid}, {
                "nodesExpanded": problem.nodes_expanded,
                "decisionTimeMs": round(ms, 3),
                "status": "ACTIVE",
                "reason": f"Belief BFS đồng thuận BID {min_bid} xu an toàn trên cả {len(scenarios)} kịch bản",
            }
        return {"type": "PASS"}, {
            "nodesExpanded": problem.nodes_expanded,
            "decisionTimeMs": round(ms, 3),
            "status": "ACTIVE",
            "reason": f"Belief BFS đồng thuận PASS (min={min_bid} rủi ro trên tập niềm tin)",
        }

    exp_val = sum(v for _, v in scenarios) / len(scenarios)
    if min_bid <= exp_val * 0.90 and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": problem.nodes_expanded,
            "decisionTimeMs": round(ms, 3),
            "status": "ACTIVE",
            "reason": f"Belief BFS kỳ vọng {exp_val:.0f} xu → BID {min_bid} xu",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": problem.nodes_expanded,
        "decisionTimeMs": round(ms, 3),
        "status": "ACTIVE",
        "reason": f"Belief BFS: kỳ vọng {exp_val:.0f} xu không đủ bù giá {min_bid} → PASS",
    }


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_belief_bfs(observation, "CLUE_AUCTION")


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_belief_bfs(observation, "WAREHOUSE_AUCTION")

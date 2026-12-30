"""
Forward Checking — CSP (độc lập, sử dụng BACKTRACKING_FC_SEARCH từ search.py)
Phụ trách: Phước Anh
Ứng dụng: Mô hình hóa các slot vật phẩm trong Secret Box thành bài toán CSP,
          dùng Forward Checking cắt sớm miền giá trị vi phạm manh mối & khoảng giá trị.
"""

from __future__ import annotations

import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

def _run_fc_csp(problem):
    """Backtracking + Forward Checking (theo BACKTRACKING_FC_SEARCH trong search.py)."""
    total_slots = problem.total_slots
    allowed = list(problem.allowed_rarities)
    exact_counts = problem.exact_counts
    low_b = problem.low_bound * 0.85
    high_b = problem.high_bound * 1.15
    min_r_val = _RARITY_VAL[allowed[0]]
    max_r_val = _RARITY_VAL[allowed[-1]]

    def backtrack(state: tuple[str, ...]) -> tuple[str, ...] | None:
        problem.nodes_expanded += 1
        if len(state) == total_slots:
            if problem.is_goal(state):
                return state
            return None

        rem = total_slots - len(state)
        cur_val = sum(_RARITY_VAL[r] for r in state)
        for r_id in allowed:
            # Forward Checking: cắt sớm nhánh vi phạm số lượng hoặc vượt [low_b, high_b]
            if r_id in exact_counts and sum(1 for x in state if x == r_id) >= exact_counts[r_id]:
                continue
            nxt_val = cur_val + _RARITY_VAL[r_id]
            if nxt_val + (rem - 1) * min_r_val > high_b or nxt_val + (rem - 1) * max_r_val < low_b:
                continue
            res = backtrack(state + (r_id,))
            if res is not None:
                return res
        return None

    return backtrack(problem.initial_state)

ALGO_INFO = {
    "id": "forward_checking",
    "name": "Forward Checking",
    "group": "CSP",
    "owner": "Phước Anh",
    "description": "CSP Backtracking + Forward Checking (search.BACKTRACKING_FC_SEARCH) suy diễn cấu hình Secret Box.",
}

_RARITY_VAL = {r["id"]: r["base_value"] * 1.18 for r in RARITIES}
_RARITY_BY_NAME = {r["name"].lower(): r for r in RARITIES}
_CAT_BY_ID = {c["id"]: c for c in CATEGORIES}


def _extract_csp_signals(observation: dict[str, Any]) -> dict[str, Any]:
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

    revealed: dict[str, dict[str, Any]] = {}
    exact_counts: dict[str, int] = {}
    has_range = False
    for c in observation.get("myPrivateClues", []):
        ct = c.get("type", "")
        meta = c.get("meta") or {}
        if ct == "reveal_item" and meta.get("revealedItemId"):
            revealed[meta["revealedItemId"]] = meta
        elif ct == "value_range":
            has_range = True
            low = max(low, int(meta.get("lowBound", low)))
            high = min(high, int(meta.get("highBound", high)))
        elif ct == "legendary_count":
            exact_counts["legendary"] = int(meta.get("legendCount", 0))
        elif ct == "epic_count":
            exact_counts["epic"] = int(meta.get("epicCount", 0))
        elif ct == "rare_count":
            exact_counts["rare"] = int(meta.get("rareCount", 0))

    if low > high:
        low, high = ref["low"], ref["high"]

    known_val = 0.0
    for rm in revealed.values():
        r_obj = _RARITY_BY_NAME.get(str(rm.get("rarityName", "")).lower(), RARITIES[0])
        c_obj = _CAT_BY_ID.get(rm.get("categoryId", "equipment"), CATEGORIES[2])
        known_val += r_obj["base_value"] * c_obj["multiplier"]

    unknown = max(0, item_count - len(revealed))
    item_est = known_val + unknown * (95.0 if has_high else 55.0)
    range_mid = (low + high) / 2.0
    est_val = (0.65 * range_mid + 0.35 * item_est) if has_range else ((0.55 * item_est + 0.45 * ((ref["low"] + ref["high"]) / 2.0)) if revealed else (ref["low"] + ref["high"]) / 2.0)

    return {
        "itemCount": item_count,
        "hasHighTier": has_high,
        "revealedItems": revealed,
        "lowBound": low,
        "highBound": high,
        "exactCounts": exact_counts,
        "estValue": est_val,
    }


def _estimate_clue_cap(observation: dict[str, Any]) -> float:
    title = ((observation.get("clueSummary") or {}).get("title") or "").lower()
    base = 40.0 if "giá trị" in title else (35.0 if "legendary" in title or "cao nhất" in title else 28.0)
    refund_cushion = GAME_CONFIG.get("clue_refund_per_clue", 10)
    rnd_factor = 1.0 if observation.get("round", 1) <= 2 else 0.85
    return min(observation["myBudget"] * 0.25, (base + refund_cushion) * rnd_factor)


class _WarehouseCSPProblem:
    def __init__(self, signals: dict[str, Any]):
        self.total_slots = min(10, max(1, signals["itemCount"]))
        self.low_bound = signals["lowBound"]
        self.high_bound = signals["highBound"]
        self.has_high_tier = signals["hasHighTier"]
        self.exact_counts = signals["exactCounts"]
        self.nodes_expanded = 0

        fixed = [str(rm.get("rarityName", "Common")).lower() for rm in signals["revealedItems"].values()]
        self.initial_state: tuple[str, ...] = tuple(fixed[: self.total_slots])
        self.allowed_rarities = [r["id"] for r in RARITIES]
        if self.has_high_tier is False:
            self.allowed_rarities = ["common", "rare"]

    def is_goal(self, state: tuple[str, ...]) -> bool:
        if len(state) != self.total_slots:
            return False
        est = sum(_RARITY_VAL[r] for r in state)
        if not (self.low_bound * 0.85 <= est <= self.high_bound * 1.15):
            return False
        if self.has_high_tier is True and not any(r in ("epic", "legendary") for r in state):
            return False
        for r_id, req in self.exact_counts.items():
            if sum(1 for r in state if r == r_id) != req:
                return False
        return True

    def get_successors(self, state: tuple[str, ...]) -> list[tuple[str, tuple[str, ...]]]:
        self.nodes_expanded += 1
        rem = self.total_slots - len(state)
        if rem <= 0:
            return []

        cur_val = sum(_RARITY_VAL[r] for r in state)
        min_r_val = _RARITY_VAL[self.allowed_rarities[0]]
        max_r_val = _RARITY_VAL[self.allowed_rarities[-1]]

        succs: list[tuple[str, tuple[str, ...]]] = []
        for r_id in self.allowed_rarities:
            if r_id in self.exact_counts and sum(1 for x in state if x == r_id) >= self.exact_counts[r_id]:
                continue
            nxt_val = cur_val + _RARITY_VAL[r_id]
            if nxt_val + (rem - 1) * min_r_val > self.high_bound * 1.15 or nxt_val + (rem - 1) * max_r_val < self.low_bound * 0.85:
                continue
            succs.append((r_id, state + (r_id,)))
        return succs

    def get_cost(self, action: Any) -> int:
        return 1


def _solve_with_fc(observation: dict, phase: str) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])

    sig = _extract_csp_signals(observation)
    problem = _WarehouseCSPProblem(sig)
    sol_state = _run_fc_csp(problem)
    ms = (time.perf_counter() - t0) * 1000.0

    est_val = (0.5 * sum(_RARITY_VAL[r] for r in sol_state) + 0.5 * sig["estValue"]) if sol_state else sig["estValue"]

    if phase == "CLUE_AUCTION":
        cap = _estimate_clue_cap(observation)
        if min_bid <= cap and min_bid <= budget:
            return {"type": "BID", "amount": min_bid}, {
                "nodesExpanded": problem.nodes_expanded,
                "decisionTimeMs": round(ms, 3),
                "status": "ACTIVE",
                "reason": f"Forward Checking suy diễn hộp ~{est_val:.0f} xu, mua clue ≤ {cap:.0f} → BID {min_bid}",
            }
        return {"type": "PASS"}, {
            "nodesExpanded": problem.nodes_expanded,
            "decisionTimeMs": round(ms, 3),
            "status": "ACTIVE",
            "reason": f"Forward Checking từ chối clue giá {min_bid} > ngưỡng {cap:.0f} → PASS",
        }

    safe_cap = est_val * 0.90
    if min_bid <= safe_cap and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": problem.nodes_expanded,
            "decisionTimeMs": round(ms, 3),
            "status": "ACTIVE",
            "reason": f"Forward Checking tìm thấy cấu hình hợp lệ ~{est_val:.0f} xu → BID {min_bid}",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": problem.nodes_expanded,
        "decisionTimeMs": round(ms, 3),
        "status": "ACTIVE",
        "reason": f"Forward Checking: giá {min_bid} vượt ngưỡng an toàn {safe_cap:.0f} → PASS",
    }


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_fc(observation, "CLUE_AUCTION")


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return _solve_with_fc(observation, "WAREHOUSE_AUCTION")

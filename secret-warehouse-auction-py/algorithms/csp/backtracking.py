"""
Backtracking — CSP
Phụ trách: Tân
Ứng dụng: Quay lui (Backtracking Search thuần, không lan truyền cung AC-3 hay Forward Checking)
gán độ hiếm {common, rare, epic, legendary} cho từng món đồ trong Secret Box sao cho khớp
thông tin công khai và manh mối riêng để thu hẹp khoảng giá [min, max] và ước lượng E[V].
Tham khảo cách mô hình hóa bài toán CSP của ac3.py và forward_checking.py.
"""

from __future__ import annotations

import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

ALGO_INFO = {
    "id": "backtracking",
    "name": "Backtracking",
    "group": "CSP",
    "owner": "Tân",
    "description": "Quay lui gán độ hiếm cho các món đồ khớp toàn bộ manh mối đã biết.",
}

_RARITY_IDS = [r["id"] for r in RARITIES]
_RARITY_BASE = {r["id"]: r["base_value"] for r in RARITIES}
_RARITY_WEIGHT = {r["id"]: r["weight"] for r in RARITIES}
_RARITY_BY_NAME = {r["name"].lower(): r["id"] for r in RARITIES}
_CAT_MULT = {c["id"]: c["multiplier"] for c in CATEGORIES}
_MIN_MULT = min(c["multiplier"] for c in CATEGORIES)  # 1.0
_MAX_MULT = max(c["multiplier"] for c in CATEGORIES)  # 1.35
_AVG_MULT = sum(c["multiplier"] for c in CATEGORIES) / len(CATEGORIES)
_RANK = {"common": 0, "rare": 1, "epic": 2, "legendary": 3}


def _clue_spent_and_owned(observation: dict[str, Any]) -> tuple[int, int, int]:
    clues = observation.get("myPrivateClues", [])
    spent = sum(int(c.get("paid", 0)) for c in clues)
    bought = sum(1 for c in clues if not c.get("isStarter"))
    return spent, len(clues), bought


def _parse_csp_constraints(observation: dict[str, Any]) -> dict[str, Any]:
    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    low, high = float(ref["low"]), float(ref["high"])
    item_count = 7
    has_high = None

    for f in observation.get("publicInfo", []):
        key = f.get("key")
        text = f.get("text", "")
        if key == "item_count":
            m = re.search(r"\d+", text)
            if m:
                item_count = max(5, min(10, int(m.group(0))))
        elif key == "high_tier_presence":
            has_high = "KHÔNG" not in text

    revealed_items: dict[str, dict[str, Any]] = {}
    exact_counts: dict[str, int] = {}
    has_range = False
    top_rarity = None

    for c in observation.get("myPrivateClues", []):
        ctype = c.get("type")
        meta = c.get("meta") or {}
        if ctype == "reveal_item" and meta.get("revealedItemId"):
            revealed_items[meta["revealedItemId"]] = meta
        elif ctype == "value_range" and "lowBound" in meta and "highBound" in meta:
            has_range = True
            low = max(low, float(meta["lowBound"]))
            high = min(high, float(meta["highBound"]))
        elif ctype == "top_item_category" and meta.get("rarityId"):
            top_rarity = meta["rarityId"]
        if "legendCount" in meta:
            exact_counts["legendary"] = int(meta["legendCount"])
        if "epicCount" in meta:
            exact_counts["epic"] = int(meta["epicCount"])
        if "rareCount" in meta:
            exact_counts["rare"] = int(meta["rareCount"])

    if high < low:
        low, high = float(ref["low"]), float(ref["high"])

    return {
        "itemCount": item_count,
        "hasHighTier": has_high,
        "revealedItems": revealed_items,
        "exactCounts": exact_counts,
        "lowBound": low,
        "highBound": high,
        "hasRange": has_range,
        "topRarity": top_rarity,
    }


def _solve_csp_backtracking(constraints: dict[str, Any]) -> dict[str, Any]:
    """
    Backtracking thuần theo mẫu AIMA:
      - Biến X_0..X_(n-1): độ hiếm của từng vật phẩm.
      - Kiểm tra tính nhất quán cục bộ (is_consistent) khi gán biến hiện tại.
      - Kiểm tra ràng buộc toàn cục khi đã gán đủ n biến.
    Lưu lại tối đa 24 nghiệm hợp lệ để ước lượng khoảng giá [sol_low, sol_high] và trung bình có trọng số.
    """
    n = constraints["itemCount"]
    has_high = constraints["hasHighTier"]
    exact_counts = constraints["exactCounts"]
    low_b = constraints["lowBound"]
    high_b = constraints["highBound"]
    top_rarity = constraints["topRarity"]
    revealed = list(constraints["revealedItems"].values())[:n]

    # Miền giá trị sau áp dụng ràng buộc đơn (unary)
    allowed = list(_RARITY_IDS)
    if has_high is False:
        allowed = [r for r in allowed if r in ("common", "rare")]
    if top_rarity in _RANK:
        allowed = [r for r in allowed if _RANK[r] <= _RANK[top_rarity]]
    for r_id, req in exact_counts.items():
        if req == 0 and r_id in allowed and len(allowed) > 1:
            allowed.remove(r_id)

    # Khởi tạo các biến cố định từ reveal_item (tương đương đặt biến có miền size=1 lên đầu)
    fixed_rarities: list[str] = []
    fixed_values: list[float] = []
    for rm in revealed:
        r_id = rm.get("rarityId") or _RARITY_BY_NAME.get(str(rm.get("rarityName", "")).lower(), "common")
        c_mult = _CAT_MULT.get(rm.get("categoryId", "equipment"), _AVG_MULT)
        fixed_rarities.append(r_id)
        fixed_values.append(_RARITY_BASE.get(r_id, 35) * c_mult * 1.025)

    assignment: list[str] = list(fixed_rarities)
    counts = {r: assignment.count(r) for r in _RARITY_IDS}
    fixed_sum = sum(fixed_values)
    rem_vars = max(0, n - len(fixed_rarities))

    solutions_val: list[float] = []
    solutions_weight: list[float] = []
    nodes_expanded = 0
    backtracks = 0
    max_nodes = 1200
    max_solutions = 24

    # Biên kiểm chứng nghiệm (nới theo hệ số multiplier thực tế của game)
    tol_low = low_b * 0.90
    tol_high = high_b * 1.12

    def is_consistent(val_r: str) -> bool:
        # Ràng buộc số lượng tối đa theo exact_counts
        if val_r in exact_counts and counts[val_r] >= exact_counts[val_r]:
            return False
        if top_rarity in _RANK and _RANK[val_r] > _RANK[top_rarity]:
            return False
        return True

    def is_valid_complete(total_est: float) -> bool:
        if has_high is True and counts["epic"] + counts["legendary"] == 0:
            return False
        for r_id, req in exact_counts.items():
            if counts[r_id] != req:
                return False
        # Chấp nhận nếu khoảng giá thực tế có thể phủ bởi hệ số nhóm & variance
        min_possible = total_est * (_MIN_MULT * 0.90 / (_AVG_MULT * 1.025))
        max_possible = total_est * (_MAX_MULT * 1.15 / (_AVG_MULT * 1.025))
        return max_possible >= tol_low and min_possible <= tol_high

    # Thứ tự ưu tiên thử giá trị dựa trên ràng buộc bắt buộc (giúp sớm tìm nghiệm nhất quán)
    ordered_domain = sorted(allowed, key=lambda r: (exact_counts.get(r, 0) == 0, -_RARITY_WEIGHT[r]))

    def backtrack(idx: int, cur_val: float, cur_w: float):
        nonlocal nodes_expanded, backtracks
        if nodes_expanded >= max_nodes or len(solutions_val) >= max_solutions:
            return
        nodes_expanded += 1

        if idx == rem_vars:
            if is_valid_complete(cur_val):
                solutions_val.append(cur_val)
                solutions_weight.append(cur_w)
            else:
                backtracks += 1
            return

        # Kiểm tra độ đủ số lượng còn thiếu đơn giản ở mức quay lui
        tried_any = False
        for r_id in ordered_domain:
            if not is_consistent(r_id):
                continue
            tried_any = True
            counts[r_id] += 1
            assignment.append(r_id)
            item_val = _RARITY_BASE[r_id] * _AVG_MULT * 1.025
            backtrack(idx + 1, cur_val + item_val, cur_w * (_RARITY_WEIGHT[r_id] / 100.0))
            assignment.pop()
            counts[r_id] -= 1
            if nodes_expanded >= max_nodes or len(solutions_val) >= max_solutions:
                return

        if not tried_any:
            backtracks += 1

    if rem_vars == 0:
        solutions_val.append(fixed_sum)
        solutions_weight.append(1.0)
    else:
        backtrack(0, fixed_sum, 1.0)

    # Tính kỳ vọng fallback từ trọng số độ hiếm nếu chưa tìm thấy nghiệm trong budget duyệt
    w_sum = sum(_RARITY_WEIGHT[r] for r in allowed) or 1
    ev_unknown = sum(_RARITY_BASE[r] * _RARITY_WEIGHT[r] for r in allowed) / w_sum * _AVG_MULT * 1.025
    fallback_ev = fixed_sum + rem_vars * ev_unknown
    mid_range = (low_b + high_b) / 2.0

    if solutions_val:
        tw = sum(solutions_weight)
        sol_avg = (sum(v * w for v, w in zip(solutions_val, solutions_weight)) / tw) if tw > 0 else (sum(solutions_val) / len(solutions_val))
        sol_min, sol_max = min(solutions_val), max(solutions_val)
        if constraints["hasRange"]:
            est = 0.68 * mid_range + 0.32 * sol_avg
            lo = max(low_b, min(sol_min * 0.92, est * 0.90))
            hi = min(high_b, max(sol_max * 1.08, est * 1.10))
        else:
            est = 0.55 * sol_avg + 0.45 * mid_range
            lo = max(low_b * 0.95, min(sol_min * 0.92, est * 0.88))
            hi = min(high_b * 1.05, max(sol_max * 1.08, est * 1.12))
    else:
        est = (0.72 * mid_range + 0.28 * fallback_ev) if constraints["hasRange"] else (0.50 * fallback_ev + 0.50 * mid_range)
        lo, hi = low_b, high_b

    if hi < lo:
        lo, hi = low_b, high_b

    return {
        "est": est,
        "low": lo,
        "high": hi,
        "nodes": nodes_expanded,
        "backtracks": backtracks,
        "solutions": len(solutions_val),
    }


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    min_bid = int(observation["auction"]["minRequiredBid"])
    budget = int(observation["myBudget"])
    spent_clue, owned_clues, bought_clues = _clue_spent_and_owned(observation)

    if min_bid > budget:
        return {"type": "PASS"}, {
            "nodesExpanded": 0,
            "decisionTimeMs": 0.0,
            "status": "ACTIVE",
            "reason": "Backtracking: không đủ xu mua manh mối -> PASS",
        }

    constraints = _parse_csp_constraints(observation)
    sol = _solve_csp_backtracking(constraints)
    title = ((observation.get("clueSummary") or {}).get("title") or "").lower()

    # Đánh giá giá trị thông tin của clue theo mức độ siết ràng buộc CSP
    if "±12%" in title or "ước lượng" in title:
        cap = 60
    elif "legendary" in title or "giá trị cao nhất" in title:
        cap = 50
    elif "epic" in title or "soi 1 vật phẩm" in title:
        cap = 40
    else:
        cap = 30

    ms = round((time.perf_counter() - t0) * 1000.0, 3)
    metrics = {
        "nodesExpanded": sol["nodes"],
        "backtracks": sol["backtracks"],
        "solutionsFound": sol["solutions"],
        "estimatedRange": [int(sol["low"]), int(sol["high"])],
        "decisionTimeMs": ms,
        "status": "ACTIVE",
    }

    if bought_clues >= 3 or spent_clue + min_bid > 145 or budget - min_bid < 760:
        metrics["reason"] = f"BT đã có {owned_clues} clue / giữ xu kho cuối (chi {spent_clue}) -> PASS"
        return {"type": "PASS"}, metrics

    if min_bid <= cap and min_bid <= budget:
        metrics["reason"] = f"BT({sol['solutions']} nghiệm, quay lui={sol['backtracks']}) trần {cap} -> BID {min_bid}"
        return {"type": "BID", "amount": min_bid}, metrics

    metrics["reason"] = f"BT({sol['solutions']} nghiệm) trần clue {cap} < {min_bid} -> PASS"
    return {"type": "PASS"}, metrics


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])
    spent_clue, owned_clues, bought_clues = _clue_spent_and_owned(observation)

    if min_bid > budget:
        return {"type": "PASS"}, {
            "nodesExpanded": 0,
            "decisionTimeMs": 0.0,
            "status": "ACTIVE",
            "reason": "Backtracking: không đủ xu đấu giá Secret Box -> PASS",
        }

    constraints = _parse_csp_constraints(observation)
    sol = _solve_csp_backtracking(constraints)
    spread = max(30.0, sol["high"] - sol["low"])
    risk_ratio = 0.89 if constraints["hasRange"] else (0.84 if sol["solutions"] > 0 else 0.80)
    refund_opp = GAME_CONFIG.get("clue_refund_per_clue", 10) * owned_clues
    safe_cap = int(sol["est"] * risk_ratio - spread * 0.06 - spent_clue * 0.30)

    has_bid = bought_clues > 0 or any(
        b.get("agentId") == observation["agentId"] and b.get("type") == "BID"
        for b in auc.get("bidHistory", [])
    )
    if not has_bid and min_bid <= sol["est"] * 0.84:
        safe_cap = max(safe_cap, min_bid)

    ms = round((time.perf_counter() - t0) * 1000.0, 3)
    metrics = {
        "nodesExpanded": sol["nodes"],
        "backtracks": sol["backtracks"],
        "solutionsFound": sol["solutions"],
        "estimatedRange": [int(sol["low"]), int(sol["high"])],
        "decisionTimeMs": ms,
        "status": "ACTIVE",
    }

    if min_bid <= safe_cap and min_bid <= budget:
        metrics["reason"] = (
            f"BT[{int(sol['low'])}..{int(sol['high'])}] ({sol['solutions']} nghiệm, quay lui={sol['backtracks']}, hoàn mất={refund_opp}) -> BID {min_bid}"
        )
        return {"type": "BID", "amount": min_bid}, metrics

    metrics["reason"] = (
        f"BT[{int(sol['low'])}..{int(sol['high'])}] ({sol['solutions']} nghiệm): giá {min_bid} > trần {safe_cap} -> PASS"
    )
    return {"type": "PASS"}, metrics

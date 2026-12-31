"""
DLS (Depth-Limited Search) — Uninformed Search
Phụ trách: Tân
Ứng dụng: DFS có giới hạn độ sâu (RECURSIVE-DLS theo AIMA) để tránh duyệt lan man
khi tìm chuỗi bước trả giá hợp lệ trong ngân sách. Phân biệt rõ SOLUTION / CUTOFF / FAILURE.
Có trích xuất biên giá nhất quán từ manh mối (ý tưởng CSP/Backtracking nhẹ) để đặt trần
ngân sách an toàn mà vẫn giữ nguyên bản chất tìm kiếm không dùng heuristic (uninformed).
"""

from __future__ import annotations

import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

ALGO_INFO = {
    "id": "dls",
    "name": "DLS",
    "group": "Uninformed Search",
    "owner": "Tân",
    "description": "DFS có giới hạn độ sâu (SOLUTION / CUTOFF / FAILURE) tránh duyệt lan man trong đấu giá.",
}

_RARITY_BASE = {r["id"]: r["base_value"] for r in RARITIES}
_RARITY_WEIGHT = {r["id"]: r["weight"] for r in RARITIES}
_RARITY_BY_NAME = {r["name"].lower(): r["id"] for r in RARITIES}
_CAT_MULT = {c["id"]: c["multiplier"] for c in CATEGORIES}
_AVG_MULT = sum(c["multiplier"] for c in CATEGORIES) / len(CATEGORIES)

_CUTOFF = "CUTOFF"
_FAILURE = "FAILURE"


def _clue_spent_and_owned(observation: dict[str, Any]) -> tuple[int, int, int]:
    """Trả về (tổng xu đã chi mua clue, số clue đang sở hữu, số clue đã mua)."""
    clues = observation.get("myPrivateClues", [])
    spent = sum(int(c.get("paid", 0)) for c in clues)
    bought = sum(1 for c in clues if not c.get("isStarter"))
    return spent, len(clues), bought


def _estimate_safe_cap(observation: dict[str, Any], phase: str) -> tuple[int, str]:
    """
    Tính trần giá an toàn từ thông tin công khai và manh mối riêng đang có
    (không dùng heuristic dẫn đường cho DLS — chỉ xác định biên trạng thái mục tiêu).
    """
    budget = int(observation["myBudget"])
    rnd = int(observation.get("round", 1))
    spent_clue, owned_clues, bought_clues = _clue_spent_and_owned(observation)

    if phase == "CLUE_AUCTION":
        # Không mua quá nhiều clue gây thiếu tiền / ăn mòn lợi nhuận khi thắng Secret Box
        max_total_clue_budget = 140
        per_clue_cap = 40 if rnd <= 2 else 35
        title = ((observation.get("clueSummary") or {}).get("title") or "").lower()
        if "±12%" in title or "ước lượng" in title:
            per_clue_cap += 15
        elif "legendary" in title or "giá trị cao nhất" in title:
            per_clue_cap += 10
        elif "epic" in title:
            per_clue_cap += 5

        remaining_clue_budget = max(0, max_total_clue_budget - spent_clue)
        if bought_clues == 0 and rnd >= 3:
            per_clue_cap = max(per_clue_cap, 45)
        cap = min(budget, per_clue_cap, remaining_clue_budget)
        if bought_clues >= 3:
            cap = 0
        return cap, f"trần clue {cap} xu (đã chi {spent_clue}, sở hữu {owned_clues})"

    # WAREHOUSE_AUCTION: kết hợp biên công khai + manh mối riêng (khử trùng vật phẩm)
    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    low, high = float(ref["low"]), float(ref["high"])
    item_count = 7
    has_high = None

    for info in observation.get("publicInfo", []):
        key = info.get("key")
        text = info.get("text", "")
        if key == "item_count":
            m = re.search(r"\d+", text)
            if m:
                item_count = max(5, min(10, int(m.group(0))))
        elif key == "high_tier_presence":
            has_high = "KHÔNG" not in text

    known_items: dict[str, float] = {}
    has_range = False
    exact_counts: dict[str, int] = {}

    for c in observation.get("myPrivateClues", []):
        ctype = c.get("type")
        meta = c.get("meta") or {}
        if ctype == "reveal_item" and meta.get("revealedItemId"):
            item_id = meta["revealedItemId"]
            r_id = meta.get("rarityId") or _RARITY_BY_NAME.get(str(meta.get("rarityName", "")).lower(), "common")
            c_mult = _CAT_MULT.get(meta.get("categoryId", "equipment"), _AVG_MULT)
            known_items[item_id] = _RARITY_BASE.get(r_id, 35) * c_mult * 1.02
        elif ctype == "value_range" and "lowBound" in meta and "highBound" in meta:
            has_range = True
            low = max(low, float(meta["lowBound"]))
            high = min(high, float(meta["highBound"]))
        # Đọc mọi khóa đếm có trong meta (bao gồm starter clue vòng chẵn có đủ 3 khóa)
        if "legendCount" in meta:
            exact_counts["legendary"] = int(meta["legendCount"])
        if "epicCount" in meta:
            exact_counts["epic"] = int(meta["epicCount"])
        if "rareCount" in meta:
            exact_counts["rare"] = int(meta["rareCount"])

    if high < low:
        low, high = float(ref["low"]), float(ref["high"])

    # Tính kỳ vọng cho các món chưa biết theo ràng buộc độ hiếm còn hợp lệ
    allowed = list(RARITIES)
    if has_high is False:
        allowed = [r for r in allowed if r["id"] in ("common", "rare")]
    w_sum = sum(r["weight"] for r in allowed) or 1
    ev_unknown = sum(r["base_value"] * r["weight"] for r in allowed) / w_sum * _AVG_MULT * 1.02

    unknown_cnt = max(0, item_count - len(known_items))
    item_est = sum(known_items.values()) + unknown_cnt * ev_unknown

    # Hiệu chỉnh nhẹ nếu biết chính xác số lượng hiếm
    if exact_counts and not has_range:
        known_by_rarity = {}
        for c in observation.get("myPrivateClues", []):
            if c.get("type") == "reveal_item" and c.get("meta", {}).get("revealedItemId"):
                m = c["meta"]
                known_by_rarity[m["revealedItemId"]] = m.get("rarityId", "common")
        rem_slots = max(0, item_count - len(known_by_rarity))
        known_extra = 0.0
        accounted = 0
        for r_id, req in exact_counts.items():
            seen = sum(1 for v in known_by_rarity.values() if v == r_id)
            missing = max(0, req - seen)
            missing = min(missing, rem_slots - accounted)
            known_extra += missing * _RARITY_BASE[r_id] * _AVG_MULT * 1.02
            accounted += missing
        left_over = max(0, rem_slots - accounted)
        item_est = sum(known_items.values()) + known_extra + left_over * (_RARITY_BASE["common"] * _AVG_MULT * 1.02)

    mid = (low + high) / 2.0
    if has_range:
        est = 0.72 * mid + 0.28 * item_est
        ratio = 0.86
    elif known_items or exact_counts:
        est = 0.55 * item_est + 0.45 * mid
        ratio = 0.82
    else:
        est = mid
        ratio = 0.79

    # Khấu trừ chi phí clue đã chi và phần hoàn tiền mất đi nếu thắng hộp
    refund_opportunity = GAME_CONFIG.get("clue_refund_per_clue", 10) * owned_clues
    raw_cap = int(est * ratio) - int(spent_clue * 0.45)
    # Nếu chưa tham gia lần nào, vẫn mở biên hợp lý tránh phạt -50 xu
    if bought_clues == 0 and raw_cap > 0:
        raw_cap = max(raw_cap, min(budget, int(est * 0.82)))
    cap = max(0, min(budget, raw_cap))
    return cap, f"ước ~{int(est)} xu (biên [{int(low)}..{int(high)}], chi clue={spent_clue}, hoàn mất={refund_opportunity})"


def _recursive_dls(
    price: int,
    step: int,
    max_price: int,
    goal_price: int,
    limit: int,
    path: list[int],
    visited_on_path: set[int],
    stats: dict[str, int],
) -> list[int] | str:
    """
    Cài đặt đúng mã giả RECURSIVE-DLS(node, problem, limit):
      - Trả về path nếu đạt goal_price.
      - Trả về "CUTOFF" nếu chạm giới hạn độ sâu `limit`.
      - Trả về "FAILURE" nếu hết nhánh hợp lệ mà không chạm giới hạn.
    """
    stats["nodes"] += 1

    if price == goal_price:
        return list(path)
    if limit == 0:
        stats["cutoffs"] += 1
        return _CUTOFF

    cutoff_occurred = False
    # Duyệt các bước tăng giá hợp lệ (không heuristic): +step, sau đó +2*step
    for mult in (1, 2):
        nxt = price + mult * step
        if nxt > max_price or nxt in visited_on_path:
            continue
        visited_on_path.add(nxt)
        path.append(nxt)
        result = _recursive_dls(nxt, step, max_price, goal_price, limit - 1, path, visited_on_path, stats)
        path.pop()
        visited_on_path.remove(nxt)

        if result == _CUTOFF:
            cutoff_occurred = True
        elif result != _FAILURE:
            return result

    return _CUTOFF if cutoff_occurred else _FAILURE


def _dls_search_bid(min_bid: int, step: int, target_cap: int, budget: int, depth_limit: int) -> dict[str, Any]:
    """Chạy DLS từ min_bid tìm chuỗi bước nâng hợp lệ chạm trần an toàn target_cap."""
    stats = {"nodes": 0, "cutoffs": 0}
    step = max(1, step)
    max_price = min(budget, target_cap)

    if min_bid > max_price:
        return {
            "found": False,
            "status": _FAILURE,
            "path": [],
            "target": None,
            "nodes": 1,
            "cutoffs": 0,
            "limit": depth_limit,
        }

    goal_price = max_price - ((max_price - min_bid) % step)
    result = _recursive_dls(
        price=min_bid,
        step=step,
        max_price=max_price,
        goal_price=goal_price,
        limit=depth_limit,
        path=[min_bid],
        visited_on_path={min_bid},
        stats=stats,
    )

    if isinstance(result, list):
        return {
            "found": True,
            "status": "SOLUTION",
            "path": result,
            "target": result[-1],
            "nodes": stats["nodes"],
            "cutoffs": stats["cutoffs"],
            "limit": depth_limit,
        }

    # Khi CUTOFF trong vùng hợp lệ (min_bid <= max_price), vẫn biết min_bid nằm trong trần an toàn
    return {
        "found": result == _CUTOFF and min_bid <= max_price,
        "status": result,
        "path": [min_bid] if result == _CUTOFF else [],
        "target": goal_price if result == _CUTOFF else None,
        "nodes": stats["nodes"],
        "cutoffs": stats["cutoffs"],
        "limit": depth_limit,
    }


def _solve(observation: dict[str, Any], phase: str) -> tuple[dict[str, Any], dict[str, Any]]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    step = int(auc["minIncrement"])
    budget = int(observation["myBudget"])
    depth_limit = 5 if phase == "CLUE_AUCTION" else 7

    cap, note = _estimate_safe_cap(observation, phase)
    res = _dls_search_bid(min_bid, step, cap, budget, depth_limit)
    ms = round((time.perf_counter() - t0) * 1000.0, 3)

    metrics = {
        "nodesExpanded": res["nodes"],
        "depthLimit": depth_limit,
        "cutoffs": res["cutoffs"],
        "searchStatus": res["status"],
        "decisionTimeMs": ms,
        "status": "ACTIVE",
    }

    if res["found"] and min_bid <= budget and min_bid <= cap:
        path_len = len(res["path"])
        if res["status"] == "SOLUTION":
            metrics["reason"] = (
                f"DLS(L={depth_limit}) SOLUTION {path_len} bước tới {res['target']} xu ({note}) -> BID {min_bid}"
            )
        else:
            metrics["reason"] = (
                f"DLS(L={depth_limit}) CUTOFF ({res['cutoffs']} nhánh) nhưng min={min_bid} <= {cap} ({note}) -> BID {min_bid}"
            )
        return {"type": "BID", "amount": min_bid}, metrics

    metrics["reason"] = (
        f"DLS(L={depth_limit}) {res['status']}: giá min {min_bid} > {cap} ({note}) -> PASS"
    )
    return {"type": "PASS"}, metrics


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    return _solve(observation, "CLUE_AUCTION")


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return _solve(observation, "WAREHOUSE_AUCTION")

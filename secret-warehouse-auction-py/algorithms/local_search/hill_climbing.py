"""
Hill Climbing (Steepest-Ascent + Multi-Start) — Local Search
Phụ trách: Tân
Ứng dụng: Leo đồi tinh chỉnh bộ tham số chiến lược (clue_cap, box_ratio, reserve_budget)
theo hàm mục tiêu dựa trên luật thật của game (hoàn tiền clue, phạt không tham gia -50 xu,
biên lợi nhuận khi thắng Secret Box). Tham khảo biểu diễn trạng thái của local_beam.py.
"""

from __future__ import annotations

import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

ALGO_INFO = {
    "id": "hill_climbing",
    "name": "Hill Climbing",
    "group": "Local Search",
    "owner": "Tân",
    "description": "Leo đồi (Steepest-Ascent) tinh chỉnh tham số đấu giá giữ bộ kiếm lời cao nhất.",
}

_RARITY_BASE = {r["id"]: r["base_value"] for r in RARITIES}
_RARITY_WEIGHT = {r["id"]: r["weight"] for r in RARITIES}
_RARITY_BY_NAME = {r["name"].lower(): r["id"] for r in RARITIES}
_CAT_MULT = {c["id"]: c["multiplier"] for c in CATEGORIES}
_AVG_MULT = sum(c["multiplier"] for c in CATEGORIES) / len(CATEGORIES)


def _clue_spent_and_owned(observation: dict[str, Any]) -> tuple[int, int, int]:
    clues = observation.get("myPrivateClues", [])
    spent = sum(int(c.get("paid", 0)) for c in clues)
    bought = sum(1 for c in clues if not c.get("isStarter"))
    return spent, len(clues), bought


def _estimate_box_value(observation: dict[str, Any]) -> dict[str, float]:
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

    known_items: dict[str, float] = {}
    known_rarities: dict[str, str] = {}
    exact_counts: dict[str, int] = {}
    has_range = False
    top_rarity = None

    for c in observation.get("myPrivateClues", []):
        ctype = c.get("type")
        meta = c.get("meta") or {}
        if ctype == "reveal_item" and meta.get("revealedItemId"):
            item_id = meta["revealedItemId"]
            r_id = meta.get("rarityId") or _RARITY_BY_NAME.get(str(meta.get("rarityName", "")).lower(), "common")
            c_mult = _CAT_MULT.get(meta.get("categoryId", "equipment"), _AVG_MULT)
            known_items[item_id] = _RARITY_BASE.get(r_id, 35) * c_mult * 1.025
            known_rarities[item_id] = r_id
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

    rank = {"common": 0, "rare": 1, "epic": 2, "legendary": 3}
    allowed = [r["id"] for r in RARITIES]
    if has_high is False:
        allowed = [r for r in allowed if r in ("common", "rare")]
    if top_rarity in rank:
        allowed = [r for r in allowed if rank[r] <= rank[top_rarity]]
    for r_id, req in exact_counts.items():
        if req == 0 and r_id in allowed and len(allowed) > 1:
            allowed.remove(r_id)

    w_sum = sum(_RARITY_WEIGHT[r] for r in allowed) or 1
    ev_unknown = sum(_RARITY_BASE[r] * _RARITY_WEIGHT[r] for r in allowed) / w_sum * _AVG_MULT * 1.025
    rem_slots = max(0, item_count - len(known_items))

    extra_known = 0.0
    accounted = 0
    for r_id, req in exact_counts.items():
        seen = sum(1 for v in known_rarities.values() if v == r_id)
        missing = min(max(0, req - seen), max(0, rem_slots - accounted))
        if missing > 0:
            extra_known += missing * _RARITY_BASE[r_id] * _AVG_MULT * 1.025
            accounted += missing

    leftover_slots = max(0, rem_slots - accounted)
    leftover_allowed = [r for r in allowed if r not in exact_counts] or allowed
    lw_sum = sum(_RARITY_WEIGHT[r] for r in leftover_allowed) or 1
    ev_leftover = sum(_RARITY_BASE[r] * _RARITY_WEIGHT[r] for r in leftover_allowed) / lw_sum * _AVG_MULT * 1.025

    if exact_counts:
        item_est = sum(known_items.values()) + extra_known + leftover_slots * ev_leftover
    else:
        item_est = sum(known_items.values()) + rem_slots * ev_unknown
        if has_high is True and not any(v in ("epic", "legendary") for v in known_rarities.values()):
            item_est = max(item_est, sum(known_items.values()) + max(0, rem_slots - 1) * ev_unknown + _RARITY_BASE["epic"] * _AVG_MULT)

    mid = (low + high) / 2.0
    if has_range:
        est = 0.72 * mid + 0.28 * item_est
        unc = max(30.0, high - low)
    elif known_items or exact_counts:
        est = 0.55 * item_est + 0.45 * mid
        unc = max(40.0, (high - low) * max(0.35, 1.0 - 0.12 * len(known_items) - 0.10 * len(exact_counts)))
    else:
        est = mid
        unc = max(50.0, high - low)

    return {"est": est, "low": low, "high": high, "unc": unc}


def _neighbors(param: tuple[int, float, int]) -> list[tuple[int, float, int]]:
    clue_cap, box_ratio, reserve = param
    out: list[tuple[int, float, int]] = []
    for dc in (-10, 0, 10):
        for dr in (-0.04, 0.0, 0.04):
            for dv in (-20, 0, 20):
                if dc == 0 and dr == 0 and dv == 0:
                    continue
                nc = max(20, min(85, clue_cap + dc))
                nr = round(max(0.68, min(0.96, box_ratio + dr)), 2)
                nv = max(720, min(900, reserve + dv))
                cand = (nc, nr, nv)
                if cand != param and cand not in out:
                    out.append(cand)
    return out


def _evaluate_param(
    param: tuple[int, float, int],
    belief: dict[str, float],
    budget: int,
    round_num: int,
    is_clue: bool,
    min_bid: int,
    spent_clue: int,
    owned_clues: int,
    title: str,
) -> float:
    """Hàm mục tiêu (càng lớn càng tốt) dựa theo luật thanh toán, hoàn tiền & phạt của project."""
    clue_cap, box_ratio, reserve = param
    est = belief["est"]
    unc = belief["unc"]
    refund_per_clue = GAME_CONFIG.get("clue_refund_per_clue", 10)

    if is_clue:
        # Ưu tiên clue giá trị thông tin cao (value_range ±12%, legendary, epic, top_item)
        t_low = title.lower()
        info_bonus = 18.0 if ("±12%" in t_low or "ước lượng" in t_low) else (
            12.0 if ("legendary" in t_low or "giá trị cao nhất" in t_low) else (8.0 if "epic" in t_low else 4.0)
        )
        ideal_cap = 26.0 + info_bonus + min(22.0, unc * 0.05) + max(0, (3 - round_num) * 3.0)
        fit_pen = abs(clue_cap - ideal_cap) * 0.9
        # Đảm bảo giữ đủ ngân sách reserve cho phiên đấu giá Secret Box cuối
        reserve_pen = max(0.0, reserve - (budget - clue_cap)) * 0.35
        total_spend_pen = max(0.0, (spent_clue + clue_cap) - 150) * 0.7
        # Đệm nhỏ từ cơ chế hoàn tiền +10 xu/clue nếu thua hộp
        refund_cushion = refund_per_clue * 0.25
        price_fit = -max(0.0, min_bid - clue_cap) * 0.35
        return 100.0 + refund_cushion - fit_pen - reserve_pen - total_spend_pen + price_fit

    # Phiên đấu giá Secret Box cuối: cạnh tranh trực tiếp với đối thủ để tối đa hóa wealth = budget + value
    risk_discount = min(0.14, unc / max(1.0, est * 3.0))
    safe_ratio = max(0.78, 0.94 - risk_discount)
    bid_price = est * box_ratio

    # Xác suất thắng tăng mạnh khi box_ratio tiến gần giá trị thật (đối thủ thường dừng quanh 0.78-0.90)
    win_prob = max(0.05, min(0.95, (box_ratio - 0.65) / 0.28))
    win_net = est - bid_price - spent_clue
    # Nếu bỏ qua, đối thủ thắng ở khoảng ~0.78*est và ta chỉ thu được refund bonus
    lose_net = owned_clues * refund_per_clue
    opp_gain_if_lose = max(0.0, est * 0.22 - 40.0)
    # Ưu tiên tối đa hóa lợi thế tài sản (my_profit - expected_opp_profit)
    edge_if_win = win_net + 0.35 * est * (box_ratio - 0.68)
    edge_if_lose = lose_net - opp_gain_if_lose * 0.6
    overpay_pen = max(0.0, (box_ratio - safe_ratio) * est * 2.4)
    low_risk_pen = max(0.0, bid_price - max(belief["low"], est * 0.86)) * 0.20
    return win_prob * edge_if_win + (1.0 - win_prob) * edge_if_lose - overpay_pen - low_risk_pen


def _steepest_ascent_hill_climbing(
    observation: dict[str, Any],
    is_clue: bool,
    max_steps: int = 8,
) -> tuple[tuple[int, float, int], float, int, int, int, dict[str, float]]:
    """
    Chạy Steepest-Ascent Hill Climbing từ 3 điểm khởi tạo khác nhau (ổn định theo seed):
    bảo thủ / cân bằng / chủ động để tránh kẹt cực đại địa phương.
    """
    belief = _estimate_box_value(observation)
    budget = int(observation["myBudget"])
    rnd = int(observation.get("round", 1))
    min_bid = int(observation["auction"]["minRequiredBid"])
    spent_clue, owned_clues, _ = _clue_spent_and_owned(observation)
    title = (observation.get("clueSummary") or {}).get("title", "")

    def score(p: tuple[int, float, int]) -> float:
        return _evaluate_param(p, belief, budget, rnd, is_clue, min_bid, spent_clue, owned_clues, title)

    starts = [
        (30, 0.76, 860),  # Bảo thủ
        (45, 0.84, 820),  # Cân bằng
        (60, 0.90, 780),  # Chủ động
    ]

    global_best = starts[0]
    global_score = score(global_best)
    nodes_expanded = 0
    total_steps = 0

    for init_state in starts:
        cur = init_state
        cur_score = score(cur)
        nodes_expanded += 1

        for _ in range(max_steps):
            nbrs = _neighbors(cur)
            nodes_expanded += len(nbrs)
            if not nbrs:
                break
            best_nbr = max(nbrs, key=score)
            best_nbr_score = score(best_nbr)
            if best_nbr_score <= cur_score:
                break
            cur, cur_score = best_nbr, best_nbr_score
            total_steps += 1

        if cur_score > global_score:
            global_best, global_score = cur, cur_score

    return global_best, global_score, nodes_expanded, total_steps, len(starts), belief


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
            "reason": "Hill Climbing: không đủ xu mua manh mối -> PASS",
        }

    best_param, best_score, nodes, steps, restarts, belief = _steepest_ascent_hill_climbing(observation, is_clue=True)
    clue_cap, _, reserve = best_param
    ms = round((time.perf_counter() - t0) * 1000.0, 3)

    metrics = {
        "nodesExpanded": nodes,
        "steps": steps,
        "restarts": restarts,
        "bestParam": {"clueCap": clue_cap, "reserve": reserve},
        "objectiveScore": round(best_score, 1),
        "estimatedRange": [int(belief["low"]), int(belief["high"])],
        "decisionTimeMs": ms,
        "status": "ACTIVE",
    }

    if bought_clues >= 3 or spent_clue + min_bid > 150 or budget - min_bid < min(reserve, 760):
        metrics["reason"] = f"HC giữ ngân sách kho cuối (đã chi {spent_clue}, sở hữu {owned_clues}) -> PASS"
        return {"type": "PASS"}, metrics

    if min_bid <= clue_cap and min_bid <= budget:
        metrics["reason"] = f"HC(restarts={restarts}, steps={steps}) tối ưu clue_cap={clue_cap} -> BID {min_bid}"
        return {"type": "BID", "amount": min_bid}, metrics

    metrics["reason"] = f"HC(restarts={restarts}, steps={steps}) clue_cap={clue_cap} < {min_bid} -> PASS"
    return {"type": "PASS"}, metrics


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])
    spent_clue, _, bought_clues = _clue_spent_and_owned(observation)

    if min_bid > budget:
        return {"type": "PASS"}, {
            "nodesExpanded": 0,
            "decisionTimeMs": 0.0,
            "status": "ACTIVE",
            "reason": "Hill Climbing: không đủ xu đấu giá Secret Box -> PASS",
        }

    best_param, best_score, nodes, steps, restarts, belief = _steepest_ascent_hill_climbing(observation, is_clue=False)
    box_ratio = best_param[1]
    box_cap = int(belief["est"] * box_ratio)
    # Nếu chưa từng tham gia (0 bid & 0 mua clue), tránh bị phạt -50 xu khi giá còn an toàn
    has_bid = bought_clues > 0 or any(
        b.get("agentId") == observation["agentId"] and b.get("type") == "BID"
        for b in auc.get("bidHistory", [])
    )
    if not has_bid and min_bid <= belief["est"] * 0.85:
        box_cap = max(box_cap, min_bid)

    ms = round((time.perf_counter() - t0) * 1000.0, 3)
    metrics = {
        "nodesExpanded": nodes,
        "steps": steps,
        "restarts": restarts,
        "bestParam": {"boxRatio": box_ratio, "cap": box_cap},
        "objectiveScore": round(best_score, 1),
        "estimatedRange": [int(belief["low"]), int(belief["high"])],
        "decisionTimeMs": ms,
        "status": "ACTIVE",
    }

    if min_bid <= box_cap and min_bid <= budget:
        metrics["reason"] = f"HC(steps={steps}) chọn ratio={box_ratio:.2f} (trần {box_cap}, E[V]~{int(belief['est'])}) -> BID {min_bid}"
        return {"type": "BID", "amount": min_bid}, metrics

    metrics["reason"] = f"HC(steps={steps}) chọn ratio={box_ratio:.2f} (trần {box_cap} < {min_bid}) -> PASS"
    return {"type": "PASS"}, metrics

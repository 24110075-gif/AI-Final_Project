"""
A* (A-Star Search) — Informed Search
Phụ trách: Tân
Ứng dụng: Cân bằng f(n) = g(n) + h(n) giữa chi phí thực tế bỏ ra (g) và chi phí rủi ro /
độ mù mờ còn lại (h) dùng hàng đợi ưu tiên (min-heap) có khử trạng thái tốt hơn (best_g).
Kết hợp ràng buộc manh mối kiểu CSP/Backtracking và kỳ vọng E[V] kiểu Expectimax cho h(n).
"""

from __future__ import annotations

import heapq
import math
import re
import time
from itertools import count
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

ALGO_INFO = {
    "id": "astar",
    "name": "A*",
    "group": "Informed Search",
    "owner": "Tân",
    "description": "Cân bằng f(n) = g(n) + h(n) giữa chi phí đấu giá và độ mù mờ/rủi ro còn lại.",
}

_RARITY_BASE = {r["id"]: r["base_value"] for r in RARITIES}
_RARITY_WEIGHT = {r["id"]: r["weight"] for r in RARITIES}
_RARITY_BY_NAME = {r["name"].lower(): r["id"] for r in RARITIES}
_CAT_MULT = {c["id"]: c["multiplier"] for c in CATEGORIES}
_AVG_MULT = sum(c["multiplier"] for c in CATEGORIES) / len(CATEGORIES)


def _clue_info_gain(title: str, offer_text: str) -> float:
    """Ước lượng mức giảm độ mù mờ (quy đổi xu) của một loại manh mối."""
    text = f"{title} {offer_text}".lower()
    if "±12%" in text or "ước lượng tổng giá trị" in text:
        return 190.0
    if "legendary" in text:
        return 125.0
    if "epic" in text:
        return 95.0
    if "giá trị cao nhất" in text:
        return 90.0
    if "soi 1 vật phẩm" in text:
        return 80.0
    if "rare" in text:
        return 65.0
    return 55.0


def _clue_spent_and_owned(observation: dict[str, Any]) -> tuple[int, int, int]:
    clues = observation.get("myPrivateClues", [])
    spent = sum(int(c.get("paid", 0)) for c in clues)
    bought = sum(1 for c in clues if not c.get("isStarter"))
    return spent, len(clues), bought


def _analyze_box_belief(observation: dict[str, Any]) -> dict[str, Any]:
    """
    Phân tích thông tin công khai và manh mối riêng để thu hẹp khoảng giá [low, high],
    giá kỳ vọng E[V] (Expectimax-style) và độ mù mờ (uncertainty).
    """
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

    # Lọc miền độ hiếm hợp lệ kiểu CSP cho các vật phẩm chưa mở
    rank = {"common": 0, "rare": 1, "epic": 2, "legendary": 3}
    allowed_ids = [r["id"] for r in RARITIES]
    if has_high is False:
        allowed_ids = [r for r in allowed_ids if r in ("common", "rare")]
    if top_rarity in rank:
        allowed_ids = [r for r in allowed_ids if rank[r] <= rank[top_rarity]]
    for r_id, cnt in exact_counts.items():
        if cnt == 0 and r_id in allowed_ids and len(allowed_ids) > 1:
            allowed_ids.remove(r_id)

    w_sum = sum(_RARITY_WEIGHT[r] for r in allowed_ids) or 1
    ev_unknown = sum(_RARITY_BASE[r] * _RARITY_WEIGHT[r] for r in allowed_ids) / w_sum * _AVG_MULT * 1.025

    rem_slots = max(0, item_count - len(known_items))
    known_sum = sum(known_items.values())

    # Tích hợp ràng buộc đếm chính xác (legendary/epic/rare) vào ước lượng phần còn lại
    extra_known = 0.0
    accounted = 0
    for r_id, req in exact_counts.items():
        seen = sum(1 for v in known_rarities.values() if v == r_id)
        missing = min(max(0, req - seen), max(0, rem_slots - accounted))
        if missing > 0:
            extra_known += missing * _RARITY_BASE[r_id] * _AVG_MULT * 1.025
            accounted += missing

    leftover_slots = max(0, rem_slots - accounted)
    leftover_allowed = [r for r in allowed_ids if r not in exact_counts] or allowed_ids
    lw_sum = sum(_RARITY_WEIGHT[r] for r in leftover_allowed) or 1
    ev_leftover = sum(_RARITY_BASE[r] * _RARITY_WEIGHT[r] for r in leftover_allowed) / lw_sum * _AVG_MULT * 1.025

    if exact_counts:
        item_est = known_sum + extra_known + leftover_slots * ev_leftover
    else:
        item_est = known_sum + rem_slots * ev_unknown
        if has_high is True and not any(v in ("epic", "legendary") for v in known_rarities.values()):
            # Đảm bảo phản ánh có ít nhất 1 món cao cấp nếu chưa soi trúng
            item_est = max(item_est, known_sum + max(0, rem_slots - 1) * ev_unknown + _RARITY_BASE["epic"] * _AVG_MULT)

    # Trọng số kết hợp khoảng giá và ước lượng từng món
    mid = (low + high) / 2.0
    if has_range:
        ev = 0.72 * mid + 0.28 * item_est
        uncertainty = max(30.0, high - low)
    elif known_items or exact_counts:
        ev = 0.55 * item_est + 0.45 * mid
        # Độ mù mờ thu hẹp theo số món đã biết và ràng buộc chính xác
        factor = max(0.35, 1.0 - 0.12 * len(known_items) - 0.10 * len(exact_counts))
        uncertainty = max(40.0, (high - low) * factor)
    else:
        ev = mid
        uncertainty = max(50.0, high - low)

    return {
        "low": low,
        "high": high,
        "ev": ev,
        "uncertainty": uncertainty,
        "hasRange": has_range,
        "itemCount": item_count,
        "knownCount": len(known_items),
        "exactCounts": exact_counts,
    }


def _astar_plan_clues(
    available_clues: list[dict[str, Any]],
    start_idx: int,
    min_bid: int,
    budget: int,
    init_unc: float,
    spent_clue: int,
) -> tuple[str, dict[str, Any]]:
    """
    A* trên đồ thị lựa chọn chuỗi manh mối từ start_idx tới hết vòng.
      - State: (clue_idx, unc_bucket)
      - g(n): tổng chi phí ròng (có xét đệm hoàn tiền clue_refund_per_clue)
      - h(n): chi phí rủi ro từ độ mù mờ còn lại (admissible khi alpha <= chi phí rủi ro thật)
      - Goal: clue_idx >= len(available_clues) hoặc uncertainty <= goal_unc
    """
    n_clues = len(available_clues)
    goal_unc = max(110.0, init_unc * 0.52)
    alpha = 0.30  # Hệ số quy đổi 1 xu độ rộng mù mờ sang chi phí rủi ro
    refund_bonus = GAME_CONFIG.get("clue_refund_per_clue", 10)
    reserve_budget = 760  # Giữ ngân sách chủ lực cho Secret Box

    def h_func(unc: float, idx: int) -> float:
        if idx >= n_clues or unc <= goal_unc:
            return 0.0
        return max(0.0, (unc - goal_unc) * alpha)

    def unc_key(unc: float) -> int:
        return int(round(unc / 10.0))

    start_state = (start_idx, unc_key(init_unc))
    counter = count()
    # heap entry: (f, h, tie, g, state, unc_exact, first_action)
    init_h = h_func(init_unc, start_idx)
    open_heap: list[tuple[float, float, int, float, tuple[int, int], float, str | None]] = [
        (init_h, init_h, next(counter), 0.0, start_state, init_unc, None)
    ]
    best_g: dict[tuple[int, int], float] = {start_state: 0.0}
    nodes_expanded = 0

    while open_heap:
        f_val, h_val, _, g_val, state, unc_val, first_act = heapq.heappop(open_heap)
        if g_val > best_g.get(state, math.inf) + 1e-9:
            continue
        nodes_expanded += 1
        idx, _ = state

        if idx >= n_clues or unc_val <= goal_unc:
            return (first_act or "PASS"), {
                "nodesExpanded": nodes_expanded,
                "bestF": round(f_val, 1),
                "gCost": round(g_val, 1),
                "hCost": round(h_val, 1),
                "uncertainty": int(unc_val),
            }

        clue = available_clues[idx]
        gain = _clue_info_gain(clue.get("title", ""), clue.get("offerText", ""))
        cost_buy = min_bid if idx == start_idx else max(15, min_bid - 5)

        # Nhánh 1: PASS (không tốn xu g, nhưng giữ nguyên độ mù mờ)
        nxt_pass = (idx + 1, unc_key(unc_val))
        pass_g = g_val + 0.0
        if pass_g < best_g.get(nxt_pass, math.inf):
            best_g[nxt_pass] = pass_g
            pass_h = h_func(unc_val, idx + 1) + (unc_val - goal_unc) * alpha * (1.0 if idx + 1 >= n_clues else 0.0)
            # Khi PASS hết clue mà vẫn còn mù mờ, cộng chi phí rủi ro cuối
            if idx + 1 >= n_clues:
                pass_g_eff = pass_g + max(0.0, unc_val - goal_unc) * alpha
                pass_h = 0.0
            else:
                pass_g_eff = pass_g
            act_label = first_act if first_act is not None else "PASS"
            heapq.heappush(open_heap, (pass_g_eff + pass_h, pass_h, next(counter), pass_g_eff, nxt_pass, unc_val, act_label))

        # Nhánh 2: BUY (tốn chi phí thực trừ đệm kỳ vọng hoàn tiền, giảm độ mù mờ)
        if budget - g_val - cost_buy >= reserve_budget - 120 and spent_clue + cost_buy <= 230 and cost_buy <= budget:
            new_unc = max(40.0, unc_val - gain)
            # Chi phí hiệu dụng g tính tới khả năng hoàn tiền khi không thắng hộp
            eff_cost = max(0.0, cost_buy - refund_bonus * 0.45)
            # Phạt nhẹ nếu vượt quá mức trần bảo toàn ngân sách
            if budget - cost_buy < reserve_budget:
                eff_cost += (reserve_budget - (budget - cost_buy)) * 0.25
            buy_g = g_val + eff_cost
            nxt_buy = (idx + 1, unc_key(new_unc))
            if buy_g < best_g.get(nxt_buy, math.inf):
                best_g[nxt_buy] = buy_g
                buy_h = h_func(new_unc, idx + 1)
                if idx + 1 >= n_clues:
                    buy_g_eff = buy_g + max(0.0, new_unc - goal_unc) * alpha
                    buy_h = 0.0
                else:
                    buy_g_eff = buy_g
                act_label = first_act if first_act is not None else "BUY"
                heapq.heappush(open_heap, (buy_g_eff + buy_h, buy_h, next(counter), buy_g_eff, nxt_buy, new_unc, act_label))

    return "PASS", {
        "nodesExpanded": nodes_expanded,
        "bestF": round(init_h, 1),
        "gCost": 0.0,
        "hCost": round(init_h, 1),
        "uncertainty": int(init_unc),
    }


def _astar_warehouse_decision(observation: dict[str, Any], belief: dict[str, Any]) -> tuple[str, int, dict[str, Any]]:
    """
    A* trên đồ thị quyết định đấu giá Secret Box.
    So sánh chi phí f(n) = g(n) + h(n) giữa các đường đi tới trạng thái kết thúc
    ("BID", price) và ("PASS", 0):
      - g(BID, p): chi phí trả giá vượt biên dưới an toàn + chi phí clue bị khóa nếu thắng.
      - h(BID, p): rủi ro sai số ước lượng còn lại (Expectimax-style downside).
      - g(PASS): chi phí cơ hội khi bỏ lỡ lợi nhuận kỳ vọng nếu giá vẫn hời.
    """
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    step = max(1, int(auc["minIncrement"]))
    budget = int(observation["myBudget"])
    spent_clue, owned_clues, bought_clues = _clue_spent_and_owned(observation)

    ev = belief["ev"]
    low = belief["low"]
    high = belief["high"]
    unc = belief["uncertainty"]

    # Điểm hòa vốn thực tế nếu thắng (mất khoản hoàn tiền clue khi không thắng)
    refund_if_lose = GAME_CONFIG.get("clue_refund_per_clue", 10) * owned_clues
    risk_discount = min(0.16, (unc / max(1.0, ev)) * 0.22)
    safe_value = ev * (1.0 - risk_discount)
    # Nếu chưa tham gia đấu giá lần nào, tránh bị phạt non_participant_penalty (-50 xu)
    idle_penalty = GAME_CONFIG.get("non_participant_penalty", 50) if (bought_clues == 0 and not auc.get("bidHistory")) else 0

    def eval_bid_cost(price: int) -> tuple[float, float]:
        # g: phần chênh vượt trên ngưỡng lợi nhuận mục tiêu
        target_profit_margin = max(20.0, refund_if_lose * 0.3)
        g_cost = max(0.0, price - (ev - target_profit_margin)) + max(0.0, price - low) * 0.12
        # h: rủi ro hộp rơi vào kịch bản thấp (Expectimax downside)
        downside = max(0.0, price - max(low, ev - unc * 0.35))
        h_cost = downside * 0.45 + (unc * 0.08 if price > safe_value else 0.0)
        return g_cost, h_cost

    def eval_pass_cost() -> tuple[float, float]:
        # g: phạt nếu đứng ngoài không làm gì
        g_cost = float(idle_penalty)
        # h: chi phí cơ hội khi bỏ lỡ hộp giá rẻ hơn giá trị an toàn
        opp_loss = max(0.0, safe_value - min_bid) * 0.90
        return g_cost, opp_loss

    # Chạy A* mở rộng từ START -> (BID, p_k) / (PASS, 0) với bước nhảy giá
    counter = count()
    start = ("START", 0)
    open_heap: list[tuple[float, float, int, float, tuple[str, int], int]] = [
        (0.0, 0.0, next(counter), 0.0, start, 0)
    ]
    best_g: dict[tuple[str, int], float] = {start: 0.0}
    nodes_expanded = 0

    # Đích là bất kỳ quyết định kết thúc nào ở biên tối ưu
    goal_price_limit = min(budget, int(min(high, max(ev * 1.05, min_bid + 2 * step))))

    while open_heap:
        f_val, h_val, _, g_val, state, depth = heapq.heappop(open_heap)
        if g_val > best_g.get(state, math.inf) + 1e-9:
            continue
        nodes_expanded += 1
        tag, price = state

        if tag in ("BID_FINAL", "PASS"):
            return (
                ("BID" if tag == "BID_FINAL" else "PASS"),
                price,
                {
                    "nodesExpanded": nodes_expanded,
                    "bestF": round(f_val, 1),
                    "gCost": round(g_val, 1),
                    "hCost": round(h_val, 1),
                    "estimatedValue": round(ev, 1),
                    "safeValue": round(safe_value, 1),
                    "estimatedRange": [int(low), int(high)],
                },
            )

        if tag == "START":
            # Nhánh PASS
            pg, ph = eval_pass_cost()
            p_state = ("PASS", 0)
            if pg < best_g.get(p_state, math.inf):
                best_g[p_state] = pg
                heapq.heappush(open_heap, (pg + ph, ph, next(counter), pg, p_state, depth + 1))

            # Nhánh BID tại min_bid (khám phá tiếp chuỗi nâng giá tới max 4 bước)
            if min_bid <= budget:
                b_state = ("BID", min_bid)
                bg, bh = eval_bid_cost(min_bid)
                if bg < best_g.get(b_state, math.inf):
                    best_g[b_state] = bg
                    heapq.heappush(open_heap, (bg + bh, bh, next(counter), bg, b_state, depth + 1))
        elif tag == "BID":
            # Chốt phương án BID ở mức giá hiện tại
            bf_state = ("BID_FINAL", price)
            fg, fh = eval_bid_cost(price)
            if fg < best_g.get(bf_state, math.inf):
                best_g[bf_state] = fg
                heapq.heappush(open_heap, (fg + fh, fh, next(counter), fg, bf_state, depth + 1))

            # Hoặc xem xét tiếp bước giá +step trong vùng khả thi (giúp A* mô phỏng áp lực tăng giá)
            nxt_p = price + step
            if depth < 4 and nxt_p <= goal_price_limit and nxt_p <= budget:
                nb_state = ("BID", nxt_p)
                ng, nh = eval_bid_cost(nxt_p)
                if ng < best_g.get(nb_state, math.inf):
                    best_g[nb_state] = ng
                    heapq.heappush(open_heap, (ng + nh, nh, next(counter), ng, nb_state, depth + 1))

    return "PASS", 0, {
        "nodesExpanded": nodes_expanded,
        "bestF": 0.0,
        "gCost": 0.0,
        "hCost": 0.0,
        "estimatedValue": round(ev, 1),
        "safeValue": round(safe_value, 1),
        "estimatedRange": [int(low), int(high)],
    }


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])
    if min_bid > budget:
        return {"type": "PASS"}, {
            "nodesExpanded": 0,
            "decisionTimeMs": 0.0,
            "status": "ACTIVE",
            "reason": "A*: không đủ ngân sách mua manh mối -> PASS",
        }

    belief = _analyze_box_belief(observation)
    spent_clue, _, bought_clues = _clue_spent_and_owned(observation)
    available_clues = observation.get("availableClues") or [observation.get("clueSummary", {})]
    idx = min(int(observation.get("clueIndex", 0)), len(available_clues) - 1)

    choice, stats = _astar_plan_clues(available_clues, idx, min_bid, budget, belief["uncertainty"], spent_clue)
    ms = round((time.perf_counter() - t0) * 1000.0, 3)

    metrics = {
        **stats,
        "decisionTimeMs": ms,
        "status": "ACTIVE",
        "estimatedRange": [int(belief["low"]), int(belief["high"])],
    }

    # Chốt an toàn: tránh chi quá trần hợp lý cho 1 manh mối đơn lẻ
    hard_cap = 85 if bought_clues < 3 else 55
    if choice == "BUY" and min_bid <= hard_cap and spent_clue + min_bid <= 230:
        metrics["reason"] = (
            f"A* chọn BUY (f={stats['bestF']}, g={stats['gCost']}, h={stats['hCost']}, mù mờ~{int(belief['uncertainty'])}) -> BID {min_bid}"
        )
        return {"type": "BID", "amount": min_bid}, metrics

    metrics["reason"] = (
        f"A* chọn PASS (f={stats['bestF']}, g={stats['gCost']}, h={stats['hCost']}, min={min_bid}) -> giữ xu"
    )
    return {"type": "PASS"}, metrics


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    budget = int(observation["myBudget"])
    if min_bid > budget:
        return {"type": "PASS"}, {
            "nodesExpanded": 0,
            "decisionTimeMs": 0.0,
            "status": "ACTIVE",
            "reason": "A*: không đủ ngân sách đấu giá Secret Box -> PASS",
        }

    belief = _analyze_box_belief(observation)
    act, _, stats = _astar_warehouse_decision(observation, belief)
    ms = round((time.perf_counter() - t0) * 1000.0, 3)

    metrics = {
        **stats,
        "decisionTimeMs": ms,
        "status": "ACTIVE",
    }

    # Trong đấu giá tăng dần, luôn trả đúng minRequiredBid để không tự đẩy giá của mình
    if act == "BID" and min_bid <= budget and min_bid <= stats["safeValue"] + 5:
        metrics["reason"] = (
            f"A* chọn BID {min_bid} (f={stats['bestF']}, g={stats['gCost']}, h={stats['hCost']}, E[V]~{int(belief['ev'])})"
        )
        return {"type": "BID", "amount": min_bid}, metrics

    metrics["reason"] = (
        f"A* chọn PASS (min={min_bid} > vùng an toàn {int(stats['safeValue'])}, f={stats['bestF']})"
    )
    return {"type": "PASS"}, metrics

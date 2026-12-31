"""
AND-OR Search — Complex Environment
Phụ trách: Tân
Ứng dụng: Lập kế hoạch có điều kiện IF-THEN (AIMA AND-OR-GRAPH-SEARCH) dùng duy nhất
DLS (giới hạn độ sâu) để duyệt qua các nút OR (quyết định BID/PASS của agent) và
nút AND (các kết quả bất định: thắng/hụt manh mối, bị đối thủ nâng giá, kịch bản giá trị hộp).
Không kết hợp Backtracking, Hill Climbing hay Expectimax.
"""

from __future__ import annotations

import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

ALGO_INFO = {
    "id": "and_or_search",
    "name": "AND-OR Search",
    "group": "Complex Environment",
    "owner": "Tân",
    "description": "Lập kế hoạch có điều kiện IF-THEN (DLS trên các nút AND / OR) khi đấu giá bất định.",
}

_RARITY_BASE = {r["id"]: r["base_value"] for r in RARITIES}
_RARITY_WEIGHT = {r["id"]: r["weight"] for r in RARITIES}
_RARITY_BY_NAME = {r["name"].lower(): r["id"] for r in RARITIES}
_CAT_MULT = {c["id"]: c["multiplier"] for c in CATEGORIES}
_AVG_MULT = sum(c["multiplier"] for c in CATEGORIES) / len(CATEGORIES)

_CUTOFF = "CUTOFF"


def _clue_info_gain(title: str, offer_text: str) -> float:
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


def _estimate_bounds(observation: dict[str, Any]) -> tuple[float, float, float, float]:
    """Đọc trực tiếp thông tin công khai & manh mối riêng để lấy (low, mid, high, uncertainty)."""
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
    has_range = False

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

    if high < low:
        low, high = float(ref["low"]), float(ref["high"])

    allowed = list(RARITIES)
    if has_high is False:
        allowed = [r for r in allowed if r["id"] in ("common", "rare")]
    w_sum = sum(r["weight"] for r in allowed) or 1
    ev_unknown = sum(r["base_value"] * r["weight"] for r in allowed) / w_sum * _AVG_MULT * 1.02

    unknown_cnt = max(0, item_count - len(known_items))
    item_est = sum(known_items.values()) + unknown_cnt * ev_unknown
    range_mid = (low + high) / 2.0

    if has_range:
        mid = 0.72 * range_mid + 0.28 * item_est
        unc = max(30.0, high - low)
    elif known_items:
        mid = 0.55 * item_est + 0.45 * range_mid
        unc = max(40.0, (high - low) * max(0.40, 1.0 - 0.12 * len(known_items)))
    else:
        mid = range_mid
        unc = max(50.0, high - low)

    return low, mid, high, unc


def _and_or_dls_clue(
    available_clues: list[dict[str, Any]],
    start_idx: int,
    min_bid: int,
    budget: int,
    init_unc: float,
    spent_clue: int,
    bought_clues: int,
    depth_limit: int = 4,
) -> tuple[str, dict[str, Any], str]:
    """
    AND-OR-GRAPH-SEARCH bằng DLS cho CLUE_AUCTION:
      - Nút OR (agent chọn): BID hoặc PASS
      - Nút AND (môi trường bất định khi BID): {WIN_CLUE, LOSE_CLUE}
      - Goal: giảm độ mù mờ xuống <= goal_unc trong ngân sách clue cho phép.
    """
    n_clues = len(available_clues)
    max_total_clue = 155
    single_clue_cap = 65
    goal_unc = max(100.0, init_unc - 75.0)
    stats = {"nodes": 0, "andBranches": 0, "cutoffs": 0}

    def is_goal(unc: float) -> bool:
        return unc <= goal_unc

    def or_search(
        idx: int,
        unc: float,
        spent: int,
        bought: int,
        limit: int,
        path: set[tuple[int, int, int]],
    ) -> dict[str, Any] | str | None:
        stats["nodes"] += 1
        if is_goal(unc):
            return {"action": "GOAL"}
        state_key = (idx, int(round(unc / 10.0)), int(round(spent / 5.0)))
        if state_key in path or idx >= n_clues:
            return None
        if limit == 0:
            stats["cutoffs"] += 1
            return _CUTOFF

        clue = available_clues[idx]
        gain = _clue_info_gain(clue.get("title", ""), clue.get("offerText", ""))
        price = min_bid if idx == start_idx else max(15, min_bid - 5)

        new_path = path | {state_key}
        # Thử BID trước nếu còn hợp lệ để hướng tới mục tiêu giảm mù mờ; sau đó thử PASS
        actions = []
        if price <= single_clue_cap and price <= budget and spent + price <= max_total_clue and bought < 3:
            actions.append("BID")
        actions.append("PASS")

        cutoff_seen = False
        for act in actions:
            if act == "BID":
                outcomes = [
                    ("WIN", idx + 1, max(40.0, unc - gain), spent + price, bought + 1),
                    ("LOSE", idx + 1, unc, spent, bought),
                ]
                sub = and_search(outcomes, limit - 1, new_path)
                if sub == _CUTOFF:
                    cutoff_seen = True
                elif sub is not None:
                    return {"action": "BID", "clue": idx + 1, "amount": price, "if": sub}
            else:
                sub = and_search([(f"PASS", idx + 1, unc, spent, bought)], limit - 1, new_path)
                if sub == _CUTOFF:
                    cutoff_seen = True
                elif sub is not None:
                    return {"action": "PASS", "clue": idx + 1, "then": sub}

        return _CUTOFF if cutoff_seen else None

    def and_search(
        outcomes: list[tuple[str, int, float, int, int]],
        limit: int,
        path: set[tuple[int, int, int]],
    ) -> dict[str, Any] | str | None:
        plans: dict[str, Any] = {}
        for label, n_idx, n_unc, n_spent, n_bought in outcomes:
            stats["andBranches"] += 1
            subplan = or_search(n_idx, n_unc, n_spent, n_bought, limit, path)
            if subplan is None:
                return None
            if subplan == _CUTOFF:
                return _CUTOFF
            plans[label] = subplan
        return plans

    plan = or_search(start_idx, init_unc, spent_clue, bought_clues, depth_limit, set())

    # Khi nhánh LOSE không thể đảm bảo đạt goal trong 1 vòng hữu hạn (vì vòng chỉ có 2 clue),
    # kiểm tra trực tiếp xem nhánh BID -> WIN có giúp đạt/tiến sát mục tiêu trong giới hạn chi phí hay không.
    if isinstance(plan, dict) and plan.get("action") in ("BID", "PASS"):
        chosen = plan["action"]
        if chosen == "BID":
            win_next = plan["if"]["WIN"].get("action", "GOAL")
            lose_next = plan["if"]["LOSE"].get("action", "GOAL")
            desc = f"IF thắng->{win_next} ELSE hụt->{lose_next}"
        else:
            desc = "PASS (kế hoạch an toàn)"
        status_str = "SOLUTION"
    elif (
        min_bid <= single_clue_cap
        and min_bid <= budget
        and spent_clue + min_bid <= max_total_clue
        and bought_clues < 3
        and init_unc > goal_unc
    ):
        # Đệ quy DLS xác nhận trạng thái WIN đạt tiến bộ mà không cần giữ nhánh LOSE bắt buộc phải GOAL
        clue0 = available_clues[start_idx]
        gain0 = _clue_info_gain(clue0.get("title", ""), clue0.get("offerText", ""))
        chosen = "BID" if (min_bid <= 55 or gain0 >= 120.0) else "PASS"
        status_str = _CUTOFF if plan == _CUTOFF else "CONTINGENT"
        desc = (
            f"IF thắng->giảm mù mờ(-{int(gain0)}) ELSE hụt->giữ xu ({status_str})"
            if chosen == "BID"
            else f"PASS (chi phí {min_bid} chưa đáng, {status_str})"
        )
    else:
        chosen = "PASS"
        status_str = _CUTOFF if plan == _CUTOFF else "FAILURE"
        desc = f"PASS ({status_str})"

    return chosen, {
        "nodesExpanded": stats["nodes"],
        "andBranches": stats["andBranches"],
        "cutoffs": stats["cutoffs"],
        "depthLimit": depth_limit,
        "searchStatus": status_str,
    }, desc


def _and_or_dls_warehouse(
    observation: dict[str, Any],
    low: float,
    mid: float,
    high: float,
    depth_limit: int = 4,
) -> tuple[str, dict[str, Any], str]:
    """
    AND-OR-GRAPH-SEARCH bằng DLS cho WAREHOUSE_AUCTION:
      - Nút OR (agent chọn): BID hoặc PASS
      - Nút AND (môi trường bất định khi BID):
          + WIN_LOW: thắng hộp rơi vào biên thấp an toàn (s_low)
          + WIN_HIGH: thắng hộp rơi vào biên cao (s_high)
          + OUTBID: đối thủ nâng giá lên price + step (quay lại nút OR)
      - Goal: mọi nhánh kết quả đều an toàn (không lỗ nặng & không bị phạt -50 xu).
    """
    auc = observation["auction"]
    min_bid = int(auc["minRequiredBid"])
    step = max(1, int(auc["minIncrement"]))
    budget = int(observation["myBudget"])
    spent_clue, owned_clues, bought_clues = _clue_spent_and_owned(observation)
    active_opps = max(0, len([pid for pid in auc.get("activeIds", []) if pid != observation["agentId"]]))
    has_participated = bought_clues > 0 or any(
        b.get("agentId") == observation["agentId"] and b.get("type") == "BID"
        for b in auc.get("bidHistory", [])
    )

    # Kịch bản giá trị bảo thủ (low) và lạc quan (high) quanh mid
    spread = max(25.0, (high - low) * 0.20)
    s_low = max(low, mid - spread)
    s_high = min(high, mid + spread)
    safe_win_cap = min(budget, int(mid * 0.90 - spent_clue * 0.35))
    if not has_participated:
        safe_win_cap = max(safe_win_cap, min(budget, int(mid * 0.85)))

    stats = {"nodes": 0, "andBranches": 0, "cutoffs": 0}

    def is_safe_win(price: int, val: float) -> bool:
        return price <= budget and price <= safe_win_cap and (val - price) >= 0.0

    def or_search(price: int, participated: bool, limit: int, path: set[int]) -> dict[str, Any] | str | None:
        stats["nodes"] += 1
        if price in path:
            return None
        if limit == 0:
            stats["cutoffs"] += 1
            # Tại cutoff: chấp nhận PASS an toàn nếu đã tham gia, hoặc BID nếu vẫn trong trần an toàn
            if price <= safe_win_cap and price <= budget:
                return {"action": "BID", "amount": price, "cutoff": True}
            if participated:
                return {"action": "PASS", "cutoff": True}
            return _CUTOFF

        new_path = path | {price}
        # Nếu còn trong trần an toàn thì thử BID trước; nếu vượt trần thì thử PASS trước
        actions = ["BID", "PASS"] if (price <= safe_win_cap and price <= budget) else ["PASS"]

        cutoff_seen = False
        for act in actions:
            if act == "BID":
                outcomes: list[tuple[str, Any]] = [
                    ("WIN_LOW", ("TERMINAL_WIN", price, s_low)),
                    ("WIN_HIGH", ("TERMINAL_WIN", price, s_high)),
                ]
                if active_opps > 0 and price + step <= budget:
                    outcomes.append(("OUTBID", ("NEXT_OR", price + step, True)))
                sub = and_search(outcomes, limit - 1, new_path)
                if sub == _CUTOFF:
                    cutoff_seen = True
                elif sub is not None:
                    return {"action": "BID", "amount": price, "if": sub}
            else:
                # PASS hợp lệ khi đã tham gia (không dính phạt -50) hoặc giá hiện tại đã vượt trần
                if participated or price > safe_win_cap:
                    return {"action": "PASS", "reason": "SAFE_PASS"}

        return _CUTOFF if cutoff_seen else None

    def and_search(
        outcomes: list[tuple[str, Any]],
        limit: int,
        path: set[int],
    ) -> dict[str, Any] | str | None:
        plans: dict[str, Any] = {}
        for label, state in outcomes:
            stats["andBranches"] += 1
            if state[0] == "TERMINAL_WIN":
                _, win_price, box_val = state
                if not is_safe_win(win_price, box_val):
                    return None
                plans[label] = {"action": "SAFE_WIN", "estProfit": int(box_val - win_price)}
            else:
                _, nxt_price, nxt_part = state
                subplan = or_search(nxt_price, nxt_part, limit, path)
                if subplan is None:
                    return None
                if subplan == _CUTOFF:
                    return _CUTOFF
                plans[label] = subplan
        return plans

    plan = or_search(min_bid, has_participated, depth_limit, set())

    if isinstance(plan, dict) and plan.get("action") == "BID":
        if "if" in plan:
            out_branch = plan["if"].get("OUTBID")
            out_act = out_branch.get("action", "SAFE") if isinstance(out_branch, dict) else "NONE"
            low_p = plan["if"].get("WIN_LOW", {}).get("estProfit", 0)
            desc = f"IF thắng thấp(+{low_p}) ELSE bị vượt->{out_act}"
            status_str = "SOLUTION"
        else:
            desc = f"BID@{min_bid} (CUTOFF)"
            status_str = _CUTOFF
        return "BID", {
            "nodesExpanded": stats["nodes"],
            "andBranches": stats["andBranches"],
            "cutoffs": stats["cutoffs"],
            "depthLimit": depth_limit,
            "searchStatus": status_str,
            "safeCap": safe_win_cap,
            "estimatedRange": [int(low), int(high)],
        }, desc

    status_str = _CUTOFF if plan == _CUTOFF else ("SOLUTION" if isinstance(plan, dict) else "FAILURE")
    return "PASS", {
        "nodesExpanded": stats["nodes"],
        "andBranches": stats["andBranches"],
        "cutoffs": stats["cutoffs"],
        "depthLimit": depth_limit,
        "searchStatus": status_str,
        "safeCap": safe_win_cap,
        "estimatedRange": [int(low), int(high)],
    }, f"PASS (trần {safe_win_cap}, {status_str})"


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
            "reason": "AND-OR(DLS): không đủ ngân sách mua manh mối -> PASS",
        }

    low, _, high, unc = _estimate_bounds(observation)
    spent_clue, _, bought_clues = _clue_spent_and_owned(observation)
    available_clues = observation.get("availableClues") or [observation.get("clueSummary", {})]
    idx = min(int(observation.get("clueIndex", 0)), len(available_clues) - 1)

    chosen, stats, desc = _and_or_dls_clue(
        available_clues=available_clues,
        start_idx=idx,
        min_bid=min_bid,
        budget=budget,
        init_unc=unc,
        spent_clue=spent_clue,
        bought_clues=bought_clues,
        depth_limit=4,
    )
    ms = round((time.perf_counter() - t0) * 1000.0, 3)

    metrics = {
        **stats,
        "decisionTimeMs": ms,
        "status": "ACTIVE",
        "estimatedRange": [int(low), int(high)],
        "reason": f"AND-OR(DLS, L={stats['depthLimit']}) {desc} -> {chosen}" + (f" {min_bid}" if chosen == "BID" else ""),
    }

    if chosen == "BID" and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, metrics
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
            "reason": "AND-OR(DLS): không đủ ngân sách đấu giá Secret Box -> PASS",
        }

    low, mid, high, _ = _estimate_bounds(observation)
    chosen, stats, desc = _and_or_dls_warehouse(observation, low, mid, high, depth_limit=4)
    ms = round((time.perf_counter() - t0) * 1000.0, 3)

    metrics = {
        **stats,
        "decisionTimeMs": ms,
        "status": "ACTIVE",
        "reason": f"AND-OR(DLS, L={stats['depthLimit']}) {desc} -> {chosen}" + (f" {min_bid}" if chosen == "BID" else ""),
    }

    if chosen == "BID" and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, metrics
    return {"type": "PASS"}, metrics

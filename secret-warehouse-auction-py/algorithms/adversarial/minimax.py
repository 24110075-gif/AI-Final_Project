"""
Minimax (Paranoid 3-agent) — Adversarial Search
Phụ trách: Thành
Ứng dụng: Coi bản thân là người chơi MAX, 2 đối thủ là phía MIN tìm cách làm lợi thế
tài sản ròng (myWealth - max(opp1Wealth, opp2Wealth)) của mình thấp nhất.
Dùng cây rời rạc nhỏ gọn (PASS / BID tối thiểu) ở depth=3 để chạy nhanh trên UI.
"""

from __future__ import annotations

import math
from core.config import CATEGORIES, RARITIES

ALGO_INFO = {
    "id": "minimax",
    "name": "Minimax",
    "group": "Adversarial Search",
    "owner": "Thành",
    "description": "Minimax đối kháng 3 bên (Paranoid), duyệt đầy đủ không cắt tỉa để đối chiếu với Alpha-Beta.",
}


def _estimate_value(observation: dict, phase: str) -> float:
    if phase == "CLUE_AUCTION":
        title = (observation.get("clueSummary") or {}).get("title", "").lower()
        if "±12%" in title or "ước lượng" in title:
            return 80.0
        if "legendary" in title:
            return 65.0
        if "epic" in title or "giá trị cao nhất" in title:
            return 55.0
        return 45.0

    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    est = (ref["low"] + ref["high"]) / 2.0
    for c in observation.get("myPrivateClues", []):
        if c.get("type") == "value_range" and c.get("meta"):
            est = (c["meta"]["lowBound"] + c["meta"]["highBound"]) / 2.0
    return est


def _utility(me_budget: int, me_won_val: float, opp_budgets: list[int], opp_won_vals: list[float]) -> float:
    my_wealth = me_budget + me_won_val
    max_opp = max(b + v for b, v in zip(opp_budgets, opp_won_vals))
    return my_wealth - max_opp


def _minimax_auction(observation: dict, item_est: float, max_depth: int = 4) -> tuple[str, int, float, int]:
    """
    Cây Minimax đầy đủ (KHÔNG cắt tỉa Alpha-Beta) cho 1 phiên đấu giá:
      - turn_idx = 0: mình (MAX)
      - turn_idx = 1, 2: đối thủ (MIN - Paranoid)
    State gọn: (turn_idx, cur_price, highest_idx, active_mask_tuple, budgets_tuple)
    """
    auc = observation["auction"]
    step = auc["minIncrement"]
    me_id = observation["agentId"]
    opps = observation.get("opponents", [])
    budgets0 = (observation["myBudget"],) + tuple(o["budget"] for o in opps)
    order_ids = [me_id] + [o["id"] for o in opps]
    active0 = tuple(pid in auc["activeIds"] for pid in order_ids)
    highest0 = order_ids.index(auc["highestBidderId"]) if auc["highestBidderId"] in order_ids else -1
    start_price = auc["currentPrice"] if auc["currentPrice"] > 0 else (auc["startingPrice"] - step)

    nodes = 0

    def next_active(turn_idx: int, active_mask: tuple[bool, ...]) -> int:
        n = len(active_mask)
        for d in range(1, n + 1):
            cand = (turn_idx + d) % n
            if active_mask[cand]:
                return cand
        return -1

    def eval_terminal(cur_price: int, highest_idx: int, budgets: tuple[int, ...]) -> float:
        won_vals = [0.0] * len(budgets)
        b_list = list(budgets)
        if highest_idx >= 0:
            b_list[highest_idx] -= cur_price
            won_vals[highest_idx] = item_est
        return _utility(b_list[0], won_vals[0], b_list[1:], won_vals[1:])

    def minimax(turn_idx: int, cur_price: int, highest_idx: int, active_mask: tuple[bool, ...], budgets: tuple[int, ...], depth: int) -> tuple[float, str]:
        nonlocal nodes
        nodes += 1

        active_count = sum(active_mask)
        if depth == 0 or active_count == 0 or (active_count == 1 and highest_idx >= 0 and active_mask[highest_idx]):
            return eval_terminal(cur_price, highest_idx, budgets), "PASS"

        min_req = auc["startingPrice"] if highest_idx < 0 else cur_price + step
        actions = [("PASS", 0)]
        if budgets[turn_idx] >= min_req:
            actions.append(("BID", min_req))

        is_max = turn_idx == 0
        best_val = -math.inf if is_max else math.inf
        best_act = "PASS"

        for act, amt in actions:
            if act == "PASS":
                new_active = list(active_mask)
                new_active[turn_idx] = False
                new_active_t = tuple(new_active)
                if sum(new_active_t) == 1 and highest_idx >= 0 and new_active_t[highest_idx]:
                    val = eval_terminal(cur_price, highest_idx, budgets)
                elif sum(new_active_t) == 0:
                    val = eval_terminal(cur_price, highest_idx, budgets)
                else:
                    nxt = next_active(turn_idx, new_active_t)
                    val, _ = minimax(nxt, cur_price, highest_idx, new_active_t, budgets, depth - 1)
            else:
                nxt = next_active(turn_idx, active_mask)
                val, _ = minimax(nxt, amt, turn_idx, active_mask, budgets, depth - 1)

            if is_max and val > best_val:
                best_val, best_act = val, act
            elif not is_max and val < best_val:
                best_val, best_act = val, act

        return best_val, best_act

    best_score, best_action = minimax(0, start_price, highest0, active0, budgets0, max_depth)
    min_req = auc["minRequiredBid"]
    return best_action, min_req, best_score, nodes


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    item_est = _estimate_value(observation, "CLUE_AUCTION")
    act, min_req, score, nodes = _minimax_auction(observation, item_est, max_depth=4)
    if act == "BID" and min_req <= observation["myBudget"] and min_req <= item_est:
        return {"type": "BID", "amount": min_req}, {
            "nodesExpanded": nodes,
            "reason": f"Minimax(d=4) chọn BID {min_req} (u={score:.0f}, est={int(item_est)})",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": nodes,
        "reason": f"Minimax(d=4) chọn PASS (u={score:.0f}, est={int(item_est)})",
    }


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    item_est = _estimate_value(observation, "WAREHOUSE_AUCTION")
    act, min_req, score, nodes = _minimax_auction(observation, item_est, max_depth=5)
    if act == "BID" and min_req <= observation["myBudget"]:
        return {"type": "BID", "amount": min_req}, {
            "nodesExpanded": nodes,
            "reason": f"Minimax(d=5) chọn BID {min_req} (u={score:.0f}, est~{int(item_est)})",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": nodes,
        "reason": f"Minimax(d=5) chọn PASS (u={score:.0f}, giá {min_req} quá cao)",
    }

"""
Alpha-Beta Pruning (Paranoid 3-agent) — Adversarial Search
Phụ trách: Phước Anh
Ứng dụng: Cải tiến trực tiếp từ cây Minimax 3 bên (Paranoid) bằng cắt tỉa Alpha-Beta,
          cho cùng giá trị tối ưu với Minimax nhưng duyệt ít node hơn nhờ cắt nhánh lỗ.
"""

from __future__ import annotations

import math
import time

ALGO_INFO = {
    "id": "alpha_beta",
    "name": "Alpha-Beta Pruning",
    "group": "Adversarial Search",
    "owner": "Phước Anh",
    "description": "Cắt tỉa Alpha-Beta trên cùng cây Minimax 3 bên (Paranoid), cho kết quả tương đương với ít node hơn.",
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


def _alphabeta_auction(observation: dict, item_est: float, max_depth: int = 4) -> tuple[str, int, float, int, int]:
    """
    Cây Alpha-Beta 3 bên (Paranoid) tương thích hoàn toàn với minimax.py:
      - turn_idx = 0: mình (MAX)
      - turn_idx = 1, 2: đối thủ (MIN - Paranoid)
    Trả về: (best_act, min_req_now, best_val, nodes_explored, nodes_pruned)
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
    pruned = 0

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

    def alphabeta(
        turn_idx: int,
        cur_price: int,
        highest_idx: int,
        active_mask: tuple[bool, ...],
        budgets: tuple[int, ...],
        depth: int,
        alpha: float,
        beta: float,
    ) -> tuple[float, str]:
        nonlocal nodes, pruned
        nodes += 1

        active_count = sum(active_mask)
        if depth == 0 or active_count == 0 or (active_count == 1 and highest_idx >= 0 and active_mask[highest_idx]):
            return eval_terminal(cur_price, highest_idx, budgets), "PASS"

        min_req = auc["startingPrice"] if highest_idx < 0 else cur_price + step
        actions = []
        if budgets[turn_idx] >= min_req:
            actions.append(("BID", min_req))
        actions.append(("PASS", 0))
        if min_req > item_est and len(actions) == 2:
            actions.reverse()  # Move Ordering: try PASS first when price exceeds estimate

        is_max = turn_idx == 0
        best_val = -math.inf if is_max else math.inf
        best_act = "PASS"

        for idx, (act, amt) in enumerate(actions):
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
                    val, _ = alphabeta(nxt, cur_price, highest_idx, new_active_t, budgets, depth - 1, alpha, beta)
            else:
                nxt = next_active(turn_idx, active_mask)
                val, _ = alphabeta(nxt, amt, turn_idx, active_mask, budgets, depth - 1, alpha, beta)

            if is_max:
                if val > best_val:
                    best_val, best_act = val, act
                alpha = max(alpha, best_val)
            else:
                if val < best_val:
                    best_val, best_act = val, act
                beta = min(beta, best_val)

            if beta <= alpha:
                pruned += len(actions) - idx - 1
                break

        return best_val, best_act

    best_val, best_act = alphabeta(0, start_price, highest0, active0, budgets0, max_depth, -math.inf, math.inf)
    min_req_now = auc["minRequiredBid"]
    return best_act, min_req_now, best_val, nodes, pruned


def _decide(observation: dict, phase: str) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    est = _estimate_value(observation, phase)
    depth = 4 if phase == "CLUE_AUCTION" else 5
    act, min_req, val, nodes, pruned = _alphabeta_auction(observation, est, max_depth=depth)
    ms = round((time.perf_counter() - t0) * 1000, 3)

    if act == "BID" and min_req <= observation["myBudget"] and (phase != "CLUE_AUCTION" or min_req <= est):
        return {"type": "BID", "amount": min_req}, {
            "nodesExpanded": nodes,
            "prunedBranches": pruned,
            "decisionTimeMs": ms,
            "status": "ACTIVE",
            "reason": f"Alpha-Beta(d={depth}, u={val:.0f}, cắt={pruned}) → BID {min_req}",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": nodes,
        "prunedBranches": pruned,
        "decisionTimeMs": ms,
        "status": "ACTIVE",
        "reason": f"Alpha-Beta(d={depth}, u={val:.0f}, cắt={pruned}) → PASS",
    }


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    return _decide(observation, "CLUE_AUCTION")


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return _decide(observation, "WAREHOUSE_AUCTION")

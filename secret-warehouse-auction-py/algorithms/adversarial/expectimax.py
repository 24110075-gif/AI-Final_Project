"""
Expectimax — Adversarial Search
Phụ trách: Tân
Ứng dụng: Tính lợi nhuận kỳ vọng E[profit] theo xác suất hộp & phản ứng đối thủ
(MAX node cho mình, CHANCE node cho 2 đối thủ thay vì coi đối thủ là MIN cực đoan
như minimax.py / alpha_beta.py). Áp dụng đúng luật hoàn tiền clue và phạt -50 xu.
"""

from __future__ import annotations

import math
import re
import time
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, RARITIES

ALGO_INFO = {
    "id": "expectimax",
    "name": "Expectimax",
    "group": "Adversarial Search",
    "owner": "Tân",
    "description": "Tính lợi nhuận kỳ vọng E[profit] theo xác suất giá trị hộp & phản ứng đối thủ.",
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


def _estimate_box_value(observation: dict[str, Any]) -> tuple[float, float, float, float]:
    """Trả về (ev, low, high, uncertainty) từ thông tin công khai & manh mối riêng."""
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
        ev = 0.72 * mid + 0.28 * item_est
        unc = max(30.0, high - low)
    elif known_items or exact_counts:
        ev = 0.55 * item_est + 0.45 * mid
        unc = max(40.0, (high - low) * max(0.35, 1.0 - 0.12 * len(known_items) - 0.10 * len(exact_counts)))
    else:
        ev = mid
        unc = max(50.0, high - low)

    return ev, low, high, unc


def _estimate_clue_value(observation: dict[str, Any]) -> float:
    title = ((observation.get("clueSummary") or {}).get("title") or "").lower()
    if "±12%" in title or "ước lượng" in title:
        return 62.0
    if "legendary" in title or "giá trị cao nhất" in title:
        return 50.0
    if "epic" in title or "soi 1 vật phẩm" in title:
        return 42.0
    return 32.0


def _opponent_bid_prob(price: int, opp_est: float, is_clue: bool) -> float:
    """Xác suất 1 đối thủ tiếp tục BID ở mức `price` (dùng cho CHANCE node)."""
    if opp_est <= 0:
        return 0.0
    ratio = price / opp_est
    if is_clue:
        if ratio <= 0.55:
            return 0.78
        if ratio <= 0.85:
            return 0.48
        if ratio <= 1.05:
            return 0.22
        return 0.06
    # WAREHOUSE_AUCTION
    if ratio <= 0.55:
        return 0.88
    if ratio <= 0.75:
        return 0.65
    if ratio <= 0.88:
        return 0.35
    if ratio <= 0.96:
        return 0.15
    return 0.05


def _expectimax_auction(
    observation: dict[str, Any],
    item_est: float,
    opp_est: float,
    uncertainty: float,
    is_clue: bool,
    max_depth: int,
) -> tuple[str, int, float, int, int]:
    """
    Cây Expectimax 3 bên (tương thích cấu trúc minimax.py / alpha_beta.py):
      - turn_idx = 0: mình (MAX node)
      - turn_idx = 1, 2: đối thủ (CHANCE node với xác suất BID/PASS theo mức giá)
    Hàm tiện ích lá dùng đúng luật game: myWealth - max(oppWealth), có xét hoàn tiền & phạt -50 xu.
    """
    auc = observation["auction"]
    step = max(1, int(auc["minIncrement"]))
    me_id = observation["agentId"]
    opps = observation.get("opponents", [])
    budgets0 = (int(observation["myBudget"]),) + tuple(int(o["budget"]) for o in opps)
    order_ids = [me_id] + [o["id"] for o in opps]
    active0 = tuple(pid in auc["activeIds"] for pid in order_ids)
    highest0 = order_ids.index(auc["highestBidderId"]) if auc["highestBidderId"] in order_ids else -1
    start_price = int(auc["currentPrice"]) if auc["currentPrice"] > 0 else (int(auc["startingPrice"]) - step)

    spent_clue, owned_clues, bought_clues = _clue_spent_and_owned(observation)
    refund_per_clue = GAME_CONFIG.get("clue_refund_per_clue", 10)
    idle_pen = GAME_CONFIG.get("non_participant_penalty", 50)
    already_bid_me = bought_clues > 0 or any(
        b.get("agentId") == me_id and b.get("type") == "BID" for b in auc.get("bidHistory", [])
    )

    # Giảm nhẹ giá trị kỳ vọng khi độ mù mờ cao (risk-adjusted utility)
    risk_adj = 0.0 if is_clue else min(item_est * 0.10, uncertainty * 0.12)
    eff_item_val = item_est - risk_adj

    nodes = 0
    chance_nodes = 0

    def next_active(turn_idx: int, active_mask: tuple[bool, ...]) -> int:
        n = len(active_mask)
        for d in range(1, n + 1):
            cand = (turn_idx + d) % n
            if active_mask[cand]:
                return cand
        return -1

    def eval_terminal(
        cur_price: int,
        highest_idx: int,
        budgets: tuple[int, ...],
        active_mask: tuple[bool, ...],
        me_participated: bool,
        is_truncated: bool,
    ) -> float:
        wealths = [float(b) for b in budgets]
        if is_clue:
            if is_truncated:
                # Tránh horizon effect: nếu phiên chưa kết thúc thì chia xác suất theo người còn active
                act_idxs = [i for i, a in enumerate(active_mask) if a]
                if not act_idxs:
                    return wealths[0] - max(wealths[1:]) if len(wealths) > 1 else wealths[0]
                p_each = 1.0 / len(act_idxs)
                est_end = min(max(cur_price, int(eff_item_val * 0.85)), max(budgets[i] for i in act_idxs))
                for i in act_idxs:
                    wealths[i] += p_each * (eff_item_val - est_end)
                return wealths[0] - max(wealths[1:]) if len(wealths) > 1 else wealths[0]
            if highest_idx >= 0:
                wealths[highest_idx] -= cur_price
                wealths[highest_idx] += eff_item_val
            return wealths[0] - max(wealths[1:]) if len(wealths) > 1 else wealths[0]

        # WAREHOUSE_AUCTION: xử lý horizon effect khi depth == 0 mà phiên vẫn còn nhiều người active
        if is_truncated:
            act_idxs = [i for i, a in enumerate(active_mask) if a]
            if not act_idxs:
                return wealths[0] - max(wealths[1:]) if len(wealths) > 1 else wealths[0]
            # Ước lượng giá chốt phiên dựa trên giá hiện tại, ngân sách và giá trị đối thủ ước lượng
            est_end_price = max(cur_price, min(eff_item_val * 0.90, opp_est * 0.88))
            me_can = 0 in act_idxs and budgets[0] >= est_end_price
            opp_active = [i for i in act_idxs if i != 0 and budgets[i] >= est_end_price * 0.85]
            me_win_prob = 0.0
            if me_can:
                # Nếu giá trị ta ước cao hơn đối thủ, khả năng ta chốt được hộp lớn hơn
                if eff_item_val >= est_end_price:
                    me_win_prob = 1.0 / (1.0 + len(opp_active))
                    if eff_item_val > opp_est:
                        me_win_prob = min(0.85, me_win_prob + 0.18)
            lose_me_bonus = (spent_clue + owned_clues * refund_per_clue) if me_participated else -idle_pen
            my_ev_w = wealths[0] + me_win_prob * (eff_item_val - est_end_price) + (1.0 - me_win_prob) * lose_me_bonus
            opp_ev_ws = []
            rem_prob = max(0.0, 1.0 - me_win_prob)
            p_opp = (rem_prob / len(opp_active)) if opp_active else 0.0
            for idx in range(1, len(wealths)):
                approx_opp_clue_spent = max(0, GAME_CONFIG["initial_budget"] - budgets[idx])
                opp_lose_bonus = approx_opp_clue_spent + 4 * refund_per_clue
                pi = p_opp if idx in opp_active else 0.0
                opp_ev_ws.append(wealths[idx] + pi * (eff_item_val - est_end_price) + (1.0 - pi) * opp_lose_bonus)
            return my_ev_w - max(opp_ev_ws) if opp_ev_ws else my_ev_w

        # Kết thúc thật (chỉ còn 1 người hoặc 0 người): áp dụng hoàn tiền / phạt -50 đúng luật
        if highest_idx >= 0:
            wealths[highest_idx] -= cur_price
            wealths[highest_idx] += eff_item_val
            if highest_idx != 0:
                if me_participated:
                    wealths[0] += spent_clue + owned_clues * refund_per_clue
                else:
                    wealths[0] -= idle_pen
            for idx in range(1, len(wealths)):
                if idx != highest_idx:
                    approx_opp_clue_spent = max(0, GAME_CONFIG["initial_budget"] - budgets[idx])
                    wealths[idx] += approx_opp_clue_spent + 4 * refund_per_clue
        return wealths[0] - max(wealths[1:]) if len(wealths) > 1 else wealths[0]

    def expectimax(
        turn_idx: int,
        cur_price: int,
        highest_idx: int,
        active_mask: tuple[bool, ...],
        budgets: tuple[int, ...],
        depth: int,
        me_participated: bool,
    ) -> tuple[float, str]:
        nonlocal nodes, chance_nodes
        nodes += 1

        active_count = sum(active_mask)
        is_ended = active_count == 0 or (active_count == 1 and highest_idx >= 0 and active_mask[highest_idx])
        if is_ended or depth == 0:
            return eval_terminal(cur_price, highest_idx, budgets, active_mask, me_participated, not is_ended), "PASS"

        min_req = int(auc["startingPrice"]) if highest_idx < 0 else cur_price + step
        can_bid = budgets[turn_idx] >= min_req

        if turn_idx == 0:
            # MAX node (mình)
            new_active = list(active_mask)
            new_active[0] = False
            new_active_t = tuple(new_active)
            if sum(new_active_t) == 0 or (sum(new_active_t) == 1 and highest_idx >= 0 and new_active_t[highest_idx]):
                pass_val = eval_terminal(cur_price, highest_idx, budgets, new_active_t, me_participated, False)
            else:
                nxt = next_active(0, new_active_t)
                pass_val, _ = expectimax(nxt, cur_price, highest_idx, new_active_t, budgets, depth - 1, me_participated)

            best_val, best_act = pass_val, "PASS"

            if can_bid:
                nxt = next_active(0, active_mask)
                bid_val, _ = expectimax(nxt, min_req, 0, active_mask, budgets, depth - 1, True)
                if bid_val > best_val:
                    best_val, best_act = bid_val, "BID"

            return best_val, best_act

        # CHANCE node (đối thủ)
        chance_nodes += 1
        new_active = list(active_mask)
        new_active[turn_idx] = False
        new_active_t = tuple(new_active)
        if sum(new_active_t) == 0 or (sum(new_active_t) == 1 and highest_idx >= 0 and new_active_t[highest_idx]):
            pass_val = eval_terminal(cur_price, highest_idx, budgets, new_active_t, me_participated, False)
        else:
            nxt = next_active(turn_idx, new_active_t)
            pass_val, _ = expectimax(nxt, cur_price, highest_idx, new_active_t, budgets, depth - 1, me_participated)

        if not can_bid:
            return pass_val, "PASS"

        p_bid = _opponent_bid_prob(min_req, opp_est, is_clue)
        nxt = next_active(turn_idx, active_mask)
        bid_val, _ = expectimax(nxt, min_req, turn_idx, active_mask, budgets, depth - 1, me_participated)
        exp_val = p_bid * bid_val + (1.0 - p_bid) * pass_val
        return exp_val, ("BID" if p_bid >= 0.5 else "PASS")

    best_score, best_act = expectimax(0, start_price, highest0, active0, budgets0, max_depth, already_bid_me)
    return best_act, int(auc["minRequiredBid"]), best_score, nodes, chance_nodes


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    min_bid = int(observation["auction"]["minRequiredBid"])
    budget = int(observation["myBudget"])
    spent_clue, _, bought_clues = _clue_spent_and_owned(observation)

    if min_bid > budget:
        return {"type": "PASS"}, {
            "nodesExpanded": 0,
            "chanceNodes": 0,
            "decisionTimeMs": 0.0,
            "status": "ACTIVE",
            "reason": "Expectimax: không đủ xu mua manh mối -> PASS",
        }

    clue_val = _estimate_clue_value(observation)
    act, min_req, score, nodes, chance_n = _expectimax_auction(
        observation, clue_val, opp_est=50.0, uncertainty=0.0, is_clue=True, max_depth=4
    )
    ms = round((time.perf_counter() - t0) * 1000.0, 3)
    metrics = {
        "nodesExpanded": nodes,
        "chanceNodes": chance_n,
        "expectedUtility": round(score, 1),
        "decisionTimeMs": ms,
        "status": "ACTIVE",
    }

    if act == "BID" and min_req <= clue_val and spent_clue + min_req <= 155 and bought_clues < 3:
        metrics["reason"] = f"Expectimax(d=4, chance={chance_n}, E[U]={score:+.1f}) -> BID {min_req}"
        return {"type": "BID", "amount": min_req}, metrics

    metrics["reason"] = f"Expectimax(d=4, chance={chance_n}, E[U]={score:+.1f}, min={min_req}) -> PASS"
    return {"type": "PASS"}, metrics


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    min_bid = int(observation["auction"]["minRequiredBid"])
    budget = int(observation["myBudget"])

    if min_bid > budget:
        return {"type": "PASS"}, {
            "nodesExpanded": 0,
            "chanceNodes": 0,
            "decisionTimeMs": 0.0,
            "status": "ACTIVE",
            "reason": "Expectimax: không đủ xu đấu giá Secret Box -> PASS",
        }

    ev, low, high, unc = _estimate_box_value(observation)
    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    opp_est = (float(ref["low"]) + float(ref["high"])) / 2.0

    act, min_req, score, nodes, chance_n = _expectimax_auction(
        observation, ev, opp_est=opp_est, uncertainty=unc, is_clue=False, max_depth=5
    )
    ms = round((time.perf_counter() - t0) * 1000.0, 3)
    metrics = {
        "nodesExpanded": nodes,
        "chanceNodes": chance_n,
        "expectedUtility": round(score, 1),
        "estimatedRange": [int(low), int(high)],
        "decisionTimeMs": ms,
        "status": "ACTIVE",
    }

    if act == "BID" and min_req <= budget and min_req <= ev * 0.94:
        metrics["reason"] = f"Expectimax(d=5, chance={chance_n}, E[U]={score:+.1f}, E[V]~{int(ev)}) -> BID {min_req}"
        return {"type": "BID", "amount": min_req}, metrics

    metrics["reason"] = f"Expectimax(d=5, chance={chance_n}, E[U]={score:+.1f}, giá={min_req}) -> PASS"
    return {"type": "PASS"}, metrics

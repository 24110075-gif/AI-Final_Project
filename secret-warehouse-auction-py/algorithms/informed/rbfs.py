"""
RBFS (Recursive Best-First Search) — Informed Search
Phụ trách: Thành
Bám sát mã giả 24110128_GBFS_AStar_RBFS.ipynb:
  - f(child) = max(g(child) + h(child), parent.f)
  - Gọi đệ quy với min(f_limit, alternative_f) và cập nhật lại best.f khi quay lui.
Ứng dụng: Chọn phương án mua manh mối cân bằng giữa chi phí xu (g) và độ mù mờ giá hộp (h).
"""

from __future__ import annotations

import math

ALGO_INFO = {
    "id": "rbfs",
    "name": "RBFS",
    "group": "Informed Search",
    "owner": "Thành",
    "description": "Recursive Best-First Search tiết kiệm bộ nhớ, cân bằng g (chi phí clue) & h (độ mù mờ).",
}


class _Node:
    def __init__(self, state, parent=None, action=None, cost=0.0, h=0.0, f=0.0, depth=0):
        self.state = state
        self.parent = parent
        self.action = action
        self.cost = cost  # g(n)
        self.h = h        # h(n)
        self.f = f        # f(n)
        self.depth = depth


def _clue_info_gain(title: str, offer_text: str) -> float:
    """Ước lượng mức giảm độ mù mờ (tính bằng xu) của từng loại manh mối."""
    text = f"{title} {offer_text}".lower()
    if "±12%" in text or "ước lượng tổng giá trị" in text:
        return 190.0
    if "legendary" in text:
        return 125.0
    if "epic" in text:
        return 90.0
    if "giá trị cao nhất" in text:
        return 85.0
    if "soi 1 vật phẩm" in text:
        return 75.0
    return 55.0


def _initial_uncertainty(observation: dict) -> float:
    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    width = float(ref["high"] - ref["low"])
    for c in observation.get("myPrivateClues", []):
        if c.get("type") == "value_range" and c.get("meta"):
            width = min(width, float(c["meta"]["highBound"] - c["meta"]["lowBound"]))
        elif c.get("type") in ("legendary_count", "epic_count"):
            width *= 0.85
        elif c.get("type") == "reveal_item":
            width *= 0.90
    return max(30.0, width)


def _rbfs_select_plan(available_clues: list[dict], start_idx: int, min_bid: int, uncertainty: float, budget: int):
    """
    Chạy RBFS đúng mã giả trên cây chọn chuỗi manh mối từ start_idx tới hết vòng.
    State = (clue_idx, remaining_uncertainty_int)
    Goal  = đã quyết định xong hết các clue trong vòng (hoặc uncertainty <= 140).
    """
    step_count = 0
    max_steps = 80
    goal_unc = max(120.0, uncertainty * 0.55)

    def is_goal(state):
        idx, unc = state
        return idx >= len(available_clues) or unc <= goal_unc

    def expand(node):
        idx, unc = node.state
        if idx >= len(available_clues):
            return []
        clue = available_clues[idx]
        gain = _clue_info_gain(clue.get("title", ""), clue.get("offerText", ""))
        cost_buy = min_bid if idx == start_idx else 40

        children = []
        # Nhánh 1: PASS (không tốn xu g, nhưng giữ nguyên độ mù mờ h)
        pass_unc = unc
        pass_g = node.cost
        pass_h = pass_unc * 0.28
        children.append(_Node((idx + 1, pass_unc), node, f"PASS_C{idx + 1}", pass_g, pass_h, depth=node.depth + 1))

        # Nhánh 2: BUY (tốn xu g, giảm độ mù mờ h)
        if cost_buy <= budget - node.cost:
            buy_unc = max(40.0, unc - gain)
            buy_g = node.cost + cost_buy
            buy_h = buy_unc * 0.28
            children.append(_Node((idx + 1, buy_unc), node, f"BUY_C{idx + 1}", buy_g, buy_h, depth=node.depth + 1))
        return children

    def _rbfs(node, f_limit):
        nonlocal step_count
        step_count += 1
        if step_count >= max_steps or is_goal(node.state):
            return node, node.f

        successors = expand(node)
        if not successors:
            return None, math.inf

        for child in successors:
            child.f = max(child.cost + child.h, node.f)

        while True:
            successors.sort(key=lambda n: n.f)
            best = successors[0]
            if best.f > f_limit:
                return None, best.f

            alternative = successors[1].f if len(successors) > 1 else math.inf
            result, best.f = _rbfs(best, min(f_limit, alternative))
            if result is not None:
                return result, best.f

    root = _Node((start_idx, uncertainty), cost=0.0, h=uncertainty * 0.28)
    root.f = root.cost + root.h
    goal_node, _ = _rbfs(root, math.inf)

    first_action = "PASS"
    if goal_node is not None:
        curr = goal_node
        while curr.parent is not None and curr.parent.parent is not None:
            curr = curr.parent
        if curr.action and curr.action.startswith("BUY"):
            first_action = "BUY"
    return first_action, step_count, goal_node.f if goal_node else root.f


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    auc = observation["auction"]
    min_bid = auc["minRequiredBid"]
    budget = observation["myBudget"]
    if min_bid > budget:
        return {"type": "PASS"}, {"nodesExpanded": 0, "reason": "Không đủ xu mua manh mối"}

    unc = _initial_uncertainty(observation)
    clues = observation.get("availableClues") or [observation.get("clueSummary", {})]
    idx = min(observation.get("clueIndex", 0), len(clues) - 1)
    choice, nodes, best_f = _rbfs_select_plan(clues, idx, min_bid, unc, budget)

    if choice == "BUY" and min_bid <= 85:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": nodes,
            "reason": f"RBFS chọn BUY (f={best_f:.1f}, mù mờ ~{int(unc)})",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": nodes,
        "reason": f"RBFS chọn PASS (f={best_f:.1f}, chi phí {min_bid} chưa đáng)",
    }


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    auc = observation["auction"]
    min_bid = auc["minRequiredBid"]
    budget = observation["myBudget"]
    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    low, high = float(ref["low"]), float(ref["high"])
    for c in observation.get("myPrivateClues", []):
        if c.get("type") == "value_range" and c.get("meta"):
            low, high = float(c["meta"]["lowBound"]), float(c["meta"]["highBound"])

    est = (low + high) / 2.0
    unc = max(30.0, high - low)

    # Dùng RBFS đánh giá giữa BID tiếp (g=giá mới, h=rủi ro mù mờ) vs PASS
    root = _Node(("START", unc), cost=0.0, h=unc * 0.2)
    root.f = root.h
    candidates = [
        _Node(("PASS", unc), root, "PASS", cost=0.0, h=max(0.0, est - min_bid) * 0.5),
    ]
    if min_bid <= budget:
        overpay_risk = max(0.0, min_bid - (est - unc * 0.15))
        candidates.append(_Node(("BID", unc * 0.5), root, "BID", cost=overpay_risk, h=unc * 0.08))

    for ch in candidates:
        ch.f = max(ch.cost + ch.h, root.f)
    candidates.sort(key=lambda n: n.f)
    best = candidates[0]

    if best.action == "BID" and min_bid <= budget and min_bid <= est * 0.94:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": len(candidates) + 1,
            "reason": f"RBFS ưu tiên BID (f={best.f:.1f}, est~{int(est)})",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": len(candidates) + 1,
        "reason": f"RBFS dừng (giá {min_bid} > vùng an toàn, f={best.f:.1f})",
    }

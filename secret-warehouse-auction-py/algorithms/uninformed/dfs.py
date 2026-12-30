"""
DFS (Depth-First Search) — Uninformed Search
Phụ trách: Thành
Bám sát mã giả DFS: frontier (Stack LIFO), explored (set), duyệt chuỗi bước nâng giá
để tìm 1 phương án trả giá hợp lệ trong ngân sách mà không dùng heuristic.
"""

from __future__ import annotations

import re
from core.config import GAME_CONFIG

ALGO_INFO = {
    "id": "dfs",
    "name": "DFS",
    "group": "Uninformed Search",
    "owner": "Thành",
    "description": "Duyệt theo chiều sâu (Stack LIFO) chuỗi bước trả giá hợp lệ trong ngân sách.",
}


def _estimate_target_cap(observation: dict, phase: str) -> tuple[int, str]:
    """Ước lượng mức giá mục tiêu đơn giản từ thông tin công khai / value_range (không dùng heuristic nâng cao)."""
    budget = observation["myBudget"]
    if phase == "CLUE_AUCTION":
        # Ưu tiên chi tối đa 55 xu cho manh mối ở vòng sớm, giảm dần nếu sắp hết tiền
        cap = min(budget, 60 if observation["round"] <= 2 else 45)
        return cap, f"DFS đặt mục tiêu <= {cap} xu cho clue"

    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    est = (ref["low"] + ref["high"]) / 2.0
    for c in observation.get("myPrivateClues", []):
        if c.get("type") == "value_range" and c.get("meta"):
            est = (c["meta"]["lowBound"] + c["meta"]["highBound"]) / 2.0

    # Đọc nhanh số lượng món nếu có để không trả lố khi ít món
    item_count = None
    for info in observation.get("publicInfo", []):
        if info.get("key") == "item_count":
            m = re.search(r"\d+", info.get("text", ""))
            if m:
                item_count = int(m.group(0))
    if item_count and item_count <= 5 and not any(c.get("type") == "value_range" for c in observation.get("myPrivateClues", [])):
        est *= 0.9

    cap = min(budget, int(est * 0.88))
    return cap, f"DFS mục tiêu <= {cap} xu (ước ~{int(est)} xu)"


def _dfs_search_bid(min_bid: int, step: int, target_cap: int, budget: int) -> tuple[int | None, int, list[int]]:
    """
    Cài đặt đúng mã giả DFS:
      frontier = Stack() -> list.pop()
      explored = set()
    Trạng thái = mức giá hiện tại.
    Goal = tìm được mức giá hợp lệ <= target_cap (ưu tiên nhánh đi sâu hợp lý tới sát trần an toàn).
    """
    if min_bid > budget or min_bid > target_cap:
        return None, 1, []

    start = min_bid
    # Giới hạn cứng số bước nâng tối đa để tránh stack sâu khi ngân sách lớn
    max_price = min(budget, target_cap)
    goal_price = max_price - ((max_price - start) % step)

    # Mỗi phần tử stack: (price, path)
    frontier = [(start, [start])]
    explored = set()
    nodes_expanded = 0
    best_found = None
    best_path: list[int] = []

    while frontier:
        price, path = frontier.pop()  # Stack LIFO
        if price in explored:
            continue
        explored.add(price)
        nodes_expanded += 1

        if price == goal_price:
            best_found = price
            best_path = path
            break

        # Sinh nút con: nâng +1 bước hoặc nhảy +2 bước (đẩy vào stack để đi sâu)
        next_prices = []
        if price + step <= max_price:
            next_prices.append(price + step)
        if price + 2 * step <= max_price:
            next_prices.append(price + 2 * step)

        for nxt in next_prices:
            if nxt not in explored:
                frontier.append((nxt, path + [nxt]))

        if len(path) >= 12:
            # Giới hạn độ dài nhánh duyệt trong UI
            best_found = price
            best_path = path
            break

    return best_found, nodes_expanded, best_path


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    auc = observation["auction"]
    min_bid = auc["minRequiredBid"]
    step = auc["minIncrement"]
    budget = observation["myBudget"]

    cap, note = _estimate_target_cap(observation, "CLUE_AUCTION")
    target, nodes, path = _dfs_search_bid(min_bid, step, cap, budget)
    if target is None:
        return {"type": "PASS"}, {
            "nodesExpanded": nodes,
            "reason": f"{note} -> giá min {min_bid} vượt mục tiêu, PASS",
        }

    # Thực tế đặt ở mức tối thiểu hợp lệ để không tự đẩy giá của chính mình
    return {"type": "BID", "amount": min_bid}, {
        "nodesExpanded": nodes,
        "reason": f"DFS tìm chuỗi {len(path)} bước tới {target} xu -> BID {min_bid} xu",
    }


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    auc = observation["auction"]
    min_bid = auc["minRequiredBid"]
    step = auc["minIncrement"]
    budget = observation["myBudget"]

    cap, note = _estimate_target_cap(observation, "WAREHOUSE_AUCTION")
    target, nodes, path = _dfs_search_bid(min_bid, step, cap, budget)
    if target is None:
        return {"type": "PASS"}, {
            "nodesExpanded": nodes,
            "reason": f"{note} -> giá min {min_bid} vượt trần, PASS",
        }

    return {"type": "BID", "amount": min_bid}, {
        "nodesExpanded": nodes,
        "reason": f"DFS duyệt {nodes} nút (chuỗi {len(path)} bước tới {target}) -> BID {min_bid} xu",
    }

"""
A* — Informed Search
Phụ trách: Tân
Ứng dụng: Cân bằng f(n) = g(n) + h(n) giữa tiền mua clue và độ mù mờ còn lại.
"""

from core.agent import default_fallback_bid

ALGO_INFO = {
    "id": "astar",
    "name": "A*",
    "group": "Informed Search",
    "owner": "Tân",
    "description": "Cân bằng f(n) = g(n) + h(n) giữa tiền mua clue và độ mù mờ còn lại.",
}


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Tân): Cài đặt A* cho phiên đấu giá manh mối (CLUE_AUCTION).
    Trả về: (action, metrics)
      - action: {"type": "BID", "amount": <int>} hoặc {"type": "PASS"}
      - metrics: dict thống kê để hiển thị lên UI (nodesExpanded, reason, ...)
    """
    action = default_fallback_bid(observation, "CLUE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Tân) — tạm dùng luật mặc định",
    }
    return action, metrics


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Tân): Cài đặt A* cho phiên đấu giá Secret Box (WAREHOUSE_AUCTION).
    """
    action = default_fallback_bid(observation, "WAREHOUSE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Tân) — tạm dùng luật mặc định",
    }
    return action, metrics

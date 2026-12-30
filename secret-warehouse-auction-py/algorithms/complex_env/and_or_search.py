"""
AND-OR Search — Complex Environment
Phụ trách: Tân
Ứng dụng: Lập kế hoạch có điều kiện IF-THEN khi có thể hụt đấu giá clue.
"""

from core.agent import default_fallback_bid

ALGO_INFO = {
    "id": "and_or_search",
    "name": "AND-OR Search",
    "group": "Complex Environment",
    "owner": "Tân",
    "description": "Lập kế hoạch có điều kiện IF-THEN khi có thể hụt đấu giá clue.",
}


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Tân): Cài đặt AND-OR Search cho phiên đấu giá manh mối (CLUE_AUCTION).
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
    TODO (Tân): Cài đặt AND-OR Search cho phiên đấu giá Secret Box (WAREHOUSE_AUCTION).
    """
    action = default_fallback_bid(observation, "WAREHOUSE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Tân) — tạm dùng luật mặc định",
    }
    return action, metrics

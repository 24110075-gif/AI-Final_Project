"""
BFS — Uninformed Search
Phụ trách: Phước Anh
Ứng dụng: Duyệt theo chiều rộng chọn chuỗi mua ít manh mối nhất / ghép hộp cơ bản.
"""

from core.agent import default_fallback_bid

ALGO_INFO = {
    "id": "bfs",
    "name": "BFS",
    "group": "Uninformed Search",
    "owner": "Phước Anh",
    "description": "Duyệt theo chiều rộng chọn chuỗi mua ít manh mối nhất / ghép hộp cơ bản.",
}


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Phước Anh): Cài đặt BFS cho phiên đấu giá manh mối (CLUE_AUCTION).
    Trả về: (action, metrics)
      - action: {"type": "BID", "amount": <int>} hoặc {"type": "PASS"}
      - metrics: dict thống kê để hiển thị lên UI (nodesExpanded, reason, ...)
    """
    action = default_fallback_bid(observation, "CLUE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Phước Anh) — tạm dùng luật mặc định",
    }
    return action, metrics


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Phước Anh): Cài đặt BFS cho phiên đấu giá Secret Box (WAREHOUSE_AUCTION).
    """
    action = default_fallback_bid(observation, "WAREHOUSE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Phước Anh) — tạm dùng luật mặc định",
    }
    return action, metrics

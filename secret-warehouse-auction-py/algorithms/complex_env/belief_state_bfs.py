"""
Belief State BFS — Complex Environment
Phụ trách: Phước Anh
Ứng dụng: Cập nhật tập niềm tin kịch bản hộp theo manh mối và hành vi đối thủ.
"""

from core.agent import default_fallback_bid

ALGO_INFO = {
    "id": "belief_state_bfs",
    "name": "Belief State BFS",
    "group": "Complex Environment",
    "owner": "Phước Anh",
    "description": "Cập nhật tập niềm tin kịch bản hộp theo manh mối và hành vi đối thủ.",
}


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Phước Anh): Cài đặt Belief State BFS cho phiên đấu giá manh mối (CLUE_AUCTION).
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
    TODO (Phước Anh): Cài đặt Belief State BFS cho phiên đấu giá Secret Box (WAREHOUSE_AUCTION).
    """
    action = default_fallback_bid(observation, "WAREHOUSE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Phước Anh) — tạm dùng luật mặc định",
    }
    return action, metrics

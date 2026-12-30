"""
Minimax — Adversarial Search
Phụ trách: Thành
Ứng dụng: Nhìn trước đối kháng 3 bên (Paranoid) để chọn BID hoặc PASS.
"""

from core.agent import default_fallback_bid

ALGO_INFO = {
    "id": "minimax",
    "name": "Minimax",
    "group": "Adversarial Search",
    "owner": "Thành",
    "description": "Nhìn trước đối kháng 3 bên (Paranoid) để chọn BID hoặc PASS.",
}


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Thành): Cài đặt Minimax cho phiên đấu giá manh mối (CLUE_AUCTION).
    Trả về: (action, metrics)
      - action: {"type": "BID", "amount": <int>} hoặc {"type": "PASS"}
      - metrics: dict thống kê để hiển thị lên UI (nodesExpanded, reason, ...)
    """
    action = default_fallback_bid(observation, "CLUE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Thành) — tạm dùng luật mặc định",
    }
    return action, metrics


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Thành): Cài đặt Minimax cho phiên đấu giá Secret Box (WAREHOUSE_AUCTION).
    """
    action = default_fallback_bid(observation, "WAREHOUSE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Thành) — tạm dùng luật mặc định",
    }
    return action, metrics

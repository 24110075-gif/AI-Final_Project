"""
Alpha-Beta Pruning — Adversarial Search
Phụ trách: Phước Anh
Ứng dụng: Cắt tỉa nhánh chắc chắn lỗ trên cùng cây Minimax.
"""

from core.agent import default_fallback_bid

ALGO_INFO = {
    "id": "alpha_beta",
    "name": "Alpha-Beta Pruning",
    "group": "Adversarial Search",
    "owner": "Phước Anh",
    "description": "Cắt tỉa nhánh chắc chắn lỗ trên cùng cây Minimax.",
}


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Phước Anh): Cài đặt Alpha-Beta Pruning cho phiên đấu giá manh mối (CLUE_AUCTION).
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
    TODO (Phước Anh): Cài đặt Alpha-Beta Pruning cho phiên đấu giá Secret Box (WAREHOUSE_AUCTION).
    """
    action = default_fallback_bid(observation, "WAREHOUSE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Phước Anh) — tạm dùng luật mặc định",
    }
    return action, metrics

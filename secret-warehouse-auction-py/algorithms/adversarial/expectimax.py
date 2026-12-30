"""
Expectimax — Adversarial Search
Phụ trách: Tân
Ứng dụng: Tính lợi nhuận kỳ vọng E[profit] theo xác suất hộp & phản ứng đối thủ.
"""

from core.agent import default_fallback_bid

ALGO_INFO = {
    "id": "expectimax",
    "name": "Expectimax",
    "group": "Adversarial Search",
    "owner": "Tân",
    "description": "Tính lợi nhuận kỳ vọng E[profit] theo xác suất hộp & phản ứng đối thủ.",
}


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Tân): Cài đặt Expectimax cho phiên đấu giá manh mối (CLUE_AUCTION).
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
    TODO (Tân): Cài đặt Expectimax cho phiên đấu giá Secret Box (WAREHOUSE_AUCTION).
    """
    action = default_fallback_bid(observation, "WAREHOUSE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Tân) — tạm dùng luật mặc định",
    }
    return action, metrics

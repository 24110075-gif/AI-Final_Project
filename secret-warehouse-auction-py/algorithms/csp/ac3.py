"""
AC-3 — CSP
Phụ trách: Thành
Ứng dụng: Duy trì nhất quán cung để khoanh sát khoảng giá [min, max].
"""

from core.agent import default_fallback_bid

ALGO_INFO = {
    "id": "ac3",
    "name": "AC-3",
    "group": "CSP",
    "owner": "Thành",
    "description": "Duy trì nhất quán cung để khoanh sát khoảng giá [min, max].",
}


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """
    TODO (Thành): Cài đặt AC-3 cho phiên đấu giá manh mối (CLUE_AUCTION).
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
    TODO (Thành): Cài đặt AC-3 cho phiên đấu giá Secret Box (WAREHOUSE_AUCTION).
    """
    action = default_fallback_bid(observation, "WAREHOUSE_AUCTION")
    metrics = {
        "nodesExpanded": 0,
        "status": "TODO",
        "reason": "Khung chờ (Thành) — tạm dùng luật mặc định",
    }
    return action, metrics

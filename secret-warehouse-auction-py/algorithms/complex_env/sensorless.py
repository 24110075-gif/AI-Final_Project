"""
Unobservable / Sensorless Search — Complex Environment
Phụ trách: Thành
Nguyên lý: Bỏ qua hoàn toàn manh mối riêng tư (không có cảm biến quan sát bên trong),
chỉ giữ lại tập belief tiên nghiệm từ luật sinh đồ mặc định & thông tin công khai đầu trận
để đưa ra quyết định an toàn, không bao giờ chi tiền mua clue.
"""

from __future__ import annotations

import re
from core.config import CATEGORIES, RARITIES

ALGO_INFO = {
    "id": "sensorless",
    "name": "Sensorless",
    "group": "Complex Environment",
    "owner": "Thành",
    "description": "Chơi mù không mua/dùng manh mối riêng tư, chỉ dựa vào phân bố tiên nghiệm để giữ an toàn.",
}


def _prior_belief_estimate(observation: dict) -> tuple[float, float, int]:
    """
    Tính giá kỳ vọng & độ lệch an toàn CHỈ TỪ luật game mặc định + thông tin công khai
    (cố ý KHÔNG đọc myPrivateClues để mô phỏng Sensorless Agent).
    """
    item_count = 7.5
    has_high_tier = None
    for f in observation.get("publicInfo", []):
        if f.get("key") == "item_count":
            m = re.search(r"\d+", f.get("text", ""))
            if m:
                item_count = int(m.group(0))
        elif f.get("key") == "high_tier_presence":
            has_high_tier = "KHÔNG" not in f.get("text", "")

    avg_mult = sum(c["multiplier"] for c in CATEGORIES) / len(CATEGORIES)

    # Xây tập niềm tin các phân bố độ hiếm (belief state size = số kịch bản xét)
    valid_rarities = RARITIES if has_high_tier is not False else [r for r in RARITIES if r["id"] in ("common", "rare")]
    w_sum = sum(r["weight"] for r in valid_rarities)
    ev_per_item = sum(r["base_value"] * r["weight"] for r in valid_rarities) / w_sum * avg_mult * 1.02

    # Kịch bản thận trọng (conservative lower bound)
    expected_total = item_count * ev_per_item
    if has_high_tier is True:
        expected_total = max(expected_total, item_count * 70 + 130)

    safe_bid = expected_total * 0.78  # Biên an toàn lớn do không có cảm biến riêng
    belief_scenarios = len(valid_rarities) * 3
    return expected_total, safe_bid, belief_scenarios


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    """Sensorless agent không mua manh mối riêng tư — luôn PASS để bảo toàn 1.000 xu."""
    return {"type": "PASS"}, {
        "nodesExpanded": 1,
        "reason": "Sensorless: bỏ qua manh mối riêng, giữ nguyên 100% tiền mặt",
    }


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    min_bid = observation["auction"]["minRequiredBid"]
    budget = observation["myBudget"]
    expected_total, safe_cap, scenarios = _prior_belief_estimate(observation)

    if min_bid <= safe_cap and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": scenarios,
            "reason": f"Sensorless prior ~{int(expected_total)} xu -> trần an toàn {int(safe_cap)} -> BID",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": scenarios,
        "reason": f"Sensorless trần {int(safe_cap)} < {min_bid} -> PASS tránh mua hớ",
    }

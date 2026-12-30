"""
AC-3 (Arc Consistency 3) — CSP
Phụ trách: Thành
Bám sát mã giả 24110128_AC3_Backtracking.ipynb:
  - RM_INCONSISTENT_VALUES(csp, Xi, Xj)
  - AC3(csp) với hàng đợi deque các cung (Xi, Xj)
Ứng dụng: Biểu diễn mỗi món đồ trong Secret Box là 1 biến X_i có miền là độ hiếm
{common, rare, epic, legendary}, lọc mạnh theo thông tin công khai & manh mối riêng
(reveal_item, high_tier_presence, legendary/epic/rare_count, value_range ±12%)
để khoanh sát khoảng giá [min_val, max_val].
"""

from __future__ import annotations

import re
from collections import deque
from core.config import CATEGORIES, RARITIES

ALGO_INFO = {
    "id": "ac3",
    "name": "AC-3",
    "group": "CSP",
    "owner": "Thành",
    "description": "Duy trì nhất quán cung AC-3 lọc miền độ hiếm từng món để khoanh sát khoảng giá [min, max].",
}

RARITY_IDS = [r["id"] for r in RARITIES]
RARITY_BASE = {r["id"]: r["base_value"] for r in RARITIES}
MIN_MULT = min(c["multiplier"] for c in CATEGORIES)  # 1.0
MAX_MULT = max(c["multiplier"] for c in CATEGORIES)  # 1.35
AVG_MULT = sum(c["multiplier"] for c in CATEGORIES) / len(CATEGORIES)


def _parse_clues(observation: dict) -> dict:
    info = {
        "item_count": 7,
        "has_high_tier": None,
        "revealed_rarities": [],
        "exact_counts": {},  # {"legendary": int, "epic": int, "rare": int}
        "value_range": None,
        "top_rarity": None,
    }
    for f in observation.get("publicInfo", []):
        key = f.get("key")
        text = f.get("text", "")
        if key == "item_count":
            m = re.search(r"\d+", text)
            if m:
                info["item_count"] = max(5, min(10, int(m.group(0))))
        elif key == "high_tier_presence":
            info["has_high_tier"] = "KHÔNG" not in text

    for c in observation.get("myPrivateClues", []):
        ctype = c.get("type")
        meta = c.get("meta") or {}
        if ctype == "reveal_item" and meta.get("rarityId"):
            info["revealed_rarities"].append(meta["rarityId"])
        elif ctype == "value_range" and "lowBound" in meta:
            info["value_range"] = (meta["lowBound"], meta["highBound"])
        elif ctype == "legendary_count" and "legendCount" in meta:
            info["exact_counts"]["legendary"] = meta["legendCount"]
        elif ctype == "epic_count" and "epicCount" in meta:
            info["exact_counts"]["epic"] = meta["epicCount"]
        elif ctype == "rare_count" and "rareCount" in meta:
            info["exact_counts"]["rare"] = meta["rareCount"]
        elif ctype == "top_item_category" and meta.get("rarityId"):
            info["top_rarity"] = meta["rarityId"]

    return info


class WarehouseCSP:
    """Biểu diễn hộp bí mật thành bài toán CSP với các biến X0..X(n-1)."""

    def __init__(self, parsed: dict):
        self.n = parsed["item_count"]
        self.variables = [f"I{i + 1}" for i in range(self.n)]
        self.parsed = parsed
        self.domains = {v: list(RARITY_IDS) for v in self.variables}

        # Áp dụng ràng buộc đơn (unary) trước khi chạy AC-3
        if parsed["has_high_tier"] is False:
            for v in self.variables:
                self.domains[v] = [x for x in self.domains[v] if x not in ("epic", "legendary")]

        for r_name, exact_cnt in parsed["exact_counts"].items():
            if exact_cnt == 0:
                for v in self.variables:
                    self.domains[v] = [x for x in self.domains[v] if x != r_name]

        # Khóa cứng các biến đã bị lật ngửa (reveal_item)
        for idx, rar in enumerate(parsed["revealed_rarities"][: self.n]):
            self.domains[self.variables[idx]] = [rar]

        # Xây danh sách cung nhị phân giữa các biến (ràng buộc đếm tối đa & nhất quán)
        self.neighbors = {v: [u for u in self.variables if u != v] for v in self.variables}
        self.arcs = [(xi, xj) for xi in self.variables for xj in self.neighbors[xi]]

    def satisfies(self, xi: str, x: str, xj: str, y: str) -> bool:
        """Kiểm tra cặp (Xi=x, Xj=y) có vi phạm ràng buộc số lượng độ hiếm hay không."""
        counts = self.parsed["exact_counts"]
        if x == y and x in counts and counts[x] == 1:
            # Nếu hộp chỉ có đúng 1 món cấp x thì hai biến khác nhau không thể cùng là x
            return False
        if x == y and x in counts and counts[x] == 0:
            return False
        # Ràng buộc vật phẩm đắt nhất: không được tồn tại món nào hiếm hơn top_rarity
        top_r = self.parsed["top_rarity"]
        if top_r:
            rank = {"common": 0, "rare": 1, "epic": 2, "legendary": 3}
            if rank[x] > rank[top_r] or rank[y] > rank[top_r]:
                return False
        return True


def _rm_inconsistent_values(csp: WarehouseCSP, xi: str, xj: str) -> tuple[bool, int]:
    removed = False
    deleted_cnt = 0
    for x in list(csp.domains[xi]):
        if not any(csp.satisfies(xi, x, xj, y) for y in csp.domains[xj]):
            csp.domains[xi].remove(x)
            deleted_cnt += 1
            removed = True
    return removed, deleted_cnt


def _run_ac3(csp: WarehouseCSP) -> tuple[bool, int, int, int]:
    before_size = sum(len(d) for d in csp.domains.values())
    queue = deque(csp.arcs)
    steps = 0
    pruned = 0

    while queue:
        xi, xj = queue.popleft()
        steps += 1
        removed, del_cnt = _rm_inconsistent_values(csp, xi, xj)
        if removed:
            pruned += del_cnt
            if not csp.domains[xi]:
                return False, steps, before_size, 0
            for xk in csp.neighbors[xi]:
                if xk != xj and (xk, xi) not in queue:
                    queue.append((xk, xi))

    after_size = sum(len(d) for d in csp.domains.values())
    return True, steps, before_size, after_size


def _estimate_range_from_domains(csp: WarehouseCSP, parsed: dict) -> tuple[int, int, float]:
    """Từ miền độ hiếm sau AC-3, tính biên giá [low, high] và giá kỳ vọng E[V]."""
    weights = {r["id"]: r["weight"] for r in RARITIES}
    lo = 0.0
    hi = 0.0
    ev = 0.0

    for v in csp.variables:
        dom = csp.domains[v]
        if not dom:
            dom = list(RARITY_IDS)
        vals = [RARITY_BASE[r] for r in dom]
        lo += min(vals) * MIN_MULT * 0.90
        hi += max(vals) * MAX_MULT * 1.15
        w_sum = sum(weights[r] for r in dom)
        ev += sum(RARITY_BASE[r] * weights[r] for r in dom) / w_sum * AVG_MULT * 1.02

    # Kết hợp thêm biên công khai & manh mối value_range (±12%)
    if parsed["value_range"]:
        vr_lo, vr_hi = parsed["value_range"]
        lo = max(lo, vr_lo)
        hi = min(hi, vr_hi)
        ev = (lo + hi) / 2.0

    if hi < lo:
        lo, hi = hi, lo
    return int(lo), int(hi), ev


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    parsed = _parse_clues(observation)
    csp = WarehouseCSP(parsed)
    _, steps, before_sz, after_sz = _run_ac3(csp)
    lo, hi, ev = _estimate_range_from_domains(csp, parsed)

    min_bid = observation["auction"]["minRequiredBid"]
    budget = observation["myBudget"]
    clues_owned = len(observation.get("myPrivateClues", []))
    total_clue_spent = 1000 - budget
    title = (observation.get("clueSummary") or {}).get("title", "").lower()

    # Giữ lại ngân sách tối thiểu cho phiên đấu giá Secret Box cuối
    if clues_owned >= 4 or total_clue_spent + min_bid > 220 or budget - min_bid < 760:
        return {"type": "PASS"}, {
            "nodesExpanded": steps,
            "domainReduction": f"{before_sz} -> {after_sz}",
            "estimatedRange": [lo, hi],
            "reason": f"AC-3 đã đủ {clues_owned} clue / bảo toàn xu kho cuối -> PASS",
        }

    # AC-3 trả giá cao hơn cho clue tạo nhiều ràng buộc nhất
    if "±12%" in title or "ước lượng" in title:
        cap = 80
    elif "legendary" in title or "epic" in title or "giá trị cao nhất" in title:
        cap = 65
    elif "soi 1 vật phẩm" in title:
        cap = 55
    else:
        cap = 40

    if min_bid <= cap and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": steps,
            "domainReduction": f"{before_sz} -> {after_sz}",
            "estimatedRange": [lo, hi],
            "reason": f"AC-3 lọc miền {before_sz}->{after_sz}, est~{int(ev)} -> BID {min_bid}",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": steps,
        "domainReduction": f"{before_sz} -> {after_sz}",
        "estimatedRange": [lo, hi],
        "reason": f"AC-3 lọc {before_sz}->{after_sz}, trần clue {cap} < {min_bid} -> PASS",
    }


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    parsed = _parse_clues(observation)
    csp = WarehouseCSP(parsed)
    _, steps, before_sz, after_sz = _run_ac3(csp)
    lo, hi, ev = _estimate_range_from_domains(csp, parsed)

    min_bid = observation["auction"]["minRequiredBid"]
    budget = observation["myBudget"]
    safe_cap = min(int(ev * 0.92), int(hi * 0.85))

    if min_bid <= safe_cap and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": steps,
            "domainReduction": f"{before_sz} -> {after_sz}",
            "estimatedRange": [lo, hi],
            "reason": f"AC-3 [{lo}..{hi}] (miền {before_sz}->{after_sz}) -> BID {min_bid}",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": steps,
        "domainReduction": f"{before_sz} -> {after_sz}",
        "estimatedRange": [lo, hi],
        "reason": f"AC-3 [{lo}..{hi}], giá {min_bid} > trần {safe_cap} -> PASS",
    }

"""
Local Beam Search — Local Search
Phụ trách: Thành
Bám sát mã giả 24110128_HillClimbing_SA.ipynb:
  - Khởi tạo k bộ tham số chiến lược (clue_cap, box_ratio, reserve_budget)
  - Mỗi bước sinh lân cận cho cả k bộ -> chấm điểm hàm value -> giữ top k bộ tốt nhất.
"""

from __future__ import annotations

import random

ALGO_INFO = {
    "id": "local_beam",
    "name": "Local Beam Search",
    "group": "Local Search",
    "owner": "Thành",
    "description": "Giữ song song k bộ tham số chiến lược và cải tiến để chọn mức trả giá tối ưu.",
}


def _estimate_box_value(observation: dict) -> tuple[float, float]:
    """Trả về (ước lượng trung bình, độ rộng sai số)."""
    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    low, high = float(ref["low"]), float(ref["high"])
    for c in observation.get("myPrivateClues", []):
        if c.get("type") == "value_range" and c.get("meta"):
            low, high = float(c["meta"]["lowBound"]), float(c["meta"]["highBound"])
    return (low + high) / 2.0, max(20.0, high - low)


def _neighbors(param: tuple[int, float, int]) -> list[tuple[int, float, int]]:
    clue_cap, box_ratio, reserve = param
    out = []
    for dc in (-15, 0, 15):
        for dr in (-0.06, 0.0, 0.06):
            if dc == 0 and dr == 0:
                continue
            nc = max(25, min(110, clue_cap + dc))
            nr = round(max(0.65, min(1.02, box_ratio + dr)), 2)
            out.append((nc, nr, reserve))
    return out


def _evaluate_param(param: tuple[int, float, int], est_val: float, uncertainty: float, budget: int, round_num: int, is_clue: bool, min_bid: int) -> float:
    """
    Hàm mục tiêu (càng lớn càng tốt):
    Cân bằng lợi nhuận kỳ vọng, chi phí mua thông tin và rủi ro mua hớ khi độ mù mờ cao.
    """
    clue_cap, box_ratio, reserve = param
    if is_clue:
        # Càng mù mờ & còn sớm thì clue_cap cao càng có lợi, nhưng quá cao thì lỗ tiền mua clue
        ideal_cap = 35 + min(55, uncertainty * 0.10) + max(0, (4 - round_num) * 5)
        fit_penalty = abs(clue_cap - ideal_cap) * 0.8
        budget_penalty = max(0, clue_cap * 3 - (budget - reserve)) * 0.25
        return 100.0 - fit_penalty - budget_penalty - max(0, min_bid - clue_cap) * 0.4

    # Phiên đấu giá kho cuối
    risk_discount = min(0.20, uncertainty / max(1.0, est_val * 2.5))
    safe_ratio = 0.94 - risk_discount
    expected_margin = est_val * (1.0 - box_ratio)
    overpay_penalty = max(0.0, (box_ratio - safe_ratio) * est_val * 2.0)
    win_bonus = (box_ratio - 0.65) * est_val * 0.35
    return expected_margin + win_bonus - overpay_penalty


def _local_beam_search(observation: dict, is_clue: bool, k: int = 4, max_steps: int = 6):
    est_val, uncertainty = _estimate_box_value(observation)
    budget = observation["myBudget"]
    rnd = observation.get("round", 1)
    min_bid = observation["auction"]["minRequiredBid"]

    # Khởi tạo có kiểm soát để kết quả tái lập được theo seed/vòng
    seed_states = [
        (40, 0.78, 120),
        (55, 0.85, 100),
        (70, 0.90, 80),
        (85, 0.95, 60),
    ][:k]

    def score(p):
        return _evaluate_param(p, est_val, uncertainty, budget, rnd, is_clue, min_bid)

    states = seed_states
    nodes_expanded = len(states)
    best_param = max(states, key=score)
    best_score = score(best_param)

    for _ in range(max_steps):
        successors = []
        seen = set()
        for s in states:
            for nb in _neighbors(s):
                if nb not in seen:
                    seen.add(nb)
                    successors.append(nb)
        nodes_expanded += len(successors)
        if not successors:
            break

        top_k = sorted(successors, key=score, reverse=True)[:k]
        cand_best = top_k[0]
        cand_score = score(cand_best)
        if cand_score <= best_score:
            break
        best_param, best_score = cand_best, cand_score
        states = top_k

    return best_param, best_score, nodes_expanded, est_val, uncertainty


def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    min_bid = observation["auction"]["minRequiredBid"]
    budget = observation["myBudget"]
    clues_owned = len(observation.get("myPrivateClues", []))
    total_clue_spent = 1000 - budget
    best_param, _, nodes, est_val, unc = _local_beam_search(observation, is_clue=True, k=4)
    clue_cap = best_param[0]

    # Không chi quá 210 xu tổng cộng cho clue để giữ tiền đấu giá Secret Box
    if clues_owned >= 3 or total_clue_spent + min_bid > 210:
        return {"type": "PASS"}, {
            "nodesExpanded": nodes,
            "reason": f"Beam(k=4) giữ ngân sách kho cuối (đã mua {clues_owned} clue) -> PASS",
        }

    if min_bid <= clue_cap and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": nodes,
            "reason": f"Beam(k=4) tối ưu clue_cap={clue_cap} xu (mù mờ {int(unc)}) -> BID {min_bid}",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": nodes,
        "reason": f"Beam(k=4) tối ưu clue_cap={clue_cap} < {min_bid} -> PASS",
    }


def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    min_bid = observation["auction"]["minRequiredBid"]
    budget = observation["myBudget"]
    best_param, _, nodes, est_val, unc = _local_beam_search(observation, is_clue=False, k=4)
    box_cap = int(est_val * best_param[1])

    if min_bid <= box_cap and min_bid <= budget:
        return {"type": "BID", "amount": min_bid}, {
            "nodesExpanded": nodes,
            "reason": f"Beam(k=4) chọn ratio={best_param[1]:.2f} -> trần {box_cap} xu -> BID",
        }
    return {"type": "PASS"}, {
        "nodesExpanded": nodes,
        "reason": f"Beam(k=4) chọn ratio={best_param[1]:.2f} -> trần {box_cap} < {min_bid} -> PASS",
    }

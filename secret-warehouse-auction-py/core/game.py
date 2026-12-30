"""
Toàn bộ lõi game Secret Warehouse Auction (gộp gọn trong 1 file dễ đọc):
- GameState & GAME_PHASES
- EventLog
- WarehouseGenerator (lưới 6x8, 5–10 sản phẩm)
- ClueGenerator (3 thông tin công khai & 3 manh mối/vòng × 4 vòng = 12 manh mối)
- AuctionEngine (đấu giá tăng dần dùng chung cho Clue & Secret Box)
- GameEngine (State Machine điều phối toàn bộ trận đấu)
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from core.config import CATEGORIES, GAME_CONFIG, ITEM_TEMPLATES, RARITIES, RARITY_SHAPES, SeededRandom


class GAME_PHASES:
    IDLE = "IDLE"
    ROUND_SETUP = "ROUND_SETUP"
    PUBLIC_INFORMATION = "PUBLIC_INFORMATION"
    CLUE_AUCTION = "CLUE_AUCTION"
    WAREHOUSE_AUCTION = "WAREHOUSE_AUCTION"
    ROUND_RESULT = "ROUND_RESULT"
    GAME_OVER = "GAME_OVER"


def _round_half_up(x: float) -> int:
    """Làm tròn kiểu JS Math.round (nửa lên)."""
    return math.floor(x + 0.5)


class EventLog:
    """Nhật ký có cấu trúc để hiển thị lên UI và xuất JSON."""

    def __init__(self):
        self.entries: list[dict[str, Any]] = []

    def clear(self):
        self.entries.clear()

    def add(self, round_num: int, phase: str, event_type: str, message: str, data: Any = None):
        entry = {
            "id": len(self.entries) + 1,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "round": round_num,
            "phase": phase,
            "type": event_type,
            "message": message,
            "data": data,
        }
        self.entries.append(entry)
        return entry

    def get_all(self) -> list[dict[str, Any]]:
        return list(self.entries)


class WarehouseGenerator:
    """Sinh kho bí mật (5–10 món) và xếp không chồng lấp lên lưới 6x8."""

    @staticmethod
    def _pick_weighted_rarity(rng: SeededRandom) -> dict[str, Any]:
        total = sum(r["weight"] for r in RARITIES)
        roll = rng.next() * total
        for r in RARITIES:
            roll -= r["weight"]
            if roll <= 0:
                return r
        return RARITIES[0]

    @staticmethod
    def _place_on_grid(grid: list[list[bool]], rows: int, cols: int, w: int, h: int, rng: SeededRandom):
        candidates = []
        for r in range(rows - h + 1):
            for c in range(cols - w + 1):
                fits = True
                for dr in range(h):
                    for dc in range(w):
                        if grid[r + dr][c + dc]:
                            fits = False
                            break
                    if not fits:
                        break
                if fits:
                    candidates.append({"r": r, "c": c})
        if not candidates:
            return None
        chosen = rng.pick(candidates)
        for dr in range(h):
            for dc in range(w):
                grid[chosen["r"] + dr][chosen["c"] + dc] = True
        return chosen

    @classmethod
    def generate(cls, round_number: int, rng: SeededRandom) -> dict[str, Any]:
        rows = GAME_CONFIG["warehouse_grid_rows"]
        cols = GAME_CONFIG["warehouse_grid_cols"]
        grid = [[False] * cols for _ in range(rows)]

        count = rng.randint(GAME_CONFIG["min_items_per_warehouse"], GAME_CONFIG["max_items_per_warehouse"])
        items = []

        for i in range(count):
            category = rng.pick(CATEGORIES)
            rarity = cls._pick_weighted_rarity(rng)
            name = rng.pick(ITEM_TEMPLATES[category["id"]][rarity["id"]])

            variance = 0.9 + rng.next() * 0.25
            value = _round_half_up((rarity["base_value"] * category["multiplier"] * variance) / 5.0) * 5

            shape = dict(RARITY_SHAPES.get(rarity["id"], {"w": 1, "h": 1}))
            pos = cls._place_on_grid(grid, rows, cols, shape["w"], shape["h"], rng)
            if pos is None:
                shape = {"w": 1, "h": 1}
                pos = cls._place_on_grid(grid, rows, cols, 1, 1, rng)
            if pos is None:
                break

            items.append({
                "id": f"R{round_number}-I{i + 1}",
                "name": name,
                "categoryId": category["id"],
                "categoryName": category["name"],
                "categoryIcon": category["icon"],
                "rarityId": rarity["id"],
                "rarityName": rarity["name"],
                "rarityColor": rarity["color"],
                "value": value,
                "row": pos["r"],
                "col": pos["c"],
                "w": shape["w"],
                "h": shape["h"],
            })

        total_value = sum(item["value"] for item in items)
        ref_low = max(80, math.floor((total_value * 0.6) / 10.0) * 10)
        ref_high = math.ceil((total_value * 1.45) / 10.0) * 10

        return {
            "round": round_number,
            "rows": rows,
            "cols": cols,
            "items": items,
            "itemCount": len(items),
            "totalValue": total_value,
            "refRange": {"low": ref_low, "high": ref_high},
        }


class ClueGenerator:
    """Sinh 3 thông tin công khai đầu trận & 3 manh mối riêng tư chính xác mỗi vòng."""

    @staticmethod
    def generate_public_info(warehouse: dict[str, Any], rng: SeededRandom) -> list[dict[str, Any]]:
        items = warehouse["items"]
        facts = [
            {
                "key": "item_count",
                "label": "Số lượng sản phẩm",
                "text": f"Secret Box chứa chính xác {len(items)} sản phẩm.",
            }
        ]

        has_high_tier = any(i["rarityId"] in ("epic", "legendary") for i in items)
        facts.append({
            "key": "high_tier_presence",
            "label": "Hàng cao cấp",
            "text": (
                "Secret Box có ít nhất 1 sản phẩm cấp Epic hoặc Legendary."
                if has_high_tier
                else "Secret Box KHÔNG có sản phẩm cấp Epic hoặc Legendary."
            ),
        })

        counts_by_cat = {c["id"]: 0 for c in CATEGORIES}
        for item in items:
            counts_by_cat[item["categoryId"]] += 1

        sorted_cats = sorted(counts_by_cat.items(), key=lambda kv: kv[1], reverse=True)
        top_cat = next(c for c in CATEGORIES if c["id"] == sorted_cats[0][0])

        if rng.next() < 0.55:
            facts.append({
                "key": "dominant_category",
                "label": "Nhóm chiếm ưu thế",
                "text": f"Nhóm nhiều nhất: {top_cat['icon']} {top_cat['name']} ({sorted_cats[0][1]} món).",
            })
        else:
            present_cats = [c for c in CATEGORIES if counts_by_cat[c["id"]] > 0]
            chosen = rng.pick(present_cats)
            cat_items = [i for i in items if i["categoryId"] == chosen["id"]]
            avg = _round_half_up(sum(i["value"] for i in cat_items) / len(cat_items))
            facts.append({
                "key": "category_avg",
                "label": "Giá TB theo nhóm",
                "text": f"Giá TB nhóm {chosen['icon']} {chosen['name']}: ~{avg} xu.",
            })

        return facts

    @staticmethod
    def generate_private_clues(
        warehouse: dict[str, Any],
        rng: SeededRandom,
        round_number: int = 1,
        revealed_item_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        revealed_item_ids = revealed_item_ids or set()
        items = warehouse["items"]
        total = warehouse["totalValue"]

        unrevealed = rng.shuffle([i for i in items if i["id"] not in revealed_item_ids])
        pool_items = unrevealed if len(unrevealed) >= 2 else rng.shuffle(items)
        reveal_a = pool_items[0]
        reveal_b = pool_items[1] if len(pool_items) > 1 else pool_items[0]

        legend_count = sum(1 for i in items if i["rarityId"] == "legendary")
        epic_count = sum(1 for i in items if i["rarityId"] == "epic")
        rare_count = sum(1 for i in items if i["rarityId"] == "rare")
        most_expensive = sorted(items, key=lambda i: i["value"], reverse=True)[0]
        cat = CATEGORIES[(round_number - 1) % len(CATEGORIES)]
        cat_count = sum(1 for i in items if i["categoryId"] == cat["id"])

        low_bound = max(50, math.floor((total * 0.88) / 10.0) * 10)
        high_bound = math.ceil((total * 1.12) / 10.0) * 10

        slot1 = {
            "type": "reveal_item",
            "title": "Soi 1 vật phẩm (Phẩm chất & Loại)",
            "offerText": "Hiển thị ngẫu nhiên phẩm chất và phân loại của 1 vật phẩm.",
            "text": (
                f"Vật phẩm tại ô ({reveal_a['row'] + 1},{reveal_a['col'] + 1}): "
                f"{reveal_a['categoryIcon']} {reveal_a['categoryName']} — Phẩm chất {reveal_a['rarityName']}."
            ),
            "meta": {
                "revealedItemId": reveal_a["id"],
                "row": reveal_a["row"],
                "col": reveal_a["col"],
                "w": reveal_a["w"],
                "h": reveal_a["h"],
                "rarityId": reveal_a["rarityId"],
                "rarityName": reveal_a["rarityName"],
                "rarityColor": reveal_a["rarityColor"],
                "categoryId": reveal_a["categoryId"],
                "categoryIcon": reveal_a["categoryIcon"],
            },
        }

        slot2_options = [
            {
                "type": "reveal_item",
                "title": "Soi 1 vật phẩm (Vị trí & Phẩm chất)",
                "offerText": "Hiển thị ngẫu nhiên vị trí, phẩm chất và phân loại của 1 vật phẩm.",
                "text": (
                    f"Vật phẩm tại ô ({reveal_b['row'] + 1},{reveal_b['col'] + 1}): "
                    f"{reveal_b['categoryIcon']} {reveal_b['categoryName']} — Phẩm chất {reveal_b['rarityName']}."
                ),
                "meta": {
                    "revealedItemId": reveal_b["id"],
                    "row": reveal_b["row"],
                    "col": reveal_b["col"],
                    "w": reveal_b["w"],
                    "h": reveal_b["h"],
                    "rarityId": reveal_b["rarityId"],
                    "rarityName": reveal_b["rarityName"],
                    "rarityColor": reveal_b["rarityColor"],
                    "categoryId": reveal_b["categoryId"],
                    "categoryIcon": reveal_b["categoryIcon"],
                },
            },
            {
                "type": "value_range",
                "title": "Ước lượng tổng giá trị (±12%)",
                "offerText": "Khoảng giá trị thực tế chính xác (±12%) của Secret Box.",
                "text": f"Tổng giá trị thực tế của Secret Box nằm trong khoảng {low_bound} – {high_bound} xu.",
                "meta": {"lowBound": low_bound, "highBound": high_bound},
            },
        ]

        slot3_options = [
            {
                "type": "legendary_count",
                "title": "Tổng số lượng cấp Legendary",
                "offerText": "Tổng số lượng tất cả vật phẩm cấp Legendary là ?.",
                "text": f"Secret Box có chính xác {legend_count} sản phẩm cấp Legendary.",
                "meta": {"legendCount": legend_count},
            },
            {
                "type": "epic_count",
                "title": "Tổng số lượng cấp Epic",
                "offerText": "Tổng số lượng tất cả vật phẩm cấp Epic là ?.",
                "text": f"Secret Box có chính xác {epic_count} sản phẩm cấp Epic.",
                "meta": {"epicCount": epic_count},
            },
            {
                "type": "rare_count",
                "title": "Tổng số lượng cấp Rare",
                "offerText": "Tổng số lượng tất cả vật phẩm cấp Rare là ?.",
                "text": f"Secret Box có chính xác {rare_count} sản phẩm cấp Rare.",
                "meta": {"rareCount": rare_count},
            },
            {
                "type": "category_count",
                "title": f"Số lượng nhóm {cat['name']}",
                "offerText": f"Tổng số lượng vật phẩm thuộc nhóm {cat['name']} là ?.",
                "text": f"Có đúng {cat_count} sản phẩm thuộc nhóm {cat['icon']} {cat['name']}.",
                "meta": {"categoryId": cat["id"], "count": cat_count},
            },
            {
                "type": "top_item_category",
                "title": "Vật phẩm giá trị cao nhất",
                "offerText": "Tiết lộ nhóm và phẩm chất của vật phẩm giá trị cao nhất.",
                "text": f"Sản phẩm giá trị nhất: {most_expensive['categoryIcon']} {most_expensive['categoryName']} ({most_expensive['rarityName']}).",
                "meta": {"categoryId": most_expensive["categoryId"], "rarityId": most_expensive["rarityId"]},
            },
        ]

        picked = [
            slot1,
            slot2_options[round_number % 2],
        ]

        return [
            {
                "id": f"R{round_number}-C{idx + 1}",
                "round": round_number,
                "slotNumber": idx + 1,
                **c,
            }
            for idx, c in enumerate(picked)
        ]

    @staticmethod
    def generate_starter_clues_for_players(
        warehouse: dict[str, Any],
        rng: SeededRandom,
        round_number: int,
        players: list[dict[str, Any]],
        revealed_item_ids: set[str] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Phát cho mỗi người chơi 1 manh mối đầu vòng KHÁC NHAU (paid=0, isStarter=True)."""
        revealed_item_ids = revealed_item_ids or set()
        items = warehouse["items"]
        total = warehouse["totalValue"]

        unrevealed = rng.shuffle([i for i in items if i["id"] not in revealed_item_ids])
        pool_items = unrevealed if len(unrevealed) >= len(players) else rng.shuffle(items)

        legend_count = sum(1 for i in items if i["rarityId"] == "legendary")
        epic_count = sum(1 for i in items if i["rarityId"] == "epic")
        rare_count = sum(1 for i in items if i["rarityId"] == "rare")
        cat = CATEGORIES[(round_number - 1) % len(CATEGORIES)]
        cat_count = sum(1 for i in items if i["categoryId"] == cat["id"])
        low_b = max(50, math.floor((total * 0.85) / 10.0) * 10)
        high_b = math.ceil((total * 1.15) / 10.0) * 10

        item_a = pool_items[0]
        item_b = pool_items[1] if len(pool_items) > 1 else pool_items[0]

        distinct_pool = [
            {
                "type": "reveal_item",
                "title": "Manh mối đầu vòng (Soi vật phẩm)",
                "offerText": "Thông tin riêng đầu vòng.",
                "text": (
                    f"[Đầu vòng {round_number}] Ô ({item_a['row'] + 1},{item_a['col'] + 1}): "
                    f"{item_a['categoryIcon']} {item_a['categoryName']} — {item_a['rarityName']}."
                ),
                "meta": {
                    "revealedItemId": item_a["id"],
                    "row": item_a["row"],
                    "col": item_a["col"],
                    "w": item_a["w"],
                    "h": item_a["h"],
                    "rarityId": item_a["rarityId"],
                    "rarityName": item_a["rarityName"],
                    "rarityColor": item_a["rarityColor"],
                    "categoryId": item_a["categoryId"],
                    "categoryIcon": item_a["categoryIcon"],
                },
            },
            {
                "type": "category_count",
                "title": f"Manh mối đầu vòng (Nhóm {cat['name']})",
                "offerText": "Thông tin riêng đầu vòng.",
                "text": f"[Đầu vòng {round_number}] Có đúng {cat_count} món thuộc nhóm {cat['icon']} {cat['name']}.",
                "meta": {"categoryId": cat["id"], "count": cat_count},
            },
            {
                "type": "value_range" if round_number % 2 == 1 else "epic_count",
                "title": "Manh mối đầu vòng (Giá trị / Phẩm chất)",
                "offerText": "Thông tin riêng đầu vòng.",
                "text": (
                    f"[Đầu vòng {round_number}] Tổng giá trị ước tính: {low_b} – {high_b} xu."
                    if round_number % 2 == 1
                    else f"[Đầu vòng {round_number}] Có chính xác {epic_count} món Epic và {legend_count} món Legendary (Rare: {rare_count})."
                ),
                "meta": (
                    {"lowBound": low_b, "highBound": high_b}
                    if round_number % 2 == 1
                    else {"epicCount": epic_count, "legendCount": legend_count, "rareCount": rare_count}
                ),
            },
        ]

        # Rotate order each round so players receive different types across rounds
        shift = (round_number - 1) % len(distinct_pool)
        rotated = distinct_pool[shift:] + distinct_pool[:shift]
        result = {}
        for idx, p in enumerate(players):
            clue = rotated[idx % len(rotated)]
            result[p["id"]] = {
                "id": f"R{round_number}-S{idx + 1}",
                "round": round_number,
                "slotNumber": 0,
                "paid": 0,
                "isStarter": True,
                **clue,
            }
        return result


class AuctionEngine:
    """Engine đấu giá tăng giá dùng chung cho phiên Clue & phiên Secret Box."""

    @classmethod
    def create_auction(
        cls,
        kind: str,
        item_id: str,
        item_label: str,
        starting_price: int,
        min_increment: int,
        players: list[dict[str, Any]],
        turn_offset: int = 0,
    ) -> dict[str, Any]:
        active_ids = []
        passed_ids = []
        for p in players:
            if p["budget"] >= starting_price:
                active_ids.append(p["id"])
            else:
                passed_ids.append(p["id"])

        ordered_players = [p["id"] for p in players]
        auction = {
            "kind": kind,
            "itemId": item_id,
            "itemLabel": item_label,
            "startingPrice": starting_price,
            "minIncrement": min_increment,
            "currentPrice": 0,
            "highestBidderId": None,
            "activeIds": active_ids,
            "passedIds": passed_ids,
            "turnOrder": ordered_players,
            "turnPointer": turn_offset % len(ordered_players),
            "bidHistory": [],
            "status": "IN_PROGRESS",
            "winnerId": None,
            "finalPrice": 0,
        }

        if not auction["activeIds"]:
            auction["status"] = "UNSOLD"
            return auction

        cls._advance_to_next_active(auction)
        return auction

    @staticmethod
    def get_current_bidder_id(auction: dict[str, Any] | None) -> str | None:
        if not auction or auction["status"] != "IN_PROGRESS":
            return None
        return auction["turnOrder"][auction["turnPointer"]]

    @staticmethod
    def get_min_required_bid(auction: dict[str, Any]) -> int:
        if auction["highestBidderId"] is None:
            return auction["startingPrice"]
        return auction["currentPrice"] + auction["minIncrement"]

    @classmethod
    def validate_action(cls, auction: dict[str, Any], agent_id: str, action: Any, agent_budget: int) -> dict[str, Any]:
        if auction["status"] != "IN_PROGRESS":
            return {"valid": False, "reason": "Phiên đấu giá đã kết thúc."}
        if cls.get_current_bidder_id(auction) != agent_id:
            return {"valid": False, "reason": "Chưa tới lượt của agent."}
        if not isinstance(action, dict):
            return {"valid": False, "reason": "Action không hợp lệ (không phải dict)."}
        act_type = action.get("type")
        if act_type == "PASS":
            return {"valid": True, "normalized": {"type": "PASS"}}
        if act_type == "BID":
            amount = action.get("amount")
            if isinstance(amount, bool) or not isinstance(amount, int):
                return {"valid": False, "reason": "Số tiền BID phải là số nguyên."}
            min_bid = cls.get_min_required_bid(auction)
            if amount < min_bid:
                return {"valid": False, "reason": f"Giá {amount} thấp hơn mức tối thiểu {min_bid}."}
            if amount > agent_budget:
                return {"valid": False, "reason": f"Giá {amount} vượt quá ngân sách {agent_budget}."}
            return {"valid": True, "normalized": {"type": "BID", "amount": amount}}
        return {"valid": False, "reason": f"Loại action không hợp lệ: {act_type}"}

    @classmethod
    def apply_action(cls, auction: dict[str, Any], agent_id: str, action: Any, agent_budget: int) -> dict[str, Any]:
        check = cls.validate_action(auction, agent_id, action, agent_budget)
        effective = check["normalized"] if check["valid"] else {"type": "PASS"}

        if effective["type"] == "BID":
            auction["currentPrice"] = effective["amount"]
            auction["highestBidderId"] = agent_id
            auction["bidHistory"].append({"agentId": agent_id, "type": "BID", "amount": effective["amount"]})
            cls._check_win_or_advance(auction)
        else:
            auction["activeIds"] = [pid for pid in auction["activeIds"] if pid != agent_id]
            if agent_id not in auction["passedIds"]:
                auction["passedIds"].append(agent_id)
            auction["bidHistory"].append({"agentId": agent_id, "type": "PASS", "amount": 0})
            cls._check_win_or_advance(auction)

        return {
            "wasValid": check["valid"],
            "invalidReason": check.get("reason"),
            "effectiveAction": effective,
        }

    @classmethod
    def eliminate_unaffordable(cls, auction: dict[str, Any], budgets_by_id: dict[str, int]):
        if auction["status"] != "IN_PROGRESS":
            return
        min_req = cls.get_min_required_bid(auction)
        current_bidder = cls.get_current_bidder_id(auction)
        still_active = []
        removed_any = False
        for pid in auction["activeIds"]:
            if pid == auction["highestBidderId"] or budgets_by_id.get(pid, 0) >= min_req:
                still_active.append(pid)
            else:
                removed_any = True
                if pid not in auction["passedIds"]:
                    auction["passedIds"].append(pid)
        auction["activeIds"] = still_active
        if removed_any or (current_bidder not in still_active):
            cls._check_win_or_advance(auction)

    @classmethod
    def _check_win_or_advance(cls, auction: dict[str, Any]):
        if len(auction["activeIds"]) == 1 and auction["highestBidderId"] == auction["activeIds"][0]:
            auction["status"] = "SOLD"
            auction["winnerId"] = auction["highestBidderId"]
            auction["finalPrice"] = auction["currentPrice"]
            return

        if len(auction["activeIds"]) == 0:
            if auction["highestBidderId"] is not None:
                auction["status"] = "SOLD"
                auction["winnerId"] = auction["highestBidderId"]
                auction["finalPrice"] = auction["currentPrice"]
            else:
                auction["status"] = "UNSOLD"
            return

        cls._advance_to_next_active(auction)

    @staticmethod
    def _advance_to_next_active(auction: dict[str, Any]):
        n = len(auction["turnOrder"])
        for step in range(1, n + 1):
            idx = (auction["turnPointer"] + step) % n
            candidate = auction["turnOrder"][idx]
            if candidate in auction["activeIds"]:
                auction["turnPointer"] = idx
                return


class GameState:
    """Lưu trạng thái toàn bộ trận đấu (1 Secret Box, 4 vòng Clue, 1 phiên đấu giá cuối)."""

    def __init__(self, agent_meta_list: list[dict[str, Any]], seed: int = None):
        self.seed = GAME_CONFIG["default_seed"] if seed is None else seed
        self.phase = GAME_PHASES.IDLE
        self.current_round = 0
        self.total_rounds = GAME_CONFIG["total_rounds"]

        self.players = [
            {
                "id": meta["id"],
                "name": meta["name"],
                "algorithmId": meta.get("algorithmId", "random"),
                "roleLabel": meta.get("roleLabel", "AI Agent"),
                "color": meta["color"],
                "budget": GAME_CONFIG["initial_budget"],
                "totalWarehouseValue": 0,
                "totalClueSpent": 0,
                "totalWarehouseSpent": 0,
                "totalRefundReceived": 0,
                "nonParticipantPenalty": 0,
                "bidsPlaced": 0,
                "wonWarehouses": [],
                "privateCluesByRound": {},
                "lastMetrics": None,
            }
            for meta in agent_meta_list
        ]

        self.secret_warehouse: dict[str, Any] | None = None
        self.public_ref_range: dict[str, int] | None = None
        self.public_info: list[dict[str, Any]] = []
        self.offered_reveal_ids: set[str] = set()
        self.round_clues: list[dict[str, Any]] = []
        self.current_clue_index = -1
        self.current_auction: dict[str, Any] | None = None
        self.clue_results_this_round: list[dict[str, Any]] = []
        self.round_history: list[dict[str, Any]] = []
        self.standings: list[dict[str, Any]] = []
        self.decision_trace: list[dict[str, Any]] = []
        self.auction_summaries: list[dict[str, Any]] = []

    def get_player(self, player_id: str) -> dict[str, Any] | None:
        return next((p for p in self.players if p["id"] == player_id), None)

    def get_budgets_map(self) -> dict[str, int]:
        return {p["id"]: p["budget"] for p in self.players}

    def compute_standings(self) -> list[dict[str, Any]]:
        standings = [
            {
                "id": p["id"],
                "name": p["name"],
                "algorithmId": p["algorithmId"],
                "roleLabel": p["roleLabel"],
                "color": p["color"],
                "budget": p["budget"],
                "totalWarehouseValue": p["totalWarehouseValue"],
                "totalWealth": p["budget"] + p["totalWarehouseValue"],
                "warehousesWon": len(p["wonWarehouses"]),
                "netProfit": (
                    p["totalWarehouseValue"]
                    - p["totalWarehouseSpent"]
                    - p["totalClueSpent"]
                    + p["totalRefundReceived"]
                    - p["nonParticipantPenalty"]
                ),
            }
            for p in self.players
        ]
        standings.sort(key=lambda s: (s["totalWealth"], s["budget"]), reverse=True)
        self.standings = standings
        return self.standings


class GameEngine:
    """State Machine điều phối trận đấu 3 AI Agents."""

    def __init__(self, agents: list[Any], seed: int = None):
        if len(agents) != 3:
            raise ValueError("GameEngine yêu cầu đúng 3 agents.")
        default_colors = ["#38bdf8", "#c084fc", "#34d399"]
        self.agents_by_id = {}
        self.agent_meta_list = []
        for idx, agent in enumerate(agents):
            self.agents_by_id[agent.id] = agent
            self.agent_meta_list.append({
                "id": agent.id,
                "name": agent.name,
                "algorithmId": getattr(agent, "algorithm_id", "custom"),
                "roleLabel": agent.config.get("roleLabel", "AI Agent"),
                "color": agent.config.get("color", default_colors[idx]),
            })

        self.seed = GAME_CONFIG["default_seed"] if seed is None else int(seed)
        self.rng = SeededRandom(self.seed)
        self.event_log = EventLog()
        self.state = GameState(self.agent_meta_list, self.seed)
        self.state.compute_standings()

    def reset(self, new_seed: int | None = None):
        if new_seed is not None:
            self.seed = int(new_seed)
        self.rng = SeededRandom(self.seed)
        self.event_log.clear()
        self.state = GameState(self.agent_meta_list, self.seed)
        self.state.compute_standings()
        self.event_log.add(0, GAME_PHASES.IDLE, "SYSTEM", f"Khởi tạo trận đấu mới (Seed: {self.seed}).")

    def start_game(self):
        from core.agent import ObservationBuilder

        if self.state.phase != GAME_PHASES.IDLE:
            self.reset(self.seed)

        self.state.secret_warehouse = WarehouseGenerator.generate(1, self.rng)
        self.state.public_ref_range = dict(self.state.secret_warehouse["refRange"])
        self.state.public_info = ClueGenerator.generate_public_info(self.state.secret_warehouse, self.rng)

        for p in self.state.players:
            obs = ObservationBuilder.for_game_start(self.state, p["id"])
            self.agents_by_id[p["id"]].on_game_start(obs)

        self.event_log.add(
            0,
            GAME_PHASES.IDLE,
            "GAME_START",
            f"Khởi tạo Secret Box ({self.state.secret_warehouse['itemCount']} món). Bắt đầu 4 vòng đấu giá manh mối!",
        )
        self._setup_next_round()

    def _setup_next_round(self):
        self.state.current_round += 1
        self.state.phase = GAME_PHASES.ROUND_SETUP
        rnd = self.state.current_round

        # Phát mỗi người chơi 1 manh mối đầu vòng KHÁC NHAU
        starter_map = ClueGenerator.generate_starter_clues_for_players(
            self.state.secret_warehouse,
            self.rng,
            rnd,
            self.state.players,
            self.state.offered_reveal_ids,
        )
        for pid, starter_clue in starter_map.items():
            pl = self.state.get_player(pid)
            if pl is not None:
                pl["privateCluesByRound"].setdefault(str(rnd), []).append(starter_clue)
            if starter_clue["type"] == "reveal_item" and starter_clue.get("meta", {}).get("revealedItemId"):
                self.state.offered_reveal_ids.add(starter_clue["meta"]["revealedItemId"])

        # Sinh số lượng manh mối đấu giá = số người chơi - 1 (đảm bảo luôn có người không có manh mối đấu giá)
        self.state.round_clues = ClueGenerator.generate_private_clues(
            self.state.secret_warehouse,
            self.rng,
            rnd,
            self.state.offered_reveal_ids,
        )[: max(1, len(self.state.players) - 1)]
        for c in self.state.round_clues:
            if c["type"] == "reveal_item" and c.get("meta", {}).get("revealedItemId"):
                self.state.offered_reveal_ids.add(c["meta"]["revealedItemId"])

        self.state.current_clue_index = -1
        self.state.current_auction = None
        self.state.clue_results_this_round = []

        self.event_log.add(
            rnd,
            GAME_PHASES.ROUND_SETUP,
            "ROUND_SETUP",
            f"Vòng {rnd}/{self.state.total_rounds}: Phát hành {len(self.state.round_clues)} manh mối mới về Secret Box.",
        )
        self.state.phase = GAME_PHASES.PUBLIC_INFORMATION
        self.event_log.add(rnd, GAME_PHASES.PUBLIC_INFORMATION, "PUBLIC_INFO", f"Sẵn sàng đấu giá manh mối Vòng {rnd}.")

    def _start_clue_auction(self, clue_index: int):
        self.state.current_clue_index = clue_index
        clue = self.state.round_clues[clue_index]
        self.state.phase = GAME_PHASES.CLUE_AUCTION

        self.state.current_auction = AuctionEngine.create_auction(
            kind="CLUE",
            item_id=clue["id"],
            item_label=f"Manh mối #{clue_index + 1}: {clue['title']}",
            starting_price=GAME_CONFIG["clue_auction"]["starting_price"],
            min_increment=GAME_CONFIG["clue_auction"]["min_increment"],
            players=self.state.players,
            turn_offset=(self.state.current_round - 1 + clue_index) % len(self.state.players),
        )
        self.event_log.add(
            self.state.current_round,
            GAME_PHASES.CLUE_AUCTION,
            "AUCTION_START",
            f"Mở đấu giá {self.state.current_auction['itemLabel']} (Khởi điểm: {GAME_CONFIG['clue_auction']['starting_price']} xu).",
        )
        if self.state.current_auction["status"] != "IN_PROGRESS":
            self._finalize_current_auction()

    def _start_warehouse_auction(self):
        self.state.phase = GAME_PHASES.WAREHOUSE_AUCTION
        self.state.current_auction = AuctionEngine.create_auction(
            kind="WAREHOUSE",
            item_id=f"WH-R{self.state.current_round}",
            item_label=f"Kho Hàng Bí Mật #{self.state.current_round}",
            starting_price=GAME_CONFIG["warehouse_auction"]["starting_price"],
            min_increment=GAME_CONFIG["warehouse_auction"]["min_increment"],
            players=self.state.players,
            turn_offset=(self.state.current_round - 1) % len(self.state.players),
        )
        self.event_log.add(
            self.state.current_round,
            GAME_PHASES.WAREHOUSE_AUCTION,
            "AUCTION_START",
            f"Mở đấu giá Kho Hàng #{self.state.current_round} (Khởi điểm: {GAME_CONFIG['warehouse_auction']['starting_price']} xu).",
        )
        if self.state.current_auction["status"] != "IN_PROGRESS":
            self._finalize_current_auction()

    def step_action(self) -> dict[str, Any]:
        from core.agent import ObservationBuilder

        phase = self.state.phase
        if phase == GAME_PHASES.IDLE:
            self.start_game()
            return {"moved": True, "phase": self.state.phase}
        if phase == GAME_PHASES.GAME_OVER:
            return {"moved": False, "phase": GAME_PHASES.GAME_OVER}

        if phase == GAME_PHASES.PUBLIC_INFORMATION:
            if self.state.round_clues:
                self._start_clue_auction(0)
            else:
                self._start_warehouse_auction()
            return {"moved": True, "phase": self.state.phase}

        if phase in (GAME_PHASES.CLUE_AUCTION, GAME_PHASES.WAREHOUSE_AUCTION):
            auc = self.state.current_auction
            if not auc or auc["status"] != "IN_PROGRESS":
                self._finalize_current_auction()
                return {"moved": True, "phase": self.state.phase}

            bidder_id = AuctionEngine.get_current_bidder_id(auc)
            player = self.state.get_player(bidder_id)
            agent = self.agents_by_id[bidder_id]

            obs = (
                ObservationBuilder.for_clue_auction(self.state, bidder_id)
                if phase == GAME_PHASES.CLUE_AUCTION
                else ObservationBuilder.for_warehouse_auction(self.state, bidder_id)
            )

            try:
                raw_action = (
                    agent.decide_clue_bid(obs)
                    if phase == GAME_PHASES.CLUE_AUCTION
                    else agent.decide_warehouse_bid(obs)
                )
            except Exception as exc:
                raw_action = {"type": "PASS"}
                self.event_log.add(self.state.current_round, phase, "ERROR", f"{player['name']} lỗi: {exc}")

            player["lastMetrics"] = getattr(agent, "last_metrics", None)
            metrics = player["lastMetrics"] or {}
            budget_before = player["budget"]
            min_req = AuctionEngine.get_min_required_bid(auc)
            item_id = auc["itemId"]
            item_label = auc["itemLabel"]

            result = AuctionEngine.apply_action(auc, bidder_id, raw_action, player["budget"])
            effective = result["effectiveAction"]

            self.state.decision_trace.append({
                "step": len(self.state.decision_trace) + 1,
                "round": self.state.current_round,
                "phase": phase,
                "itemId": item_id,
                "itemLabel": item_label,
                "agentId": player["id"],
                "agentName": player["name"],
                "algorithm": metrics.get("algorithm", player["algorithmId"]),
                "minRequiredBid": min_req,
                "budgetBefore": budget_before,
                "actionType": effective["type"],
                "bidAmount": effective.get("amount", 0),
                "wasValid": result["wasValid"],
                "nodesExpanded": metrics.get("nodesExpanded", 0),
                "prunedBranches": metrics.get("prunedBranches"),
                "decisionTimeMs": metrics.get("decisionTimeMs"),
                "reason": metrics.get("reason", ""),
            })

            if not result["wasValid"]:
                self.event_log.add(
                    self.state.current_round,
                    phase,
                    "INVALID_ACTION",
                    f"{player['name']} gửi action không hợp lệ ({result['invalidReason']}) -> tự động chuyển thành PASS.",
                )
            elif effective["type"] == "BID":
                player["bidsPlaced"] += 1
                self.event_log.add(
                    self.state.current_round,
                    phase,
                    "BID",
                    f"{player['name']} trả giá {effective['amount']} xu.",
                )
            else:
                self.event_log.add(self.state.current_round, phase, "PASS", f"{player['name']} bỏ cuộc (PASS).")

            AuctionEngine.eliminate_unaffordable(auc, self.state.get_budgets_map())
            if auc["status"] != "IN_PROGRESS":
                self._finalize_current_auction()
            return {"moved": True, "phase": self.state.phase}

        if phase == GAME_PHASES.ROUND_RESULT:
            if self.state.current_round < self.state.total_rounds:
                self._setup_next_round()
            else:
                self._finish_game()
            return {"moved": True, "phase": self.state.phase}

        return {"moved": False, "phase": self.state.phase}

    def step_phase(self):
        if self.state.phase == GAME_PHASES.GAME_OVER:
            return
        start_phase = self.state.phase
        start_clue_idx = self.state.current_clue_index
        for _ in range(200):
            res = self.step_action()
            if not res["moved"]:
                break
            if self.state.phase != start_phase:
                break
            if start_phase == GAME_PHASES.CLUE_AUCTION and self.state.current_clue_index != start_clue_idx:
                break

    def _finalize_current_auction(self):
        from core.agent import ObservationBuilder

        auc = self.state.current_auction
        rnd = self.state.current_round

        if auc["kind"] == "CLUE":
            clue = self.state.round_clues[self.state.current_clue_index]
            if auc["status"] == "SOLD" and auc["winnerId"]:
                winner = self.state.get_player(auc["winnerId"])
                winner["budget"] -= auc["finalPrice"]
                winner["totalClueSpent"] += auc["finalPrice"]
                winner["privateCluesByRound"].setdefault(str(rnd), []).append({**clue, "paid": auc["finalPrice"]})
                self.state.clue_results_this_round.append({
                    "clueId": clue["id"],
                    "title": clue["title"],
                    "winnerId": winner["id"],
                    "winnerName": winner["name"],
                    "winnerColor": winner["color"],
                    "paid": auc["finalPrice"],
                })
                self.event_log.add(
                    rnd,
                    GAME_PHASES.CLUE_AUCTION,
                    "CLUE_SOLD",
                    f"{winner['name']} thắng {auc['itemLabel']} với giá {auc['finalPrice']} xu (nội dung giữ bí mật).",
                )
            else:
                self.state.clue_results_this_round.append({
                    "clueId": clue["id"],
                    "title": clue["title"],
                    "winnerId": None,
                    "winnerName": None,
                    "winnerColor": None,
                    "paid": 0,
                })
                self.event_log.add(rnd, GAME_PHASES.CLUE_AUCTION, "CLUE_UNSOLD", f"Không ai mua {auc['itemLabel']}.")

            self.state.auction_summaries.append({
                "round": rnd,
                "phase": GAME_PHASES.CLUE_AUCTION,
                "itemId": clue["id"],
                "itemLabel": auc["itemLabel"],
                "winnerId": auc["winnerId"] if auc["status"] == "SOLD" else None,
                "winnerName": self.state.get_player(auc["winnerId"])["name"] if (auc["status"] == "SOLD" and auc["winnerId"]) else None,
                "finalPrice": auc["finalPrice"] if auc["status"] == "SOLD" else 0,
            })

            self.state.compute_standings()
            if self.state.current_clue_index + 1 < len(self.state.round_clues):
                self._start_clue_auction(self.state.current_clue_index + 1)
            elif self.state.current_round < self.state.total_rounds:
                self._setup_next_round()
            else:
                self._start_warehouse_auction()
            return

        if auc["kind"] == "WAREHOUSE":
            wh = self.state.secret_warehouse
            winner_id = None
            final_price = 0

            refund_by_id: dict[str, int] = {p["id"]: 0 for p in self.state.players}
            penalty_by_id: dict[str, int] = {p["id"]: 0 for p in self.state.players}

            if auc["status"] == "SOLD" and auc["winnerId"]:
                winner = self.state.get_player(auc["winnerId"])
                winner["budget"] -= auc["finalPrice"]
                winner["totalWarehouseSpent"] += auc["finalPrice"]
                winner["totalWarehouseValue"] += wh["totalValue"]
                winner["wonWarehouses"].append({
                    "round": rnd,
                    "paid": auc["finalPrice"],
                    "actualValue": wh["totalValue"],
                    "itemCount": wh["itemCount"],
                })
                winner_id = winner["id"]
                final_price = auc["finalPrice"]
                self.event_log.add(
                    rnd,
                    GAME_PHASES.WAREHOUSE_AUCTION,
                    "WAREHOUSE_SOLD",
                    f"{winner['name']} thắng Secret Box với giá {final_price} xu! (Giá trị thật: {wh['totalValue']} xu).",
                )

                # Tính tiền hoàn lại cho các người chơi còn lại dựa trên tổng manh mối đang sở hữu
                # Người không tham gia (0 bid & 0 clue đã mua) bị giảm giá trị (0 hoàn + phí không tham gia)
                per_clue_bonus = GAME_CONFIG.get("clue_refund_per_clue", 10)
                idle_penalty = GAME_CONFIG.get("non_participant_penalty", 50)
                for p in self.state.players:
                    if p["id"] == winner_id:
                        continue
                    owned_clues = sum(len(arr) for arr in p["privateCluesByRound"].values())
                    bought_clues = sum(
                        1 for arr in p["privateCluesByRound"].values() for c in arr if not c.get("isStarter")
                    )
                    if p["bidsPlaced"] > 0 or bought_clues > 0:
                        refund = p["totalClueSpent"] + owned_clues * per_clue_bonus
                        p["budget"] += refund
                        p["totalRefundReceived"] += refund
                        refund_by_id[p["id"]] = refund
                        self.event_log.add(
                            rnd,
                            GAME_PHASES.WAREHOUSE_AUCTION,
                            "CLUE_REFUND",
                            f"{p['name']} được hoàn +{refund} xu (theo {owned_clues} manh mối đang sở hữu).",
                        )
                    else:
                        pen = min(p["budget"], idle_penalty)
                        p["budget"] -= pen
                        p["nonParticipantPenalty"] += pen
                        penalty_by_id[p["id"]] = pen
                        self.event_log.add(
                            rnd,
                            GAME_PHASES.WAREHOUSE_AUCTION,
                            "IDLE_PENALTY",
                            f"{p['name']} không tham gia đấu giá -> bị trừ -{pen} xu.",
                        )
            else:
                self.event_log.add(
                    rnd,
                    GAME_PHASES.WAREHOUSE_AUCTION,
                    "WAREHOUSE_UNSOLD",
                    f"Secret Box không có người mua (giá trị thật: {wh['totalValue']} xu).",
                )

            player_summaries = []
            for p in self.state.players:
                clue_cost = p["totalClueSpent"]
                wh_cost = final_price if p["id"] == winner_id else 0
                gained = wh["totalValue"] if p["id"] == winner_id else 0
                refund = refund_by_id[p["id"]]
                penalty = penalty_by_id[p["id"]]
                player_summaries.append({
                    "id": p["id"],
                    "name": p["name"],
                    "clueCost": clue_cost,
                    "warehouseCost": wh_cost,
                    "gainedValue": gained,
                    "refund": refund,
                    "penalty": penalty,
                    "roundProfit": gained - wh_cost - clue_cost + refund - penalty,
                    "remainingBudget": p["budget"],
                })

            self.state.auction_summaries.append({
                "round": rnd,
                "phase": GAME_PHASES.WAREHOUSE_AUCTION,
                "itemId": auc["itemId"],
                "itemLabel": auc["itemLabel"],
                "winnerId": winner_id,
                "winnerName": self.state.get_player(winner_id)["name"] if winner_id else None,
                "finalPrice": final_price,
            })

            round_result = {
                "round": rnd,
                "warehouse": wh,
                "winnerId": winner_id,
                "finalPrice": final_price,
                "playerSummaries": player_summaries,
            }
            self.state.round_history.append(round_result)
            self.state.phase = GAME_PHASES.ROUND_RESULT
            self.state.compute_standings()

            for p in self.state.players:
                self.agents_by_id[p["id"]].on_round_end(ObservationBuilder.for_round_end(round_result))

    def _finish_game(self):
        from core.agent import ObservationBuilder

        self.state.phase = GAME_PHASES.GAME_OVER
        standings = self.state.compute_standings()
        obs = ObservationBuilder.for_game_end(standings)
        for p in self.state.players:
            self.agents_by_id[p["id"]].on_game_end(obs)
        self.event_log.add(
            self.state.current_round,
            GAME_PHASES.GAME_OVER,
            "GAME_OVER",
            f"Kết thúc trận đấu! Quán quân: {standings[0]['name']} ({standings[0]['totalWealth']} tổng tài sản).",
        )

    def to_ui_dict(self) -> dict[str, Any]:
        """Xuất snapshot cho Web UI (giữ bí mật kho cho tới ROUND_RESULT / GAME_OVER)."""
        st = self.state
        auc = st.current_auction
        is_revealed = st.phase in (GAME_PHASES.ROUND_RESULT, GAME_PHASES.GAME_OVER)
        current_turn_id = AuctionEngine.get_current_bidder_id(auc) if auc else None

        # Chỉ trả những manh mối hiện tại để hiển thị (ẩn text nếu chưa có chủ)
        ui_round_clues = [
            {
                "id": c["id"],
                "round": c["round"],
                "slotNumber": c["slotNumber"],
                "type": c["type"],
                "title": c["title"],
                "offerText": c["offerText"],
            }
            for c in st.round_clues
        ]

        return {
            "seed": self.seed,
            "phase": st.phase,
            "currentRound": st.current_round,
            "totalRounds": st.total_rounds,
            "gridRows": GAME_CONFIG["warehouse_grid_rows"],
            "gridCols": GAME_CONFIG["warehouse_grid_cols"],
            "clueStartingPrice": GAME_CONFIG["clue_auction"]["starting_price"],
            "isRevealed": is_revealed,
            "currentTurnId": current_turn_id,
            "publicRefRange": dict(st.public_ref_range) if st.public_ref_range else None,
            "publicInfo": list(st.public_info),
            "revealedWarehouse": st.secret_warehouse if is_revealed else None,
            "roundClues": ui_round_clues,
            "currentClueIndex": st.current_clue_index,
            "clueResultsThisRound": list(st.clue_results_this_round),
            "currentAuction": dict(auc) if auc else None,
            "players": st.players,
            "standings": st.compute_standings(),
            "roundHistory": st.round_history if is_revealed else [],
            "eventLog": self.event_log.get_all(),
            "decisionTrace": list(st.decision_trace),
            "auctionSummaries": list(st.auction_summaries),
        }

    def export_match_json(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "config": {
                "totalRounds": self.state.total_rounds,
                "initialBudget": GAME_CONFIG["initial_budget"],
            },
            "standings": self.state.standings,
            "roundHistory": self.state.round_history,
            "eventLog": self.event_log.get_all(),
        }

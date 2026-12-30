"""
Giao diện Agent chuẩn, ObservationBuilder (cô lập thông tin bí mật),
3 bot mẫu kiểm thử, ConfigurableAgent và Registry 18 thuật toán + Preset so sánh.
"""

from __future__ import annotations

import copy
import random
import time
from typing import Any

from core.config import CATEGORIES, RARITIES
from core.game import AuctionEngine


class Agent:
    """Lớp cơ sở cho mọi AI Agent."""

    def __init__(self, agent_id: str, config: dict[str, Any] | None = None):
        self.id = agent_id
        self.config = dict(config or {})
        self.name = self.config.get("name", agent_id)
        self.algorithm_id = self.config.get("algorithmId", "custom")
        self.last_metrics: dict[str, Any] | None = None

    def on_game_start(self, observation: dict[str, Any]):
        pass

    def decide_clue_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        return {"type": "PASS"}

    def decide_warehouse_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        return {"type": "PASS"}

    def on_round_end(self, result: dict[str, Any]):
        pass

    def on_game_end(self, result: dict[str, Any]):
        pass


class ObservationBuilder:
    """Đảm bảo agent CHỈ thấy thông tin hợp lệ (cấm rò rỉ secret_warehouse hay clue đối thủ)."""

    @staticmethod
    def _get_all_private_clues(player: dict[str, Any]) -> list[dict[str, Any]]:
        all_clues = []
        for r in sorted(player["privateCluesByRound"].keys(), key=lambda x: int(x)):
            all_clues.extend(copy.deepcopy(player["privateCluesByRound"][r]))
        return all_clues

    @staticmethod
    def for_game_start(state, agent_id: str) -> dict[str, Any]:
        me = state.get_player(agent_id)
        return {
            "agentId": agent_id,
            "totalRounds": state.total_rounds,
            "initialBudget": me["budget"],
            "categories": [{"id": c["id"], "name": c["name"], "multiplier": c["multiplier"]} for c in CATEGORIES],
            "rarities": [{"id": r["id"], "name": r["name"], "baseValue": r["base_value"]} for r in RARITIES],
            "opponents": [
                {"id": p["id"], "name": p["name"], "budget": p["budget"]}
                for p in state.players
                if p["id"] != agent_id
            ],
        }

    @classmethod
    def for_clue_auction(cls, state, agent_id: str) -> dict[str, Any]:
        me = state.get_player(agent_id)
        auc = state.current_auction
        clue = state.round_clues[state.current_clue_index] if 0 <= state.current_clue_index < len(state.round_clues) else None
        return {
            "phase": "CLUE_AUCTION",
            "round": state.current_round,
            "totalRounds": state.total_rounds,
            "agentId": agent_id,
            "myBudget": me["budget"],
            "myPrivateClues": cls._get_all_private_clues(me),
            "publicRefRange": dict(state.public_ref_range) if state.public_ref_range else None,
            "publicInfo": copy.deepcopy(state.public_info),
            "clueIndex": state.current_clue_index,
            "totalCluesInRound": len(state.round_clues),
            "availableClues": [
                {"index": idx, "id": c["id"], "title": c["title"], "offerText": c["offerText"]}
                for idx, c in enumerate(state.round_clues)
            ],
            "clueSummary": {
                "id": auc["itemId"],
                "title": auc["itemLabel"],
                "offerText": clue["offerText"] if clue else "",
            },
            "auction": {
                "startingPrice": auc["startingPrice"],
                "minIncrement": auc["minIncrement"],
                "currentPrice": auc["currentPrice"],
                "minRequiredBid": AuctionEngine.get_min_required_bid(auc),
                "highestBidderId": auc["highestBidderId"],
                "activeIds": list(auc["activeIds"]),
                "passedIds": list(auc["passedIds"]),
                "bidHistory": copy.deepcopy(auc["bidHistory"]),
            },
            "opponents": [
                {"id": p["id"], "name": p["name"], "budget": p["budget"]}
                for p in state.players
                if p["id"] != agent_id
            ],
        }

    @classmethod
    def for_warehouse_auction(cls, state, agent_id: str) -> dict[str, Any]:
        me = state.get_player(agent_id)
        auc = state.current_auction
        return {
            "phase": "WAREHOUSE_AUCTION",
            "round": state.current_round,
            "totalRounds": state.total_rounds,
            "agentId": agent_id,
            "myBudget": me["budget"],
            "myPrivateClues": cls._get_all_private_clues(me),
            "publicRefRange": dict(state.public_ref_range) if state.public_ref_range else None,
            "publicInfo": copy.deepcopy(state.public_info),
            "publicClueResults": copy.deepcopy(state.clue_results_this_round),
            "auction": {
                "startingPrice": auc["startingPrice"],
                "minIncrement": auc["minIncrement"],
                "currentPrice": auc["currentPrice"],
                "minRequiredBid": AuctionEngine.get_min_required_bid(auc),
                "highestBidderId": auc["highestBidderId"],
                "activeIds": list(auc["activeIds"]),
                "passedIds": list(auc["passedIds"]),
                "bidHistory": copy.deepcopy(auc["bidHistory"]),
            },
            "opponents": [
                {"id": p["id"], "name": p["name"], "budget": p["budget"]}
                for p in state.players
                if p["id"] != agent_id
            ],
        }

    @staticmethod
    def for_round_end(round_result: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy(round_result)

    @staticmethod
    def for_game_end(standings: list[dict[str, Any]]) -> dict[str, Any]:
        return {"standings": copy.deepcopy(standings)}


# ---------------------------------------------------------------------------
# 3 bot mẫu baseline (giữ nguyên hành vi từ bản JS để test & so sánh)
# ---------------------------------------------------------------------------

class RandomAgent(Agent):
    def __init__(self, agent_id: str, config: dict[str, Any] | None = None):
        cfg = {"name": "Random Bot", "algorithmId": "random", "roleLabel": "Baseline", **(config or {})}
        super().__init__(agent_id, cfg)

    def _pick(self, obs: dict[str, Any], prob: float, max_mult: int) -> dict[str, Any]:
        min_bid = obs["auction"]["minRequiredBid"]
        budget = obs["myBudget"]
        if budget < min_bid or random.random() > prob:
            return {"type": "PASS"}
        max_steps = (budget - min_bid) // obs["auction"]["minIncrement"]
        steps = min(max_steps, random.randint(0, max_mult))
        return {"type": "BID", "amount": min_bid + steps * obs["auction"]["minIncrement"]}

    def decide_clue_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        act = self._pick(observation, 0.45, 1)
        self.last_metrics = {"algorithm": "Random", "reason": "Chọn ngẫu nhiên"}
        return act

    def decide_warehouse_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        act = self._pick(observation, 0.65, 2)
        self.last_metrics = {"algorithm": "Random", "reason": "Chọn ngẫu nhiên"}
        return act


class PassiveAgent(Agent):
    def __init__(self, agent_id: str, config: dict[str, Any] | None = None):
        cfg = {
            "name": "Passive Bot",
            "algorithmId": "passive",
            "roleLabel": "Baseline",
            "clueCap": 50,
            "warehouseCap": 260,
            **(config or {}),
        }
        super().__init__(agent_id, cfg)

    def _bid_cap(self, obs: dict[str, Any], cap: int) -> dict[str, Any]:
        min_bid = obs["auction"]["minRequiredBid"]
        if min_bid <= cap and min_bid <= obs["myBudget"]:
            return {"type": "BID", "amount": min_bid}
        return {"type": "PASS"}

    def decide_clue_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        self.last_metrics = {"algorithm": "Passive", "reason": f"Trần cố định {self.config['clueCap']} xu"}
        return self._bid_cap(observation, self.config["clueCap"])

    def decide_warehouse_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        self.last_metrics = {"algorithm": "Passive", "reason": f"Trần cố định {self.config['warehouseCap']} xu"}
        return self._bid_cap(observation, self.config["warehouseCap"])


class TestAgent(Agent):
    def __init__(self, agent_id: str, config: dict[str, Any] | None = None):
        cfg = {
            "name": "Test Bot",
            "algorithmId": "test",
            "roleLabel": "Baseline",
            "alwaysPassClues": False,
            "warehouseCap": 340,
            **(config or {}),
        }
        super().__init__(agent_id, cfg)

    def decide_clue_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        min_bid = observation["auction"]["minRequiredBid"]
        self.last_metrics = {"algorithm": "Test Rule", "reason": "Chỉ mua clue #1 tối đa 60 xu"}
        if not self.config["alwaysPassClues"] and observation["clueIndex"] == 0 and min_bid <= 60 and min_bid <= observation["myBudget"]:
            return {"type": "BID", "amount": min_bid}
        return {"type": "PASS"}

    def decide_warehouse_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        min_bid = observation["auction"]["minRequiredBid"]
        self.last_metrics = {"algorithm": "Test Rule", "reason": f"Trần kho cố định {self.config['warehouseCap']} xu"}
        if min_bid <= self.config["warehouseCap"] and min_bid <= observation["myBudget"]:
            return {"type": "BID", "amount": min_bid}
        return {"type": "PASS"}


# ---------------------------------------------------------------------------
# ConfigurableAgent + Registry 18 thuật toán (6 nhóm × 3) + Preset so sánh
# ---------------------------------------------------------------------------

def default_fallback_bid(observation: dict[str, Any], phase: str) -> dict[str, Any]:
    """Luật mặc định dùng chung cho các file thuật toán chưa hoàn thiện (TODO)."""
    min_bid = observation["auction"]["minRequiredBid"]
    budget = observation["myBudget"]
    if min_bid > budget:
        return {"type": "PASS"}

    ref = observation.get("publicRefRange") or {"low": 200, "high": 600}
    est = (ref["low"] + ref["high"]) / 2.0

    # Nếu đã có manh mối value_range (±12%) thì ưu tiên dùng khoảng giá sát hơn
    for c in observation.get("myPrivateClues", []):
        if c.get("type") == "value_range" and c.get("meta"):
            est = (c["meta"]["lowBound"] + c["meta"]["highBound"]) / 2.0

    cap = 55 if phase == "CLUE_AUCTION" else int(est * 0.85)
    if min_bid <= cap:
        return {"type": "BID", "amount": min_bid}
    return {"type": "PASS"}


class ConfigurableAgent(Agent):
    """1 lớp Agent chung: chạy đúng module thuật toán được chọn từ UI dropdown."""

    def __init__(self, agent_id: str, algo_module: Any, config: dict[str, Any] | None = None):
        info = getattr(algo_module, "ALGO_INFO", {})
        cfg = {
            "name": info.get("name", agent_id),
            "algorithmId": info.get("id", "custom"),
            "roleLabel": f"{info.get('group', '')} — {info.get('owner', '')}".strip(" —"),
            **(config or {}),
        }
        super().__init__(agent_id, cfg)
        self.algo_module = algo_module
        self.info = info

    def _run(self, fn_name: str, obs: dict[str, Any]) -> dict[str, Any]:
        fn = getattr(self.algo_module, fn_name, None)
        t0 = time.perf_counter()
        if callable(fn):
            result = fn(obs)
            if isinstance(result, tuple) and len(result) == 2:
                action, metrics = result
            else:
                action, metrics = result, {}
        else:
            action = default_fallback_bid(obs, obs["phase"])
            metrics = {"reason": "Chưa cài đặt hàm quyết định"}

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        self.last_metrics = {
            "algorithm": self.info.get("name", self.algorithm_id),
            "owner": self.info.get("owner", ""),
            "decisionTimeMs": elapsed_ms,
            **(metrics or {}),
        }
        return action

    def decide_clue_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        return self._run("decide_clue_bid", observation)

    def decide_warehouse_bid(self, observation: dict[str, Any]) -> dict[str, Any]:
        return self._run("decide_warehouse_bid", observation)


def load_algorithm_registry() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Tự động nạp đủ 18 module trong algorithms/ (6 nhóm × 3 thuật toán) + 3 baseline."""
    from algorithms.uninformed import bfs, dfs, dls
    from algorithms.informed import astar, gbfs, rbfs
    from algorithms.local_search import hill_climbing, local_beam, simulated_annealing
    from algorithms.csp import ac3, backtracking, forward_checking
    from algorithms.complex_env import and_or_search, belief_state_bfs, sensorless
    from algorithms.adversarial import alpha_beta, expectimax, minimax

    modules = [
        # 1. Uninformed Search
        dfs, dls, bfs,
        # 2. Informed Search
        rbfs, astar, gbfs,
        # 3. Local Search
        local_beam, hill_climbing, simulated_annealing,
        # 4. CSP
        ac3, backtracking, forward_checking,
        # 5. Complex Environment
        sensorless, and_or_search, belief_state_bfs,
        # 6. Adversarial Search
        minimax, expectimax, alpha_beta,
    ]

    registry: dict[str, Any] = {
        "random": {"kind": "baseline", "cls": RandomAgent, "name": "Random Bot (Baseline)", "group": "Baseline", "owner": "—"},
        "passive": {"kind": "baseline", "cls": PassiveAgent, "name": "Passive Bot (Baseline)", "group": "Baseline", "owner": "—"},
        "test": {"kind": "baseline", "cls": TestAgent, "name": "Test Bot (Baseline)", "group": "Baseline", "owner": "—"},
    }

    for mod in modules:
        info = mod.ALGO_INFO
        registry[info["id"]] = {
            "kind": "algorithm",
            "module": mod,
            "name": f"{info['name']} ({info['owner']})",
            "shortName": info["name"],
            "group": info["group"],
            "owner": info["owner"],
        }

    presets = [
        {"id": "group_1", "label": "So sánh Nhóm 1 — Uninformed (DFS / DLS / BFS)", "agents": ["dfs", "dls", "bfs"]},
        {"id": "group_2", "label": "So sánh Nhóm 2 — Informed (RBFS / A* / GBFS)", "agents": ["rbfs", "astar", "gbfs"]},
        {"id": "group_3", "label": "So sánh Nhóm 3 — Local Search (Local Beam / HC / SA)", "agents": ["local_beam", "hill_climbing", "simulated_annealing"]},
        {"id": "group_4", "label": "So sánh Nhóm 4 — CSP (AC-3 / Backtracking / FC)", "agents": ["ac3", "backtracking", "forward_checking"]},
        {"id": "group_5", "label": "So sánh Nhóm 5 — Complex Env (Sensorless / AND-OR / Belief BFS)", "agents": ["sensorless", "and_or_search", "belief_state_bfs"]},
        {"id": "group_6", "label": "So sánh Nhóm 6 — Adversarial (Minimax / Expectimax / Alpha-Beta)", "agents": ["minimax", "expectimax", "alpha_beta"]},
        {"id": "baseline", "label": "Baseline mẫu (Random / Passive / Test)", "agents": ["random", "passive", "test"]},
    ]
    return registry, presets


def create_agent_from_registry(slot_idx: int, algo_id: str, registry: dict[str, Any]) -> Agent:
    colors = ["#38bdf8", "#c084fc", "#34d399"]
    agent_id = f"agent_{slot_idx + 1}"
    entry = registry.get(algo_id) or registry["random"]
    if entry["kind"] == "baseline":
        return entry["cls"](agent_id, {"name": f"Agent {slot_idx + 1} ({entry['name'].split(' (')[0]})", "color": colors[slot_idx]})
    return ConfigurableAgent(
        agent_id,
        entry["module"],
        {"name": f"Agent {slot_idx + 1} — {entry['shortName']}", "color": colors[slot_idx]},
    )

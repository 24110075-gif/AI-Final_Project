"""
Bộ kiểm thử tự động (5/5 test như bản JS) + chạy benchmark nhiều Seed trên CLI.
Chạy: python test_and_benchmark.py
"""

from __future__ import annotations

import json
import sys

from core.agent import (
    Agent,
    ObservationBuilder,
    PassiveAgent,
    RandomAgent,
    TestAgent,
    create_agent_from_registry,
    load_algorithm_registry,
)
from core.config import GAME_CONFIG
from core.game import GAME_PHASES, GameEngine


def _assert(cond: bool, msg: str):
    if not cond:
        raise AssertionError(f"ASSERTION FAILED: {msg}")


class InvalidActionAgent(Agent):
    def decide_clue_bid(self, observation):
        return {"type": "BID", "amount": observation["myBudget"] + 9999}

    def decide_warehouse_bid(self, observation):
        return {"type": "INVALID_TYPE", "amount": -50}


def run_engine_tests() -> list[str]:
    results = []

    # Test 1: Full 4-round match & budget conservation
    engine = GameEngine([RandomAgent("a1"), PassiveAgent("a2"), TestAgent("a3")], 12345)
    engine.start_game()
    guard = 0
    while engine.state.phase != GAME_PHASES.GAME_OVER and guard < 1000:
        engine.step_action()
        guard += 1
    _assert(engine.state.phase == GAME_PHASES.GAME_OVER, "Match must reach GAME_OVER")
    _assert(engine.state.current_round == GAME_CONFIG["total_rounds"], "Must complete 4 clue rounds")
    _assert(len(engine.state.round_history) == 1, "Final Secret Box auction produces 1 final box result")
    for p in engine.state.players:
        _assert(p["budget"] >= 0, f"Budget negative for {p['id']}")
        expected = GAME_CONFIG["initial_budget"] - p["totalClueSpent"] - p["totalWarehouseSpent"] + p["totalRefundReceived"] - p["nonParticipantPenalty"]
        _assert(p["budget"] == expected, f"Budget conservation failed for {p['id']}")
    results.append("PASS: Full 4-round match & budget conservation (with clue refund & idle penalty)")

    # Test 2: Observation & private clue isolation + N-1 auction clues + distinct starter clues
    engine = GameEngine(
        [TestAgent("a1", {"alwaysPassClues": False}), PassiveAgent("a2", {"clueCap": 0}), PassiveAgent("a3", {"clueCap": 0})],
        999,
    )
    engine.start_game()
    _assert(len(engine.state.round_clues) == len(engine.state.players) - 1, "Clues per round must equal players - 1")
    starter_texts = [p["privateCluesByRound"]["1"][0]["text"] for p in engine.state.players]
    _assert(len(set(starter_texts)) == len(engine.state.players), "Each player must receive a distinct starter clue")
    engine.step_phase()
    obs_a1 = ObservationBuilder.for_clue_auction(engine.state, "a1")
    _assert("secretWarehouse" not in obs_a1 and "secret_warehouse" not in obs_a1, "Must NOT leak secret warehouse")
    _assert("roundClues" not in obs_a1, "Must NOT leak roundClues")
    while engine.state.phase != GAME_PHASES.WAREHOUSE_AUCTION:
        engine.step_action()
    obs_a2_wh = ObservationBuilder.for_warehouse_auction(engine.state, "a2")
    _assert(len([c for c in obs_a2_wh["myPrivateClues"] if not c.get("isStarter")]) == 0, "a2 must NOT see a1 bought clues")
    results.append("PASS: Strict observation, N-1 clues & distinct starter clues")

    # Test 3: Clues accurately reflect secret warehouse
    engine = GameEngine([RandomAgent("a1"), PassiveAgent("a2"), TestAgent("a3")], 777)
    engine.start_game()
    wh = engine.state.secret_warehouse
    _assert(5 <= wh["itemCount"] <= 10, "Warehouse must have 5-10 items")
    for c in engine.state.round_clues:
        if c["type"] == "legendary_count":
            actual = sum(1 for i in wh["items"] if i["rarityId"] == "legendary")
            _assert(c["meta"]["legendCount"] == actual, "Legendary clue mismatch")
        elif c["type"] == "value_range":
            _assert(c["meta"]["lowBound"] <= wh["totalValue"] <= c["meta"]["highBound"], "Value range clue mismatch")
    results.append("PASS: Clues accurately reflect secret warehouse")

    # Test 4: Invalid & over-budget action rejection
    engine = GameEngine([InvalidActionAgent("a1", {"name": "BadBot"}), PassiveAgent("a2"), TestAgent("a3")], 555)
    engine.start_game()
    while engine.state.phase != GAME_PHASES.GAME_OVER:
        engine.step_action()
    invalid_logs = [e for e in engine.event_log.get_all() if e["type"] == "INVALID_ACTION"]
    _assert(len(invalid_logs) > 0, "Engine must log invalid actions")
    bad_p = engine.state.get_player("a1")
    _assert(bad_p["totalClueSpent"] == 0 and bad_p["totalWarehouseSpent"] == 0, "BadBot must not spend coins")
    _assert(bad_p["budget"] == GAME_CONFIG["initial_budget"] - bad_p["nonParticipantPenalty"], "BadBot budget must reflect idle penalty")
    results.append("PASS: Invalid & over-budget action rejection")

    # Test 5: Reset & deterministic seed reproducibility
    engine = GameEngine([PassiveAgent("a1"), PassiveAgent("a2"), TestAgent("a3")], 2026)
    engine.start_game()
    while engine.state.phase != GAME_PHASES.GAME_OVER:
        engine.step_action()
    first = json.dumps(engine.export_match_json()["standings"], sort_keys=True)

    engine.reset(2026)
    engine.start_game()
    while engine.state.phase != GAME_PHASES.GAME_OVER:
        engine.step_action()
    second = json.dumps(engine.export_match_json()["standings"], sort_keys=True)
    _assert(first == second, "Reset with same seed must reproduce identical standings")
    results.append("PASS: Reset & deterministic seed reproducibility")

    # Test 6: All 18 algorithm stubs load and complete matches safely
    registry, presets = load_algorithm_registry()
    algo_ids = [k for k, v in registry.items() if v["kind"] == "algorithm"]
    _assert(len(algo_ids) == 18, f"Expected 18 algorithms, got {len(algo_ids)}")
    for preset in presets:
        agents = [create_agent_from_registry(i, aid, registry) for i, aid in enumerate(preset["agents"])]
        eng = GameEngine(agents, 202604)
        eng.start_game()
        while eng.state.phase != GAME_PHASES.GAME_OVER:
            eng.step_action()
    results.append("PASS: All 18 algorithm slots & 7 presets run cleanly")
    return results


def run_benchmark(agent_ids: list[str], num_seeds: int = 20, start_seed: int = 202600):
    registry, _ = load_algorithm_registry()
    stats = {aid: {"wins": 0, "total_profit": 0, "total_wealth": 0} for aid in agent_ids}

    for i in range(num_seeds):
        seed = start_seed + i
        agents = [create_agent_from_registry(idx, aid, registry) for idx, aid in enumerate(agent_ids)]
        engine = GameEngine(agents, seed)
        engine.start_game()
        while engine.state.phase != GAME_PHASES.GAME_OVER:
            engine.step_action()
        standings = engine.state.standings
        winner_algo = standings[0]["algorithmId"]
        stats[winner_algo]["wins"] += 1
        for s in standings:
            stats[s["algorithmId"]]["total_profit"] += s["netProfit"]
            stats[s["algorithmId"]]["total_wealth"] += s["totalWealth"]

    print(f"\n=== BENCHMARK ({num_seeds} seeds: {start_seed}..{start_seed + num_seeds - 1}) ===")
    for aid in agent_ids:
        st = stats[aid]
        print(
            f"- {registry[aid]['name']:38s} | Win: {st['wins']:2d}/{num_seeds} "
            f"| Avg Profit: {st['total_profit']/num_seeds:7.1f} xu "
            f"| Avg Wealth: {st['total_wealth']/num_seeds:7.1f} xu"
        )


if __name__ == "__main__":
    res = run_engine_tests()
    print("\n".join(res))
    if "--benchmark" in sys.argv:
        run_benchmark(["minimax", "expectimax", "alpha_beta"], num_seeds=30)

/**
 * Automated Verification Suite for Secret Warehouse Auction Engine
 * Can be run in Browser Console or via Node.js (if installed).
 */
import { GAME_CONFIG, SeededRandom } from "../js/config.js";
import { GameEngine } from "../js/gameEngine.js";
import { GAME_PHASES } from "../js/state.js";
import { Agent, ObservationBuilder } from "../js/agentInterface.js";
import { RandomAgent } from "../js/agents/randomAgent.js";
import { PassiveAgent } from "../js/agents/passiveAgent.js";
import { TestAgent } from "../js/agents/testAgent.js";

function assert(cond, msg) {
  if (!cond) throw new Error(`ASSERTION FAILED: ${msg}`);
}

class InvalidActionAgent extends Agent {
  decideClueBid(obs) {
    // Intentionally return over-budget bid to test engine validation
    return { type: "BID", amount: obs.myBudget + 9999 };
  }
  decideWarehouseBid(obs) {
    return { type: "INVALID_TYPE", amount: -50 };
  }
}

export function runAllTests() {
  const results = [];

  // Test 1: Full 4-round match completion & accounting
  {
    const agents = [
      new RandomAgent("a1"),
      new PassiveAgent("a2"),
      new TestAgent("a3")
    ];
    const engine = new GameEngine(agents, 12345);
    engine.startGame();
    let guard = 0;
    while (engine.state.phase !== GAME_PHASES.GAME_OVER && guard < 1000) {
      engine.stepAction();
      guard++;
    }
    assert(engine.state.phase === GAME_PHASES.GAME_OVER, "Match must reach GAME_OVER");
    assert(engine.state.currentRound === GAME_CONFIG.totalRounds, "Must complete 4 clue rounds");
    assert(engine.state.roundHistory.length === 1, "Final Secret Box auction produces 1 final box result");
    for (const p of engine.state.players) {
      assert(p.budget >= 0, `Player ${p.id} budget must never be negative (${p.budget})`);
      const expectedSpent = p.totalClueSpent + p.totalWarehouseSpent;
      assert(p.budget + expectedSpent === GAME_CONFIG.initialBudget, "Budget conservation check failed");
    }
    results.push("PASS: Full 4-round match & budget conservation");
  }

  // Test 2: Observation isolation (agents must NOT see secret warehouse or opponents' private clues)
  {
    const agents = [
      new TestAgent("a1", { alwaysPassClues: false }),
      new PassiveAgent("a2", { clueCap: 0 }),
      new PassiveAgent("a3", { clueCap: 0 })
    ];
    const engine = new GameEngine(agents, 999);
    engine.startGame();
    engine.stepPhase(); // -> CLUE_AUCTION #1
    const obsA1 = ObservationBuilder.forClueAuction(engine.state, "a1");
    assert(!("secretWarehouse" in obsA1), "Observation must NOT leak secretWarehouse");
    assert(!("roundClues" in obsA1), "Observation must NOT leak other roundClues");

    // Finish all 4 clue rounds -> advance to Final Secret Box Auction
    while (engine.state.phase !== GAME_PHASES.WAREHOUSE_AUCTION) {
      engine.stepAction();
    }
    const obsA2Wh = ObservationBuilder.forWarehouseAuction(engine.state, "a2");
    assert(obsA2Wh.myPrivateClues.length === 0, "a2 must NOT see a1's private clues");
    results.push("PASS: Strict observation & private clue isolation");
  }

  // Test 3: Clues always match actual warehouse items
  {
    const engine = new GameEngine([new RandomAgent("a1"), new PassiveAgent("a2"), new TestAgent("a3")], 777);
    engine.startGame();
    const wh = engine.state.secretWarehouse;
    assert(wh.itemCount >= 5 && wh.itemCount <= 10, "Warehouse must have 5-10 items");
    for (const c of engine.state.roundClues) {
      if (c.type === "legendary_count") {
        const actual = wh.items.filter((i) => i.rarityId === "legendary").length;
        assert(c.meta.legendCount === actual, "Legendary clue mismatch");
      } else if (c.type === "value_range") {
        assert(wh.totalValue >= c.meta.lowBound && wh.totalValue <= c.meta.highBound, "Value range clue mismatch");
      }
    }
    results.push("PASS: Clues accurately reflect secret warehouse");
  }

  // Test 4: Invalid actions & over-budget bids are safely rejected -> PASS
  {
    const agents = [
      new InvalidActionAgent("a1", { name: "BadBot" }),
      new PassiveAgent("a2"),
      new TestAgent("a3")
    ];
    const engine = new GameEngine(agents, 555);
    engine.startGame();
    while (engine.state.phase !== GAME_PHASES.GAME_OVER) {
      engine.stepAction();
    }
    const invalidLogs = engine.eventLog.getAll().filter((e) => e.type === "INVALID_ACTION");
    assert(invalidLogs.length > 0, "Engine must log invalid actions");
    assert(engine.state.getPlayer("a1").budget === GAME_CONFIG.initialBudget, "BadBot should not lose money on invalid bids");
    results.push("PASS: Invalid & over-budget action rejection");
  }

  // Test 5: Reset & Reproducibility with same seed
  {
    const engine = new GameEngine([new PassiveAgent("a1"), new PassiveAgent("a2"), new TestAgent("a3")], 2026);
    engine.startGame();
    while (engine.state.phase !== GAME_PHASES.GAME_OVER) engine.stepAction();
    const firstExport = JSON.stringify(engine.exportMatchJSON().standings);

    engine.reset(2026);
    engine.startGame();
    while (engine.state.phase !== GAME_PHASES.GAME_OVER) engine.stepAction();
    const secondExport = JSON.stringify(engine.exportMatchJSON().standings);
    assert(firstExport === secondExport, "Reset with same seed must reproduce identical standings");
    results.push("PASS: Reset & deterministic seed reproducibility");
  }

  return results;
}

// Auto-run if executed directly under Node.js
if (typeof window === "undefined") {
  const res = runAllTests();
  console.log(res.join("\n"));
}

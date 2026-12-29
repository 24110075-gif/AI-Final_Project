/**
 * Game State & Phase Definitions
 */
import { GAME_CONFIG } from "./config.js";

export const GAME_PHASES = {
  IDLE: "IDLE",
  ROUND_SETUP: "ROUND_SETUP",
  PUBLIC_INFORMATION: "PUBLIC_INFORMATION",
  CLUE_AUCTION: "CLUE_AUCTION",
  WAREHOUSE_AUCTION: "WAREHOUSE_AUCTION",
  ROUND_RESULT: "ROUND_RESULT",
  GAME_OVER: "GAME_OVER"
};

export class GameState {
  constructor(agentMetaList, seed = GAME_CONFIG.defaultSeed) {
    this.seed = seed;
    this.phase = GAME_PHASES.IDLE;
    this.currentRound = 0;
    this.totalRounds = GAME_CONFIG.totalRounds;

    this.players = agentMetaList.map((meta) => ({
      id: meta.id,
      name: meta.name,
      roleLabel: meta.roleLabel || "Sample Agent",
      color: meta.color,
      budget: GAME_CONFIG.initialBudget,
      totalWarehouseValue: 0,
      totalClueSpent: 0,
      totalWarehouseSpent: 0,
      wonWarehouses: [], // summary per won round
      privateCluesByRound: {} // { [round]: [clueObj, ...] }
    }));

    // Secret Box state (1 Secret Box for the match; 4 Clue Rounds -> Final Box Auction)
    this.secretWarehouse = null;
    this.publicRefRange = null;
    this.publicInfo = [];
    this.offeredRevealIds = new Set();
    this.roundClues = [];
    this.currentClueIndex = -1;
    this.currentAuction = null;
    this.clueResultsThisRound = [];
    this.roundHistory = [];
    this.standings = [];
  }

  getPlayer(id) {
    return this.players.find((p) => p.id === id) || null;
  }

  getBudgetsMap() {
    const map = {};
    for (const p of this.players) map[p.id] = p.budget;
    return map;
  }

  computeStandings() {
    this.standings = this.players
      .map((p) => ({
        id: p.id,
        name: p.name,
        roleLabel: p.roleLabel,
        color: p.color,
        budget: p.budget,
        totalWarehouseValue: p.totalWarehouseValue,
        totalWealth: p.budget + p.totalWarehouseValue,
        warehousesWon: p.wonWarehouses.length,
        netProfit:
          p.totalWarehouseValue - p.totalWarehouseSpent - p.totalClueSpent
      }))
      .sort((a, b) => {
        if (b.totalWealth !== a.totalWealth) return b.totalWealth - a.totalWealth;
        return b.budget - a.budget;
      });
    return this.standings;
  }
}

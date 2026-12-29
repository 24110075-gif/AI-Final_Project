/**
 * Base AI Agent Interface & Strict Observation Builder
 * Ensures agents ONLY receive information they are legally allowed to see.
 */
import { CATEGORIES, GAME_CONFIG, RARITIES } from "./config.js";
import { AuctionEngine } from "./auctionEngine.js";

export class Agent {
  constructor(id, config = {}) {
    this.id = id;
    this.name = config.name || id;
    this.config = config;
  }

  onGameStart(observation) {}

  decideClueBid(observation) {
    return { type: "PASS" };
  }

  decideWarehouseBid(observation) {
    return { type: "PASS" };
  }

  onRoundEnd(result) {}

  onGameEnd(result) {}
}

export class ObservationBuilder {
  static forGameStart(state, agentId) {
    const me = state.getPlayer(agentId);
    return {
      agentId,
      totalRounds: state.totalRounds,
      initialBudget: me.budget,
      categories: CATEGORIES.map((c) => ({ id: c.id, name: c.name, multiplier: c.multiplier })),
      rarities: RARITIES.map((r) => ({ id: r.id, name: r.name, baseValue: r.baseValue })),
      opponents: state.players
        .filter((p) => p.id !== agentId)
        .map((p) => ({ id: p.id, name: p.name, budget: p.budget }))
    };
  }

  static _getAllPrivateClues(player) {
    const all = [];
    for (const r of Object.keys(player.privateCluesByRound).sort((a, b) => Number(a) - Number(b))) {
      all.push(...player.privateCluesByRound[r]);
    }
    return all;
  }

  static forClueAuction(state, agentId) {
    const me = state.getPlayer(agentId);
    const auc = state.currentAuction;
    return {
      phase: "CLUE_AUCTION",
      round: state.currentRound,
      totalRounds: state.totalRounds,
      agentId,
      myBudget: me.budget,
      myPrivateClues: this._getAllPrivateClues(me),
      publicRefRange: state.publicRefRange ? { ...state.publicRefRange } : null,
      publicInfo: [...state.publicInfo],
      clueIndex: state.currentClueIndex,
      totalCluesInRound: state.roundClues.length,
      availableClues: state.roundClues.map((c, idx) => ({
        index: idx,
        id: c.id,
        title: c.title,
        offerText: c.offerText
      })),
      clueSummary: {
        id: auc.itemId,
        title: auc.itemLabel,
        offerText: state.roundClues[state.currentClueIndex]?.offerText || ""
      },
      auction: {
        startingPrice: auc.startingPrice,
        minIncrement: auc.minIncrement,
        currentPrice: auc.currentPrice,
        minRequiredBid: AuctionEngine.getMinRequiredBid(auc),
        highestBidderId: auc.highestBidderId,
        activeIds: [...auc.activeIds],
        passedIds: [...auc.passedIds],
        bidHistory: [...auc.bidHistory]
      },
      opponents: state.players
        .filter((p) => p.id !== agentId)
        .map((p) => ({ id: p.id, name: p.name, budget: p.budget }))
    };
  }

  static forWarehouseAuction(state, agentId) {
    const me = state.getPlayer(agentId);
    const auc = state.currentAuction;
    return {
      phase: "WAREHOUSE_AUCTION",
      round: state.currentRound,
      totalRounds: state.totalRounds,
      agentId,
      myBudget: me.budget,
      myPrivateClues: this._getAllPrivateClues(me),
      publicRefRange: state.publicRefRange ? { ...state.publicRefRange } : null,
      publicInfo: [...state.publicInfo],
      publicClueResults: [...state.clueResultsThisRound],
      auction: {
        startingPrice: auc.startingPrice,
        minIncrement: auc.minIncrement,
        currentPrice: auc.currentPrice,
        minRequiredBid: AuctionEngine.getMinRequiredBid(auc),
        highestBidderId: auc.highestBidderId,
        activeIds: [...auc.activeIds],
        passedIds: [...auc.passedIds],
        bidHistory: [...auc.bidHistory]
      },
      opponents: state.players
        .filter((p) => p.id !== agentId)
        .map((p) => ({ id: p.id, name: p.name, budget: p.budget }))
    };
  }

  static forRoundEnd(roundResult) {
    return { ...roundResult };
  }

  static forGameEnd(standings) {
    return {
      standings: standings.map((s) => ({ ...s }))
    };
  }
}

/**
 * Core Game Engine: orchestrates state machine, strict observation delivery,
 * shared auction resolution, and round/match accounting.
 */
import { GAME_CONFIG, SeededRandom } from "./config.js";
import { GAME_PHASES, GameState } from "./state.js";
import { WarehouseGenerator } from "./warehouseGenerator.js";
import { ClueGenerator } from "./clueGenerator.js";
import { AuctionEngine } from "./auctionEngine.js";
import { ObservationBuilder } from "./agentInterface.js";
import { EventLog } from "./eventLog.js";

export class GameEngine {
  constructor(agents, seed = GAME_CONFIG.defaultSeed) {
    if (!Array.isArray(agents) || agents.length !== 3) {
      throw new Error("GameEngine requires exactly 3 agents.");
    }
    this.agentsById = {};
    this.agentMetaList = agents.map((a, idx) => {
      this.agentsById[a.id] = a;
      return {
        id: a.id,
        name: a.name,
        roleLabel: a.config?.roleLabel || "Sample Agent",
        color: a.config?.color || ["#38bdf8", "#c084fc", "#34d399"][idx]
      };
    });

    this.seed = seed;
    this.rng = new SeededRandom(seed);
    this.eventLog = new EventLog();
    this.state = new GameState(this.agentMetaList, seed);
    this.state.computeStandings();
  }

  reset(newSeed = this.seed) {
    this.seed = newSeed;
    this.rng = new SeededRandom(newSeed);
    this.eventLog.clear();
    this.state = new GameState(this.agentMetaList, newSeed);
    this.state.computeStandings();
    this.eventLog.add(0, GAME_PHASES.IDLE, "SYSTEM", `Khởi tạo trận đấu mới (Seed: ${newSeed}).`);
  }

  startGame() {
    if (this.state.phase !== GAME_PHASES.IDLE) {
      this.reset(this.seed);
    }
    // Generate the single Secret Box for the entire 4-round match
    this.state.secretWarehouse = WarehouseGenerator.generate(1, this.rng);
    this.state.publicRefRange = { ...this.state.secretWarehouse.refRange };
    this.state.publicInfo = ClueGenerator.generatePublicInfo(this.state.secretWarehouse, this.rng);

    for (const p of this.state.players) {
      const obs = ObservationBuilder.forGameStart(this.state, p.id);
      this.agentsById[p.id].onGameStart(obs);
    }
    this.eventLog.add(
      0,
      GAME_PHASES.IDLE,
      "GAME_START",
      `Khởi tạo Secret Box (${this.state.secretWarehouse.itemCount} món). Bắt đầu 4 vòng đấu giá manh mối!`
    );
    this._setupNextRound();
  }

  _setupNextRound() {
    this.state.currentRound += 1;
    this.state.phase = GAME_PHASES.ROUND_SETUP;

    const round = this.state.currentRound;
    this.state.roundClues = ClueGenerator.generatePrivateClues(
      this.state.secretWarehouse,
      this.rng,
      round,
      this.state.offeredRevealIds
    );
    for (const c of this.state.roundClues) {
      if (c.type === "reveal_item" && c.meta?.revealedItemId) {
        this.state.offeredRevealIds.add(c.meta.revealedItemId);
      }
    }
    this.state.currentClueIndex = -1;
    this.state.currentAuction = null;
    this.state.clueResultsThisRound = [];

    this.eventLog.add(
      round,
      GAME_PHASES.ROUND_SETUP,
      "ROUND_SETUP",
      `Vòng ${round}/${this.state.totalRounds}: Phát hành ${this.state.roundClues.length} manh mối mới về Secret Box.`
    );

    this.state.phase = GAME_PHASES.PUBLIC_INFORMATION;
    this.eventLog.add(
      round,
      GAME_PHASES.PUBLIC_INFORMATION,
      "PUBLIC_INFO",
      `Sẵn sàng đấu giá manh mối Vòng ${round}.`
    );
  }

  _startClueAuction(clueIndex) {
    this.state.currentClueIndex = clueIndex;
    const clue = this.state.roundClues[clueIndex];
    this.state.phase = GAME_PHASES.CLUE_AUCTION;

    this.state.currentAuction = AuctionEngine.createAuction({
      kind: "CLUE",
      itemId: clue.id,
      itemLabel: `Manh mối #${clueIndex + 1}: ${clue.title}`,
      startingPrice: GAME_CONFIG.clueAuction.startingPrice,
      minIncrement: GAME_CONFIG.clueAuction.minIncrement,
      players: this.state.players,
      turnOffset: (this.state.currentRound - 1 + clueIndex) % this.state.players.length
    });

    this.eventLog.add(
      this.state.currentRound,
      GAME_PHASES.CLUE_AUCTION,
      "AUCTION_START",
      `Mở đấu giá ${this.state.currentAuction.itemLabel} (Khởi điểm: ${GAME_CONFIG.clueAuction.startingPrice} xu).`
    );

    if (this.state.currentAuction.status !== "IN_PROGRESS") {
      this._finalizeCurrentAuction();
    }
  }

  _startWarehouseAuction() {
    this.state.phase = GAME_PHASES.WAREHOUSE_AUCTION;
    this.state.currentAuction = AuctionEngine.createAuction({
      kind: "WAREHOUSE",
      itemId: `WH-R${this.state.currentRound}`,
      itemLabel: `Kho Hàng Bí Mật #${this.state.currentRound}`,
      startingPrice: GAME_CONFIG.warehouseAuction.startingPrice,
      minIncrement: GAME_CONFIG.warehouseAuction.minIncrement,
      players: this.state.players,
      turnOffset: (this.state.currentRound - 1) % this.state.players.length
    });

    this.eventLog.add(
      this.state.currentRound,
      GAME_PHASES.WAREHOUSE_AUCTION,
      "AUCTION_START",
      `Mở đấu giá Kho Hàng #${this.state.currentRound} (Khởi điểm: ${GAME_CONFIG.warehouseAuction.startingPrice} xu).`
    );

    if (this.state.currentAuction.status !== "IN_PROGRESS") {
      this._finalizeCurrentAuction();
    }
  }

  /**
   * Advance exactly ONE atomic action (one bid/pass or one phase transition).
   * Ideal for step-by-step classroom presentation.
   */
  stepAction() {
    const phase = this.state.phase;

    if (phase === GAME_PHASES.IDLE) {
      this.startGame();
      return { moved: true, phase: this.state.phase };
    }

    if (phase === GAME_PHASES.GAME_OVER) {
      return { moved: false, phase: GAME_PHASES.GAME_OVER };
    }

    if (phase === GAME_PHASES.PUBLIC_INFORMATION) {
      if (this.state.roundClues.length > 0) {
        this._startClueAuction(0);
      } else {
        this._startWarehouseAuction();
      }
      return { moved: true, phase: this.state.phase };
    }

    if (phase === GAME_PHASES.CLUE_AUCTION || phase === GAME_PHASES.WAREHOUSE_AUCTION) {
      const auc = this.state.currentAuction;
      if (!auc || auc.status !== "IN_PROGRESS") {
        this._finalizeCurrentAuction();
        return { moved: true, phase: this.state.phase };
      }

      const bidderId = AuctionEngine.getCurrentBidderId(auc);
      const player = this.state.getPlayer(bidderId);
      const agent = this.agentsById[bidderId];

      const obs =
        phase === GAME_PHASES.CLUE_AUCTION
          ? ObservationBuilder.forClueAuction(this.state, bidderId)
          : ObservationBuilder.forWarehouseAuction(this.state, bidderId);

      let rawAction;
      try {
        rawAction =
          phase === GAME_PHASES.CLUE_AUCTION
            ? agent.decideClueBid(obs)
            : agent.decideWarehouseBid(obs);
      } catch (err) {
        rawAction = { type: "PASS" };
        this.eventLog.add(this.state.currentRound, phase, "ERROR", `${player.name} lỗi hàm quyết định: ${err.message}`);
      }

      const result = AuctionEngine.applyAction(auc, bidderId, rawAction, player.budget);
      if (!result.wasValid) {
        this.eventLog.add(
          this.state.currentRound,
          phase,
          "INVALID_ACTION",
          `${player.name} gửi action không hợp lệ (${result.invalidReason}) -> tự động chuyển thành PASS.`
        );
      } else if (result.effectiveAction.type === "BID") {
        this.eventLog.add(
          this.state.currentRound,
          phase,
          "BID",
          `${player.name} trả giá ${result.effectiveAction.amount} xu.`
        );
      } else {
        this.eventLog.add(this.state.currentRound, phase, "PASS", `${player.name} bỏ cuộc (PASS).`);
      }

      // Eliminate any remaining bidders who can't afford the next minimum bid
      AuctionEngine.eliminateUnaffordable(auc, this.state.getBudgetsMap());

      if (auc.status !== "IN_PROGRESS") {
        this._finalizeCurrentAuction();
      }
      return { moved: true, phase: this.state.phase };
    }

    if (phase === GAME_PHASES.ROUND_RESULT) {
      if (this.state.currentRound < this.state.totalRounds) {
        this._setupNextRound();
      } else {
        this._finishGame();
      }
      return { moved: true, phase: this.state.phase };
    }

    return { moved: false, phase: this.state.phase };
  }

  /**
   * Advance until the current phase changes (or game ends).
   */
  stepPhase() {
    if (this.state.phase === GAME_PHASES.GAME_OVER) return;
    const startPhase = this.state.phase;
    const startClueIdx = this.state.currentClueIndex;
    let guard = 0;

    while (guard < 200) {
      guard++;
      const res = this.stepAction();
      if (!res.moved) break;
      if (this.state.phase !== startPhase) break;
      if (startPhase === GAME_PHASES.CLUE_AUCTION && this.state.currentClueIndex !== startClueIdx) {
        break;
      }
    }
  }

  _finalizeCurrentAuction() {
    const auc = this.state.currentAuction;
    const round = this.state.currentRound;

    if (auc.kind === "CLUE") {
      const clue = this.state.roundClues[this.state.currentClueIndex];
      if (auc.status === "SOLD" && auc.winnerId) {
        const winner = this.state.getPlayer(auc.winnerId);
        winner.budget -= auc.finalPrice;
        winner.totalClueSpent += auc.finalPrice;
        if (!winner.privateCluesByRound[round]) winner.privateCluesByRound[round] = [];
        winner.privateCluesByRound[round].push({ ...clue, paid: auc.finalPrice });

        this.state.clueResultsThisRound.push({
          clueId: clue.id,
          title: clue.title,
          winnerId: winner.id,
          winnerName: winner.name,
          winnerColor: winner.color,
          paid: auc.finalPrice
        });
        this.eventLog.add(
          round,
          GAME_PHASES.CLUE_AUCTION,
          "CLUE_SOLD",
          `${winner.name} thắng ${auc.itemLabel} với giá ${auc.finalPrice} xu (nội dung giữ bí mật).`
        );
      } else {
        this.state.clueResultsThisRound.push({
          clueId: clue.id,
          title: clue.title,
          winnerId: null,
          winnerName: null,
          winnerColor: null,
          paid: 0
        });
        this.eventLog.add(round, GAME_PHASES.CLUE_AUCTION, "CLUE_UNSOLD", `Không ai mua ${auc.itemLabel}.`);
      }

      this.state.computeStandings();

      // Next clue in round, OR next Clue Round (1..4), OR Final Secret Box Auction after Round 4!
      if (this.state.currentClueIndex + 1 < this.state.roundClues.length) {
        this._startClueAuction(this.state.currentClueIndex + 1);
      } else if (this.state.currentRound < this.state.totalRounds) {
        this._setupNextRound();
      } else {
        this._startWarehouseAuction();
      }
      return;
    }

    if (auc.kind === "WAREHOUSE") {
      const wh = this.state.secretWarehouse;
      let winnerId = null;
      let finalPrice = 0;

      if (auc.status === "SOLD" && auc.winnerId) {
        const winner = this.state.getPlayer(auc.winnerId);
        winner.budget -= auc.finalPrice;
        winner.totalWarehouseSpent += auc.finalPrice;
        winner.totalWarehouseValue += wh.totalValue;
        winner.wonWarehouses.push({
          round,
          paid: auc.finalPrice,
          actualValue: wh.totalValue,
          itemCount: wh.itemCount
        });
        winnerId = winner.id;
        finalPrice = auc.finalPrice;

        this.eventLog.add(
          round,
          GAME_PHASES.WAREHOUSE_AUCTION,
          "WAREHOUSE_SOLD",
          `${winner.name} thắng Secret Box với giá ${finalPrice} xu! (Giá trị thật: ${wh.totalValue} xu).`
        );
      } else {
        this.eventLog.add(
          round,
          GAME_PHASES.WAREHOUSE_AUCTION,
          "WAREHOUSE_UNSOLD",
          `Secret Box không có người mua (giá trị thật: ${wh.totalValue} xu).`
        );
      }

      const clueSpendMap = {};
      for (const p of this.state.players) {
        clueSpendMap[p.id] = p.totalClueSpent;
      }

      const playerSummaries = this.state.players.map((p) => {
        const clueCost = clueSpendMap[p.id];
        const whCost = p.id === winnerId ? finalPrice : 0;
        const gainedVal = p.id === winnerId ? wh.totalValue : 0;
        return {
          id: p.id,
          name: p.name,
          clueCost,
          warehouseCost: whCost,
          gainedValue: gainedVal,
          roundProfit: gainedVal - whCost - clueCost,
          remainingBudget: p.budget
        };
      });

      const roundResult = {
        round,
        warehouse: wh,
        winnerId,
        finalPrice,
        playerSummaries
      };

      this.state.roundHistory.push(roundResult);
      this.state.phase = GAME_PHASES.ROUND_RESULT;
      this.state.computeStandings();

      for (const p of this.state.players) {
        this.agentsById[p.id].onRoundEnd(ObservationBuilder.forRoundEnd(roundResult));
      }
    }
  }

  _finishGame() {
    this.state.phase = GAME_PHASES.GAME_OVER;
    const standings = this.state.computeStandings();
    const obs = ObservationBuilder.forGameEnd(standings);
    for (const p of this.state.players) {
      this.agentsById[p.id].onGameEnd(obs);
    }
    this.eventLog.add(
      this.state.currentRound,
      GAME_PHASES.GAME_OVER,
      "GAME_OVER",
      `Kết thúc trận đấu! Quán quân: ${standings[0].name} (${standings[0].totalWealth} tổng tài sản).`
    );
  }

  exportMatchJSON() {
    return {
      seed: this.seed,
      config: {
        totalRounds: this.state.totalRounds,
        initialBudget: GAME_CONFIG.initialBudget
      },
      standings: this.state.standings,
      roundHistory: this.state.roundHistory,
      eventLog: this.eventLog.getAll()
    };
  }
}

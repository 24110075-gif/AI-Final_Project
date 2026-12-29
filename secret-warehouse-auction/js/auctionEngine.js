/**
 * Shared Ascending-Bid Auction Engine (used for both Clue Auctions & Warehouse Auctions).
 */

export class AuctionEngine {
  /**
   * Create a new auction session.
   * @param {Object} opts
   * @param {string} opts.kind - "CLUE" | "WAREHOUSE"
   * @param {string} opts.itemId
   * @param {string} opts.itemLabel
   * @param {number} opts.startingPrice
   * @param {number} opts.minIncrement
   * @param {Array<Object>} opts.players - [{ id, budget }]
   * @param {number} opts.turnOffset - starting turn rotation index
   */
  static createAuction({ kind, itemId, itemLabel, startingPrice, minIncrement, players, turnOffset = 0 }) {
    const activeIds = [];
    const passedIds = [];

    for (const p of players) {
      if (p.budget >= startingPrice) {
        activeIds.push(p.id);
      } else {
        passedIds.push(p.id);
      }
    }

    const orderedPlayers = players.map((p) => p.id);
    const firstTurnIdx = turnOffset % orderedPlayers.length;

    const auction = {
      kind,
      itemId,
      itemLabel,
      startingPrice,
      minIncrement,
      currentPrice: 0,
      highestBidderId: null,
      activeIds,
      passedIds,
      turnOrder: orderedPlayers,
      turnPointer: firstTurnIdx,
      bidHistory: [],
      status: "IN_PROGRESS", // IN_PROGRESS | SOLD | UNSOLD
      winnerId: null,
      finalPrice: 0
    };

    // If 0 active players can afford startingPrice, finish immediately
    if (auction.activeIds.length === 0) {
      auction.status = "UNSOLD";
      return auction;
    }

    // Advance pointer to first active player
    this._advanceToNextActive(auction);
    return auction;
  }

  static getCurrentBidderId(auction) {
    if (auction.status !== "IN_PROGRESS") return null;
    return auction.turnOrder[auction.turnPointer] || null;
  }

  static getMinRequiredBid(auction) {
    if (auction.highestBidderId === null) {
      return auction.startingPrice;
    }
    return auction.currentPrice + auction.minIncrement;
  }

  static validateAction(auction, agentId, action, agentBudget) {
    if (auction.status !== "IN_PROGRESS") {
      return { valid: false, reason: "Phiên đấu giá đã kết thúc." };
    }
    if (this.getCurrentBidderId(auction) !== agentId) {
      return { valid: false, reason: "Chưa tới lượt của agent." };
    }
    if (!action || typeof action !== "object") {
      return { valid: false, reason: "Action không hợp lệ (null/non-object)." };
    }
    if (action.type === "PASS") {
      return { valid: true, normalized: { type: "PASS" } };
    }
    if (action.type === "BID") {
      const amount = Number(action.amount);
      const minBid = this.getMinRequiredBid(auction);
      if (!Number.isFinite(amount) || !Number.isInteger(amount)) {
        return { valid: false, reason: "Số tiền BID phải là số nguyên." };
      }
      if (amount < minBid) {
        return { valid: false, reason: `Giá ${amount} thấp hơn mức tối thiểu ${minBid}.` };
      }
      if (amount > agentBudget) {
        return { valid: false, reason: `Giá ${amount} vượt quá ngân sách ${agentBudget}.` };
      }
      return { valid: true, normalized: { type: "BID", amount } };
    }
    return { valid: false, reason: `Loại action không hợp lệ: ${action.type}` };
  }

  static applyAction(auction, agentId, action, agentBudget) {
    const check = this.validateAction(auction, agentId, action, agentBudget);
    const effective = check.valid ? check.normalized : { type: "PASS" };

    if (effective.type === "BID") {
      auction.currentPrice = effective.amount;
      auction.highestBidderId = agentId;
      auction.bidHistory.push({ agentId, type: "BID", amount: effective.amount });

      // Remove other active players who can no longer afford the next minimum bid
      const nextMin = auction.currentPrice + auction.minIncrement;
      // Note: budget check for remaining opponents happens in engine when advancing
      this._checkWinOrAdvance(auction, nextMin);
    } else {
      // PASS: remove from activeIds and add to passedIds
      auction.activeIds = auction.activeIds.filter((id) => id !== agentId);
      if (!auction.passedIds.includes(agentId)) {
        auction.passedIds.push(agentId);
      }
      auction.bidHistory.push({ agentId, type: "PASS", amount: 0 });
      this._checkWinOrAdvance(auction);
    }

    return {
      wasValid: check.valid,
      invalidReason: check.reason || null,
      effectiveAction: effective
    };
  }

  static eliminateUnaffordable(auction, budgetsById) {
    if (auction.status !== "IN_PROGRESS") return;
    const minReq = this.getMinRequiredBid(auction);
    const stillActive = [];
    for (const id of auction.activeIds) {
      if (id === auction.highestBidderId || (budgetsById[id] || 0) >= minReq) {
        stillActive.push(id);
      } else {
        if (!auction.passedIds.includes(id)) auction.passedIds.push(id);
      }
    }
    auction.activeIds = stillActive;
    this._checkWinOrAdvance(auction);
  }

  static _checkWinOrAdvance(auction) {
    // Case 1: Only 1 active player left AND that player already placed the highest bid -> immediate win!
    if (auction.activeIds.length === 1 && auction.highestBidderId === auction.activeIds[0]) {
      auction.status = "SOLD";
      auction.winnerId = auction.highestBidderId;
      auction.finalPrice = auction.currentPrice;
      return;
    }

    // Case 2: 0 active players left
    if (auction.activeIds.length === 0) {
      if (auction.highestBidderId !== null) {
        auction.status = "SOLD";
        auction.winnerId = auction.highestBidderId;
        auction.finalPrice = auction.currentPrice;
      } else {
        auction.status = "UNSOLD";
      }
      return;
    }

    // Case 3: Still >= 1 active player (e.g. 1 active player who hasn't bid yet, or >= 2 active players)
    this._advanceToNextActive(auction);
  }

  static _advanceToNextActive(auction) {
    const n = auction.turnOrder.length;
    for (let step = 1; step <= n; step++) {
      const idx = (auction.turnPointer + step) % n;
      const candidate = auction.turnOrder[idx];
      if (auction.activeIds.includes(candidate)) {
        auction.turnPointer = idx;
        return;
      }
    }
  }
}

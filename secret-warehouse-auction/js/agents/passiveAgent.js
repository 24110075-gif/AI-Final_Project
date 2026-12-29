/**
 * Sample Passive Agent: bids up to a fixed static cap, then passes.
 * Used purely for engine testing — NO search or tactical optimization.
 */
import { Agent } from "../agentInterface.js";

export class PassiveAgent extends Agent {
  constructor(id, config = {}) {
    super(id, {
      name: "Agent Beta (Passive)",
      clueCap: 50,
      warehouseCap: 260,
      ...config
    });
  }

  _bidUpToCap(observation, cap) {
    const { myBudget, auction } = observation;
    const minBid = auction.minRequiredBid;
    if (minBid <= cap && minBid <= myBudget) {
      return { type: "BID", amount: minBid };
    }
    return { type: "PASS" };
  }

  decideClueBid(observation) {
    return this._bidUpToCap(observation, this.config.clueCap);
  }

  decideWarehouseBid(observation) {
    return this._bidUpToCap(observation, this.config.warehouseCap);
  }
}

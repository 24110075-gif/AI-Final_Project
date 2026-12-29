/**
 * Sample Test Agent: follows fixed deterministic rules to test edge cases
 * (including optional invalid action testing when configured).
 */
import { Agent } from "../agentInterface.js";

export class TestAgent extends Agent {
  constructor(id, config = {}) {
    super(id, {
      name: "Agent Gamma (Test)",
      alwaysPassClues: false,
      warehouseCap: 340,
      ...config
    });
  }

  decideClueBid(observation) {
    if (this.config.alwaysPassClues) {
      return { type: "PASS" };
    }
    const minBid = observation.auction.minRequiredBid;
    if (observation.clueIndex === 0 && minBid <= 60 && minBid <= observation.myBudget) {
      return { type: "BID", amount: minBid };
    }
    return { type: "PASS" };
  }

  decideWarehouseBid(observation) {
    const minBid = observation.auction.minRequiredBid;
    if (minBid <= this.config.warehouseCap && minBid <= observation.myBudget) {
      return { type: "BID", amount: minBid };
    }
    return { type: "PASS" };
  }
}

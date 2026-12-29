/**
 * Sample Random Agent: picks uniformly among valid BID / PASS actions.
 * Used purely for engine testing — NO search or tactical optimization.
 */
import { Agent } from "../agentInterface.js";

export class RandomAgent extends Agent {
  constructor(id, config = {}) {
    super(id, { name: "Agent Alpha (Random)", ...config });
  }

  _pickRandom(observation, bidProbability = 0.55, maxStepMultiplier = 2) {
    const { myBudget, auction } = observation;
    const minBid = auction.minRequiredBid;
    if (myBudget < minBid) {
      return { type: "PASS" };
    }
    if (Math.random() > bidProbability) {
      return { type: "PASS" };
    }
    const maxAffordableStep = Math.floor((myBudget - minBid) / auction.minIncrement);
    const steps = Math.min(maxAffordableStep, Math.floor(Math.random() * (maxStepMultiplier + 1)));
    return {
      type: "BID",
      amount: minBid + steps * auction.minIncrement
    };
  }

  decideClueBid(observation) {
    return this._pickRandom(observation, 0.45, 1);
  }

  decideWarehouseBid(observation) {
    return this._pickRandom(observation, 0.65, 2);
  }
}

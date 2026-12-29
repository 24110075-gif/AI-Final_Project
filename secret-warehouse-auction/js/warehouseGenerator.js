/**
 * Warehouse Generator: builds secret warehouse inventory (5-10 items)
 * and packs them onto a 6x8 visual grid (matching the reference layout).
 */
import { CATEGORIES, GAME_CONFIG, ITEM_TEMPLATES, RARITIES } from "./config.js";

const RARITY_SHAPES = {
  common: { w: 1, h: 1 },
  rare: { w: 2, h: 1 },
  epic: { w: 2, h: 2 },
  legendary: { w: 2, h: 2 }
};

export class WarehouseGenerator {
  static _pickWeightedRarity(rng) {
    const total = RARITIES.reduce((s, r) => s + r.weight, 0);
    let roll = rng.next() * total;
    for (const r of RARITIES) {
      roll -= r.weight;
      if (roll <= 0) return r;
    }
    return RARITIES[0];
  }

  static _placeOnGrid(grid, rows, cols, w, h, rng) {
    const candidates = [];
    for (let r = 0; r <= rows - h; r++) {
      for (let c = 0; c <= cols - w; c++) {
        let fits = true;
        for (let dr = 0; dr < h && fits; dr++) {
          for (let dc = 0; dc < w; dc++) {
            if (grid[r + dr][c + dc]) {
              fits = false;
              break;
            }
          }
        }
        if (fits) candidates.push({ r, c });
      }
    }
    if (candidates.length === 0) return null;
    const chosen = rng.pick(candidates);
    for (let dr = 0; dr < h; dr++) {
      for (let dc = 0; dc < w; dc++) {
        grid[chosen.r + dr][chosen.c + dc] = true;
      }
    }
    return chosen;
  }

  static generate(roundNumber, rng) {
    const rows = GAME_CONFIG.warehouseGridRows;
    const cols = GAME_CONFIG.warehouseGridCols;
    const grid = Array.from({ length: rows }, () => Array(cols).fill(false));

    const count = rng.int(GAME_CONFIG.minItemsPerWarehouse, GAME_CONFIG.maxItemsPerWarehouse);
    const items = [];

    for (let i = 0; i < count; i++) {
      const category = rng.pick(CATEGORIES);
      const rarity = this._pickWeightedRarity(rng);
      const names = ITEM_TEMPLATES[category.id][rarity.id];
      const name = rng.pick(names);

      const variance = 0.9 + rng.next() * 0.25;
      const value = Math.round((rarity.baseValue * category.multiplier * variance) / 5) * 5;

      let shape = RARITY_SHAPES[rarity.id] || { w: 1, h: 1 };
      let pos = this._placeOnGrid(grid, rows, cols, shape.w, shape.h, rng);
      if (!pos) {
        shape = { w: 1, h: 1 };
        pos = this._placeOnGrid(grid, rows, cols, 1, 1, rng);
      }
      if (!pos) break; // grid full

      items.push({
        id: `R${roundNumber}-I${i + 1}`,
        name,
        categoryId: category.id,
        categoryName: category.name,
        categoryIcon: category.icon,
        rarityId: rarity.id,
        rarityName: rarity.name,
        rarityColor: rarity.color,
        value,
        row: pos.r,
        col: pos.c,
        w: shape.w,
        h: shape.h
      });
    }

    const totalValue = items.reduce((sum, item) => sum + item.value, 0);
    // Reference range shown above the grid (broad public estimate)
    const refLow = Math.max(80, Math.floor((totalValue * 0.6) / 10) * 10);
    const refHigh = Math.ceil((totalValue * 1.45) / 10) * 10;

    return {
      round: roundNumber,
      rows,
      cols,
      items,
      itemCount: items.length,
      totalValue,
      refRange: { low: refLow, high: refHigh }
    };
  }
}

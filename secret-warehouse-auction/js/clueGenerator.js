/**
 * Clue Generator: produces strictly truthful Public Info & 3 Clues per round
 * across 4 Clue-Gathering Rounds for the single Secret Box.
 */
import { CATEGORIES } from "./config.js";

export class ClueGenerator {
  static generatePublicInfo(warehouse, rng) {
    const items = warehouse.items;
    const facts = [];

    facts.push({
      key: "item_count",
      label: "Số lượng sản phẩm",
      text: `Secret Box chứa chính xác ${items.length} sản phẩm.`
    });

    const hasHighTier = items.some((i) => i.rarityId === "epic" || i.rarityId === "legendary");
    facts.push({
      key: "high_tier_presence",
      label: "Hàng cao cấp",
      text: hasHighTier
        ? "Secret Box có ít nhất 1 sản phẩm cấp Epic hoặc Legendary."
        : "Secret Box KHÔNG có sản phẩm cấp Epic hoặc Legendary."
    });

    const countsByCat = {};
    for (const c of CATEGORIES) countsByCat[c.id] = 0;
    for (const item of items) countsByCat[item.categoryId]++;

    const sortedCats = Object.entries(countsByCat).sort((a, b) => b[1] - a[1]);
    const topCat = CATEGORIES.find((c) => c.id === sortedCats[0][0]);
    if (rng.next() < 0.55) {
      facts.push({
        key: "dominant_category",
        label: "Nhóm chiếm ưu thế",
        text: `Nhóm nhiều nhất: ${topCat.icon} ${topCat.name} (${sortedCats[0][1]} món).`
      });
    } else {
      const presentCats = CATEGORIES.filter((c) => countsByCat[c.id] > 0);
      const chosen = rng.pick(presentCats);
      const catItems = items.filter((i) => i.categoryId === chosen.id);
      const avg = Math.round(catItems.reduce((s, i) => s + i.value, 0) / catItems.length);
      facts.push({
        key: "category_avg",
        label: "Giá TB theo nhóm",
        text: `Giá TB nhóm ${chosen.icon} ${chosen.name}: ~${avg} xu.`
      });
    }

    return facts;
  }

  static generatePrivateClues(warehouse, rng, roundNumber = 1, revealedItemIds = new Set()) {
    const items = warehouse.items;
    const total = warehouse.totalValue;

    const unrevealed = rng.shuffle(items.filter((i) => !revealedItemIds.has(i.id)));
    const poolItems = unrevealed.length >= 2 ? unrevealed : rng.shuffle(items);
    const revealA = poolItems[0];
    const revealB = poolItems[1] || poolItems[0];

    const legendCount = items.filter((i) => i.rarityId === "legendary").length;
    const epicCount = items.filter((i) => i.rarityId === "epic").length;
    const rareCount = items.filter((i) => i.rarityId === "rare").length;
    const mostExpensive = [...items].sort((a, b) => b.value - a.value)[0];
    const cat = CATEGORIES[(roundNumber - 1) % CATEGORIES.length];
    const catCount = items.filter((i) => i.categoryId === cat.id).length;

    const lowBound = Math.max(50, Math.floor((total * 0.88) / 10) * 10);
    const highBound = Math.ceil((total * 1.12) / 10) * 10;

    const slot1 = {
      type: "reveal_item",
      title: "Soi 1 vật phẩm (Phẩm chất & Loại)",
      offerText: "Hiển thị ngẫu nhiên phẩm chất và phân loại của 1 vật phẩm.",
      text: `Vật phẩm tại ô (${revealA.row + 1},${revealA.col + 1}): ${revealA.categoryIcon} ${revealA.categoryName} — Phẩm chất ${revealA.rarityName}.`,
      meta: {
        revealedItemId: revealA.id,
        row: revealA.row,
        col: revealA.col,
        w: revealA.w,
        h: revealA.h,
        rarityId: revealA.rarityId,
        rarityName: revealA.rarityName,
        rarityColor: revealA.rarityColor,
        categoryId: revealA.categoryId,
        categoryIcon: revealA.categoryIcon
      }
    };

    const slot2Options = [
      {
        type: "reveal_item",
        title: "Soi 1 vật phẩm (Vị trí & Phẩm chất)",
        offerText: "Hiển thị ngẫu nhiên vị trí, phẩm chất và phân loại của 1 vật phẩm.",
        text: `Vật phẩm tại ô (${revealB.row + 1},${revealB.col + 1}): ${revealB.categoryIcon} ${revealB.categoryName} — Phẩm chất ${revealB.rarityName}.`,
        meta: {
          revealedItemId: revealB.id,
          row: revealB.row,
          col: revealB.col,
          w: revealB.w,
          h: revealB.h,
          rarityId: revealB.rarityId,
          rarityName: revealB.rarityName,
          rarityColor: revealB.rarityColor,
          categoryId: revealB.categoryId,
          categoryIcon: revealB.categoryIcon
        }
      },
      {
        type: "value_range",
        title: "Ước lượng tổng giá trị (±12%)",
        offerText: "Khoảng giá trị thực tế chính xác (±12%) của Secret Box.",
        text: `Tổng giá trị thực tế của Secret Box nằm trong khoảng ${lowBound} – ${highBound} xu.`,
        meta: { lowBound, highBound }
      }
    ];

    const slot3Options = [
      {
        type: "legendary_count",
        title: "Tổng số lượng cấp Legendary",
        offerText: "Tổng số lượng tất cả vật phẩm cấp Legendary là ?.",
        text: `Secret Box có chính xác ${legendCount} sản phẩm cấp Legendary.`,
        meta: { legendCount }
      },
      {
        type: "epic_count",
        title: "Tổng số lượng cấp Epic",
        offerText: "Tổng số lượng tất cả vật phẩm cấp Epic là ?.",
        text: `Secret Box có chính xác ${epicCount} sản phẩm cấp Epic.`,
        meta: { epicCount }
      },
      {
        type: "rare_count",
        title: "Tổng số lượng cấp Rare",
        offerText: "Tổng số lượng tất cả vật phẩm cấp Rare là ?.",
        text: `Secret Box có chính xác ${rareCount} sản phẩm cấp Rare.`,
        meta: { rareCount }
      },
      {
        type: "category_count",
        title: `Số lượng nhóm ${cat.name}`,
        offerText: `Tổng số lượng vật phẩm thuộc nhóm ${cat.name} là ?.`,
        text: `Có đúng ${catCount} sản phẩm thuộc nhóm ${cat.icon} ${cat.name}.`,
        meta: { categoryId: cat.id, count: catCount }
      },
      {
        type: "top_item_category",
        title: "Vật phẩm giá trị cao nhất",
        offerText: "Tiết lộ nhóm và phẩm chất của vật phẩm giá trị cao nhất.",
        text: `Sản phẩm giá trị nhất: ${mostExpensive.categoryIcon} ${mostExpensive.categoryName} (${mostExpensive.rarityName}).`,
        meta: { categoryId: mostExpensive.categoryId, rarityId: mostExpensive.rarityId }
      }
    ];

    const picked = [
      slot1,
      slot2Options[roundNumber % 2],
      slot3Options[(roundNumber - 1) % slot3Options.length]
    ];

    return picked.map((c, idx) => ({
      id: `R${roundNumber}-C${idx + 1}`,
      round: roundNumber,
      slotNumber: idx + 1,
      ...c
    }));
  }
}

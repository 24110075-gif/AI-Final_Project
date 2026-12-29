/**
 * Configuration & Seeded PRNG for Secret Warehouse Auction
 * All game parameters, item categories, rarities, and auction rules live here.
 */

export const GAME_CONFIG = {
  totalRounds: 4,
  initialBudget: 1000,
  defaultSeed: 202604,
  minItemsPerWarehouse: 5,
  maxItemsPerWarehouse: 10,
  warehouseGridRows: 6,
  warehouseGridCols: 8,
  cluesPerRoundMin: 3,
  cluesPerRoundMax: 3,
  clueAuction: {
    startingPrice: 30,
    minIncrement: 10
  },
  warehouseAuction: {
    startingPrice: 120,
    minIncrement: 20
  },
  speedsMs: {
    "0.5x": 1400,
    "1x": 800,
    "2x": 400,
    "4x": 150
  }
};

export const CATEGORIES = [
  { id: "jewelry", name: "Trang sức", multiplier: 1.25, icon: "💎" },
  { id: "weapons", name: "Vũ khí", multiplier: 1.15, icon: "⚔️" },
  { id: "equipment", name: "Thiết bị", multiplier: 1.0, icon: "⚙️" },
  { id: "artifacts", name: "Cổ vật", multiplier: 1.35, icon: "🏺" }
];

export const RARITIES = [
  { id: "common", name: "Common", baseValue: 35, weight: 45, color: "#94a3b8" },
  { id: "rare", name: "Rare", baseValue: 80, weight: 30, color: "#38bdf8" },
  { id: "epic", name: "Epic", baseValue: 165, weight: 17, color: "#c084fc" },
  { id: "legendary", name: "Legendary", baseValue: 320, weight: 8, color: "#fbbf24" }
];

export const ITEM_TEMPLATES = {
  jewelry: {
    common: ["Nhẫn Bạc Cũ", "Vòng Cổ Đồng", "Khuyên Tai Thủy Tinh"],
    rare: ["Dây Chuyền Ngọc Bích", "Vòng Tay Thạch Anh", "Ghìm Cài Ruby Nhỏ"],
    epic: ["Vương Miện Bạc Cổ", "Chuỗi Ngọc Trai Đen", "Mặt Dây Kim Cương Thô"],
    legendary: ["Vương Miện Hoàng Gia", "Trái Tim Đại Dương"]
  },
  weapons: {
    common: ["Dao Găm Rỉ", "Gậy Sắt Ngắn", "Cung Gỗ Tập Bắn"],
    rare: ["Kiếm Thép Rèn", "Nỏ Săn Tầm Xa", "Rìu Chiến Bạc"],
    epic: ["Trường Kiếm Runic", "Súng Lục Hơi Nước", "Thương Hợp Kim Titan"],
    legendary: ["Thanh Kiếm Nhật Quang", "Hỏa Pháo Cổ Đại"]
  },
  equipment: {
    common: ["Đèn Pin Dã Chiến", "La Bàn Đồng", "Bộ Dụng Cụ Sửa Chữa"],
    rare: ["Ống Nhòm Hồng Ngoại", "Máy Đo Địa Chấn", "Bộ Giáp Sợi Carbon"],
    epic: ["Radar Xuyên Tường", "Lõi Năng Lượng Mini", "Drone Trinh Sát"],
    legendary: ["Bộ Giáp Lượng Tử", "Máy Quét Thời Không"]
  },
  artifacts: {
    common: ["Mảnh Gốm Cổ", "Đồng Xu La Mã", "Tượng Gỗ Nhỏ"],
    rare: ["Cuộn Giấy Da Bí Ẩn", "Bình Trà Triều Minh", "Mặt Nạ Nghi Lễ"],
    epic: ["Tượng Nhân Sư Vàng", "Bản Đồ Kho Báu Cổ", "Chén Thánh Bạc"],
    legendary: ["Hộp Pandora Nguyên Bản", "Di Vật Mặt Trời"]
  }
};

/**
 * Deterministic Mulberry32 PRNG for reproducible matches.
 */
export class SeededRandom {
  constructor(seed = GAME_CONFIG.defaultSeed) {
    this.seed = (Number(seed) >>> 0) || 1;
    this.state = this.seed;
  }

  next() {
    let t = (this.state += 0x6D2B79F5);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }

  int(min, max) {
    return Math.floor(this.next() * (max - min + 1)) + min;
  }

  pick(arr) {
    return arr[Math.floor(this.next() * arr.length)];
  }

  shuffle(arr) {
    const copy = [...arr];
    for (let i = copy.length - 1; i > 0; i--) {
      const j = Math.floor(this.next() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }
}

"""
Cấu hình luật chơi, danh mục 44 vật phẩm, bước giá & bộ sinh số ngẫu nhiên theo Seed.
Giữ nguyên 100% thông số so với bản JS gốc (secret-warehouse-auction/js/config.js).
"""

GAME_CONFIG = {
    "total_rounds": 4,
    "initial_budget": 1000,
    "default_seed": 202604,
    "min_items_per_warehouse": 5,
    "max_items_per_warehouse": 10,
    "warehouse_grid_rows": 6,
    "warehouse_grid_cols": 8,
    "clues_per_round_min": 2,
    "clues_per_round_max": 2,
    "clue_refund_per_clue": 10,
    "non_participant_penalty": 50,
    "clue_auction": {
        "starting_price": 15,
        "min_increment": 5,
    },
    "warehouse_auction": {
        "starting_price": 120,
        "min_increment": 20,
    },
    "speeds_ms": {
        "0.5x": 1400,
        "1x": 800,
        "2x": 400,
        "4x": 150,
    },
}

CATEGORIES = [
    {"id": "jewelry", "name": "Trang sức", "multiplier": 1.25, "icon": "💎"},
    {"id": "weapons", "name": "Vũ khí", "multiplier": 1.15, "icon": "⚔️"},
    {"id": "equipment", "name": "Thiết bị", "multiplier": 1.0, "icon": "⚙️"},
    {"id": "artifacts", "name": "Cổ vật", "multiplier": 1.35, "icon": "🏺"},
]

RARITIES = [
    {"id": "common", "name": "Common", "base_value": 35, "weight": 45, "color": "#94a3b8"},
    {"id": "rare", "name": "Rare", "base_value": 80, "weight": 30, "color": "#38bdf8"},
    {"id": "epic", "name": "Epic", "base_value": 165, "weight": 17, "color": "#c084fc"},
    {"id": "legendary", "name": "Legendary", "base_value": 320, "weight": 8, "color": "#fbbf24"},
]

RARITY_SHAPES = {
    "common": {"w": 1, "h": 1},
    "rare": {"w": 2, "h": 1},
    "epic": {"w": 2, "h": 2},
    "legendary": {"w": 2, "h": 2},
}

ITEM_TEMPLATES = {
    "jewelry": {
        "common": ["Nhẫn Bạc Cũ", "Vòng Cổ Đồng", "Khuyên Tai Thủy Tinh"],
        "rare": ["Dây Chuyền Ngọc Bích", "Vòng Tay Thạch Anh", "Ghìm Cài Ruby Nhỏ"],
        "epic": ["Vương Miện Bạc Cổ", "Chuỗi Ngọc Trai Đen", "Mặt Dây Kim Cương Thô"],
        "legendary": ["Vương Miện Hoàng Gia", "Trái Tim Đại Dương"],
    },
    "weapons": {
        "common": ["Dao Găm Rỉ", "Gậy Sắt Ngắn", "Cung Gỗ Tập Bắn"],
        "rare": ["Kiếm Thép Rèn", "Nỏ Săn Tầm Xa", "Rìu Chiến Bạc"],
        "epic": ["Trường Kiếm Runic", "Súng Lục Hơi Nước", "Thương Hợp Kim Titan"],
        "legendary": ["Thanh Kiếm Nhật Quang", "Hỏa Pháo Cổ Đại"],
    },
    "equipment": {
        "common": ["Đèn Pin Dã Chiến", "La Bàn Đồng", "Bộ Dụng Cụ Sửa Chữa"],
        "rare": ["Ống Nhòm Hồng Ngoại", "Máy Đo Địa Chấn", "Bộ Giáp Sợi Carbon"],
        "epic": ["Radar Xuyên Tường", "Lõi Năng Lượng Mini", "Drone Trinh Sát"],
        "legendary": ["Bộ Giáp Lượng Tử", "Máy Quét Thời Không"],
    },
    "artifacts": {
        "common": ["Mảnh Gốm Cổ", "Đồng Xu La Mã", "Tượng Gỗ Nhỏ"],
        "rare": ["Cuộn Giấy Da Bí Ẩn", "Bình Trà Triều Minh", "Mặt Nạ Nghi Lễ"],
        "epic": ["Tượng Nhân Sư Vàng", "Bản Đồ Kho Báu Cổ", "Chén Thánh Bạc"],
        "legendary": ["Hộp Pandora Nguyên Bản", "Di Vật Mặt Trời"],
    },
}


class SeededRandom:
    """PRNG Mulberry32 tái lập giống hệt bản JS để so sánh công bằng theo Seed."""

    def __init__(self, seed: int = None):
        if seed is None:
            seed = GAME_CONFIG["default_seed"]
        self.seed = (int(seed) & 0xFFFFFFFF) or 1
        self.state = self.seed

    def next(self) -> float:
        self.state = (self.state + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.state
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        u = ((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF
        t = (t ^ ((u + t) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

    def randint(self, lo: int, hi: int) -> int:
        return int(self.next() * (hi - lo + 1)) + lo

    def pick(self, arr):
        return arr[int(self.next() * len(arr))]

    def shuffle(self, arr):
        copy = list(arr)
        for i in range(len(copy) - 1, 0, -1):
            j = int(self.next() * (i + 1))
            copy[i], copy[j] = copy[j], copy[i]
        return copy

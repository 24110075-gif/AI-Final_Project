# Secret Warehouse Auction (Python Flask)

Nền tảng game chiến thuật đấu giá kho hàng bí mật cho **3 AI Agents**, chuyển đổi sang **Python + Flask** nhưng **giữ nguyên 100% giao diện** từ bản JS gốc và tổ chức rõ **6 thư mục thuật toán × 3 file = 18 thuật toán**.

> **Lưu ý:** Thư mục bản JavaScript gốc (`../secret-warehouse-auction/`) vẫn được giữ nguyên để đối chiếu.

---

## 1. Cấu trúc thư mục (đã tinh giản)

```text
secret-warehouse-auction-py/
├── app.py                          # Server Flask + các API JSON điều khiển game
├── run_game.bat                    # Menu bật/tắt server & chạy test nhanh
├── requirements.txt                # flask>=3.0.0
├── test_and_benchmark.py           # Kiểm thử tự động (6/6) + benchmark nhiều Seed
├── README.md
│
├── core/                           # Toàn bộ lõi game & kết nối Agent
│   ├── config.py                   # Luật chơi, 44 vật phẩm, bước giá, SeededRandom
│   ├── game.py                     # State, sinh kho 6x8, sinh clue, đấu giá, GameEngine, log
│   └── agent.py                    # Agent chuẩn, ObservationBuilder, 3 bot mẫu, Registry & Preset
│
├── algorithms/                     # 6 NHÓM × 3 FILE = 18 THUẬT TOÁN
│   ├── uninformed/
│   │   ├── bfs.py                  # Phước Anh
│   │   ├── dfs.py                  # Thành
│   │   └── dls.py                  # Tân
│   ├── informed/
│   │   ├── gbfs.py                 # Phước Anh
│   │   ├── astar.py                # Tân
│   │   └── rbfs.py                 # Thành
│   ├── local_search/
│   │   ├── hill_climbing.py        # Tân
│   │   ├── simulated_annealing.py  # Phước Anh
│   │   └── local_beam.py           # Thành
│   ├── csp/
│   │   ├── backtracking.py         # Tân
│   │   ├── forward_checking.py     # Phước Anh
│   │   └── ac3.py                  # Thành
│   ├── complex_env/
│   │   ├── and_or_search.py        # Tân
│   │   ├── belief_state_bfs.py     # Phước Anh
│   │   └── sensorless.py           # Thành
│   └── adversarial/
│       ├── minimax.py              # Thành
│       ├── alpha_beta.py           # Phước Anh
│       └── expectimax.py           # Tân
│
└── web/                            # Giao diện giữ nguyên (3 file phẳng)
    ├── index.html                  # Thêm thanh Preset + 3 dropdown chọn thuật toán
    ├── style.css
    └── app.js                      # Render giao diện + gọi API Flask
```

---

## 2. Cách chạy dự án

### Bước 1: Cài Flask (chỉ cần 1 lần)
```powershell
pip install -r requirements.txt
```

### Bước 2: Chạy server
- **Cách nhanh:** Bấm đúp `run_game.bat` → chọn **`1`**.
- **Cách terminal:**
```powershell
python app.py
```
Sau đó mở trình duyệt tại: **`http://localhost:5000`**.

### Bước 3: Chạy kiểm thử & benchmark (CLI)
```powershell
python test_and_benchmark.py
python test_and_benchmark.py --benchmark
```

---

## 3. Luật chơi thực tế (bám sát `core/game.py`)

- **3 AI Agents**, mỗi agent khởi đầu với **`1.000` xu**.
- Mỗi trận có **1 Secret Box duy nhất** (lưới **`6×8`**, chứa **`5–10` món đồ** thuộc 4 nhóm *Trang sức, Vũ khí, Thiết bị, Cổ vật* và 4 cấp *Common, Rare, Epic, Legendary*).
- **Trận đấu gồm 2 phần:**
  1. **`4` vòng đấu giá manh mối (`CLUE_AUCTION`):** mỗi vòng tung ra `3` manh mối riêng tư (khởi điểm `30` xu, bước tăng `+10`). Ai thắng trả tiền và **chỉ một mình bot đó đọc được nội dung**.
  2. **`1` phiên đấu giá Secret Box cuối (`WAREHOUSE_AUCTION`):** khởi điểm `120` xu, bước tăng `+20`. Ai đã `PASS` không được quay lại phiên đó.
- **Tính thắng thua:** Mở kho, **Tổng tài sản = Tiền mặt còn lại + Giá trị thật của kho (nếu thắng)**. Nếu hòa tổng tài sản, ai còn nhiều tiền mặt hơn sẽ thắng.

---

## 4. Phân chia thuật toán (Thành · Tân · Phước Anh)

Mỗi thành viên phụ trách **đúng 1 thuật toán ở cả 6 nhóm** (`6` file/người, không trùng lặp):

| Nhóm thuật toán | **Thành** | **Tân** | **Phước Anh** |
|---|---|---|---|
| **1. Uninformed Search** | `dfs.py` | `dls.py` | `bfs.py` |
| **2. Informed Search** | `rbfs.py` | `astar.py` | `gbfs.py` |
| **3. Local Search** | `local_beam.py` | `hill_climbing.py` | `simulated_annealing.py` |
| **4. CSP** | `ac3.py` | `backtracking.py` | `forward_checking.py` |
| **5. Complex Environment** | `sensorless.py` | `and_or_search.py` | `belief_state_bfs.py` |
| **6. Adversarial Search** | `minimax.py` | `expectimax.py` | `alpha_beta.py` |

---

## 5. Hướng dẫn từng thành viên gắn thuật toán

Chỉ cần mở đúng **6 file của mình** trong `algorithms/` và viết logic cho 2 hàm có sẵn:

```python
def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    # action: {"type": "BID", "amount": <int>} hoặc {"type": "PASS"}
    # metrics: {"nodesExpanded": 42, "reason": "Giải thích ngắn gọn hiển thị lên UI"}
    return action, metrics

def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return action, metrics
```

- **Không cần sửa `app.py`, `core/game.py`, hay `web/app.js`** — `core/agent.py` đã tự nạp toàn bộ 18 file vào 3 dropdown & thanh Preset trên giao diện.
- **So sánh công bằng:** Chọn cùng 1 **`Seed`** và dùng thanh **Preset nhanh** (ví dụ *So sánh Nhóm 4 — CSP*) để cả 3 thuật toán chạy trên đúng 1 hộp đồ và bộ manh mối.
- **Mẹo kiểm thử nhanh:** Chạy `python test_and_benchmark.py` sau mỗi lần sửa để chắc chắn không lỗi định dạng action hoặc rò rỉ thông tin bí mật.

> **Lưu ý hiện tại:** 18 file trong `algorithms/` đang ở trạng thái **khung chờ (`TODO`)** và tạm gọi `default_fallback_bid(...)` để toàn bộ giao diện & Preset chạy thông suốt ngay lập tức. Khi từng thành viên cài xong thuật toán, chỉ cần thay phần thân trong file đó.

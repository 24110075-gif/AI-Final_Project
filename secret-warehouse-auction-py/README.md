# Secret Warehouse Auction — Personal Desktop App (Python)

Ứng dụng **Desktop cá nhân** (chạy cục bộ bằng Python, không phải web công khai) mô phỏng game chiến thuật đấu giá kho hàng bí mật cho **3 AI Agents**, hỗ trợ **6 nhóm thuật toán × 3 file = 18 thuật toán**.

---

## 1. Cấu trúc thư mục

```text
secret-warehouse-auction-py/
├── app.py                          # Khởi chạy Desktop App + Flask API cục bộ
├── run_game.bat                    # Script bật/tắt nhanh ứng dụng
├── requirements.txt                # flask>=3.0.0
├── test_and_benchmark.py           # Bộ kiểm thử tự động (6/6) + benchmark nhiều Seed
├── README.md
│
├── core/                           # Lõi game & giao diện kết nối Agent
│   ├── config.py                   # Luật chơi, 44 vật phẩm, bước giá, hoàn tiền, phạt, SeededRandom
│   ├── game.py                     # State, sinh kho 6x8, sinh clue, đấu giá, GameEngine, log
│   └── agent.py                    # Agent chuẩn, ObservationBuilder, 3 bot mẫu, Registry & Preset
│
├── algorithms/                     # 6 NHÓM × 3 FILE = 18 THUẬT TOÁN
│   ├── uninformed/                 # bfs.py, dfs.py, dls.py
│   ├── informed/                   # gbfs.py, astar.py, rbfs.py
│   ├── local_search/               # hill_climbing.py, simulated_annealing.py, local_beam.py
│   ├── csp/                        # backtracking.py, forward_checking.py, ac3.py
│   ├── complex_env/                # and_or_search.py, belief_state_bfs.py, sensorless.py
│   └── adversarial/                # minimax.py, alpha_beta.py, expectimax.py
│
└── web/                            # Giao diện hiển thị trong cửa sổ Desktop App
    ├── index.html
    ├── style.css
    └── app.js
```

---

## 2. Cách chạy ứng dụng cá nhân

### Bước 1: Cài thư viện (chỉ cần 1 lần)
```powershell
pip install -r requirements.txt
```

### Bước 2: Mở ứng dụng
* **Cách nhanh:** Bấm đúp [run_game.bat](run_game.bat) → chọn **`1`**.
* **Cách terminal:**
```powershell
python app.py
```
Ứng dụng sẽ tự mở thành **cửa sổ Desktop App riêng** tại `http://127.0.0.1:5000` (dùng `--server-only` nếu chỉ muốn chạy nền).

### Bước 3: Chạy kiểm thử & benchmark (CLI)
```powershell
python test_and_benchmark.py
python test_and_benchmark.py --benchmark
```

---

## 3. Luật chơi & Cách tính người chiến thắng

* **Người chơi & Ngân sách:** **3 AI Agents**, mỗi Agent có **`1.000` xu** ban đầu.
* **Secret Box:** Mỗi trận sinh **1 Secret Box duy nhất** trên lưới **`6×8`**, chứa **`5–10` sản phẩm** thuộc 4 nhóm (*Trang sức, Vũ khí, Thiết bị, Cổ vật*) và 4 cấp độ (*Common, Rare, Epic, Legendary*).
* **4 Vòng Thu Thập Manh Mối (`CLUE_AUCTION` — Vòng 1 → 4):**
  1. **Manh mối đầu vòng riêng:** Đầu mỗi vòng, mỗi Agent được cấp miễn phí **1 manh mối khác nhau** (`0` xu) và chỉ mình Agent đó thấy.
  2. **Đấu giá `N - 1` manh mối (`2` manh mối/vòng):** Giá khởi điểm thấp (**`15` xu**, bước tăng **`+5` xu**). Vì chỉ có `2` manh mối đấu giá cho `3` người, luôn đảm bảo có ít nhất `1` người không giành được manh mối đấu giá trong vòng.
* **1 Phiên Đấu Giá Secret Box cuối trận (`WAREHOUSE_AUCTION`):**
  * Giá khởi điểm **`120` xu**, bước tăng **`+20` xu**. Người đã `PASS` không được quay lại phiên.
* **Thanh toán, Hoàn tiền & Phạt khi Secret Box được bán:**
  * **Người thắng hộp:** Trả giá đấu cuối cùng và nhận toàn bộ giá trị thực tế của Secret Box.
  * **Các người chơi còn lại có tham gia** (`bidsPlaced > 0` hoặc đã mua manh mối): Được **hoàn lại** `totalClueSpent + (tổng manh mối đang sở hữu × 10)` xu.
  * **Người chơi không tham gia** (`0` lần trả giá & `0` manh mối đã mua): Nhận `0` hoàn và bị trừ **`50` xu** (`non_participant_penalty`) để tránh đứng ngoài không làm gì vẫn thắng.
* **Điều kiện thắng:** Ai có **Tổng tài sản** (`Tiền mặt còn lại + Giá trị kho thắng được`) cao nhất sẽ thắng (hòa thì xét tiền mặt còn lại).

---

## 4. Phân chia thuật toán (Thành · Tân · Phước Anh)

| Nhóm thuật toán | **Thành** | **Tân** | **Phước Anh** |
|---|---|---|---|
| **1. Uninformed Search** | `dfs.py` | `dls.py` | `bfs.py` |
| **2. Informed Search** | `rbfs.py` | `astar.py` | `gbfs.py` |
| **3. Local Search** | `local_beam.py` | `hill_climbing.py` | `simulated_annealing.py` |
| **4. CSP** | `ac3.py` | `backtracking.py` | `forward_checking.py` |
| **5. Complex Environment** | `sensorless.py` | `and_or_search.py` | `belief_state_bfs.py` |
| **6. Adversarial Search** | `minimax.py` | `expectimax.py` | `alpha_beta.py` |

---

## 5. Hướng dẫn tích hợp thuật toán vào Agent

Mở đúng 6 file của bạn trong `algorithms/` và cài đặt 2 hàm:

```python
def decide_clue_bid(observation: dict) -> tuple[dict, dict]:
    # action: {"type": "BID", "amount": <int>} hoặc {"type": "PASS"}
    # metrics: {"nodesExpanded": 42, "reason": "Giải thích ngắn gọn hiển thị lên UI"}
    return action, metrics

def decide_warehouse_bid(observation: dict) -> tuple[dict, dict]:
    return action, metrics
```

# Secret Warehouse Auction — AI Course Project Foundation

Nền tảng game chiến thuật đấu giá kho hàng bí mật cho **3 AI Agents** thi đấu qua **4 vòng**, xây dựng bằng **HTML, CSS và JavaScript thuần (ES Modules)**.

---

## 1. Cấu trúc thư mục

```text
secret-warehouse-auction/
├── index.html                  # Giao diện chính (Dark Mode Dashboard)
├── README.md                   # Tài liệu hướng dẫn & tích hợp AI
├── css/
│   └── style.css               # Giao diện dark mode hiện đại
├── js/
│   ├── config.js               # Cấu hình game, hàng hóa, bước giá, SeededRandom
│   ├── state.js                # GameState & các trạng thái (IDLE -> GAME_OVER)
│   ├── warehouseGenerator.js   # Sinh kho bí mật (5-10 sản phẩm, 4 nhóm, 4 cấp)
│   ├── clueGenerator.js        # Sinh thông tin công khai & 2-3 manh mối chính xác
│   ├── auctionEngine.js        # Engine đấu giá tăng giá dùng chung (Clue & Warehouse)
│   ├── eventLog.js             # Ghi nhật ký & xuất JSON
│   ├── agentInterface.js       # Lớp Agent chuẩn & ObservationBuilder (cô lập thông tin)
│   ├── gameEngine.js           # State Machine điều phối vòng chơi & kiểm tra luật
│   ├── uiRenderer.js           # Render giao diện từ GameState
│   ├── gameController.js       # Điều khiển nút bấm, Auto Play, Speed, Export JSON
│   └── agents/
│       ├── randomAgent.js      # Agent mẫu ngẫu nhiên (kiểm thử)
│       ├── passiveAgent.js     # Agent mẫu thụ động (kiểm thử)
│       └── testAgent.js        # Agent mẫu cố định (kiểm thử)
└── tests/
    └── engineTest.js           # Bộ kiểm thử tự động Game Engine
```

---

## 2. Cách chạy dự án

Vì dự án dùng JavaScript ES Modules (`<script type="module">`), cần mở qua một local HTTP server (không mở trực tiếp `file://` để tránh lỗi CORS của trình duyệt):

**Cách 1 (Python có sẵn trên máy):**
```powershell
cd d:\AI\secret-warehouse-auction
python -m http.server 8080
```
Sau đó mở trình duyệt tại: `http://localhost:8080`

**Cách 2 (VS Code Live Server):**
Mở thư mục `secret-warehouse-auction` trong VS Code và bấm **Go Live** ở góc dưới bên phải.

---

## 3. Luật chơi tóm tắt

- **3 người chơi**, mỗi người có **1.000 xu**, thi đấu **4 vòng**.
- **Tổng tài sản cuối trận** = `Tiền còn lại + Tổng giá trị thực tế của các kho hàng đã mua`.
- **Luồng mỗi vòng:**
  1. `PUBLIC_INFORMATION`: Sinh kho bí mật (`5–10` sản phẩm thuộc 4 nhóm *Trang sức, Vũ khí, Thiết bị, Cổ vật* và 4 cấp *Common, Rare, Epic, Legendary*) và công bố thông tin chung.
  2. `CLUE_AUCTION`: Đấu giá `2–3` manh mối riêng tư. Người thắng trả tiền và chỉ mình họ thấy nội dung manh mối.
  3. `WAREHOUSE_AUCTION`: Đấu giá tăng giá kho hàng bí mật theo lượt (`BID` hoặc `PASS`). Người đã `PASS` không được quay lại phiên đó.
  4. `ROUND_RESULT`: Mở kho, tính lợi nhuận vòng = `Giá trị kho thắng - Giá mua kho - Tổng chi phí clue`.

---

## 4. Hướng dẫn 3 thành viên tích hợp AI Agent

Mỗi thành viên tạo một file mới trong `js/agents/` (ví dụ `member1Agent.js`) kế thừa lớp `Agent` từ `js/agentInterface.js`:

```javascript
import { Agent } from "../agentInterface.js";

export class Member1Agent extends Agent {
  constructor(id, config = {}) {
    super(id, { name: "Tên Agent của bạn", ...config });
  }

  onGameStart(observation) {
    // Khởi tạo dữ liệu đầu trận (ngân sách, đối thủ, bảng giá trị...)
  }

  decideClueBid(observation) {
    // Trả về { type: "BID", amount: observation.auction.minRequiredBid } hoặc { type: "PASS" }
    return { type: "PASS" };
  }

  decideWarehouseBid(observation) {
    // Phân tích publicInfo, myPrivateClues, auction và đối thủ để quyết định
    return { type: "PASS" };
  }

  onRoundEnd(result) {}
  onGameEnd(result) {}
}
```

Sau đó chỉ cần thay `RandomAgent` / `PassiveAgent` / `TestAgent` trong `js/gameController.js` bằng class Agent của 3 thành viên — **không cần sửa `gameEngine.js`**.

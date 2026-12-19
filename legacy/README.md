# legacy — 22 file vô nghiệm sau Harmony patch

Roblox thả bản Harmony patch. Mọi module bọc Luraph VM đời cũ trong đây không còn
compile được trên client hiện tại. Giữ làm tham chiếu lịch sử. Không nạp. Không dùng.

## Vì sao chết

Script obfuscated bằng Luraph v15.0–15.2 sinh bytecode gọi vào những thứ Harmony
patch đã đổi. Ngay khi `loadstring` chạm vào, VM tự kill. Không có bản vá phía
client — phải chờ tác giả gốc rebase lên VM mới.

## Danh sách

| File | Game | Trạng thái |
|---|---|---|
| `bs-main.lua` | BlockSpin | vô nghiệm |
| `bs-main-nokey.lua` | BlockSpin no-key | vô nghiệm |
| `bs-main-clean.lua` | BlockSpin đã cắt cổng | vô nghiệm |
| `gag2-nokey.lua` | Grow a Garden 2 | vô nghiệm |
| `gag2-clean.lua` | Grow a Garden 2 đã cắt cổng | vô nghiệm |
| `fisch-main-nokey.lua` | Fisch | vô nghiệm |
| `fisch-main-clean.lua` | Fisch đã cắt cổng | vô nghiệm |
| `fishit-main-nokey.lua` | Fish It | vô nghiệm |
| `fishit-main-clean.lua` | Fish It đã cắt cổng | vô nghiệm |
| `sailorpiece-main-nokey.lua` | Sailor Piece | vô nghiệm |
| `av-main-nokey.lua` | Anime Vanguards | vô nghiệm |
| `aa-main-nokey.lua` | Anime Adventures | vô nghiệm |
| `ad-main-nokey.lua` | Adopt Me | vô nghiệm |
| `cos-main-nokey.lua` | Creatures of Sonaria | vô nghiệm |
| `cos-main-clean.lua` | Creatures of Sonaria đã cắt cổng | vô nghiệm |
| `dr-main-nokey.lua` | Deepwoken | vô nghiệm |
| `kl-main-nokey.lua` | Kaizen | vô nghiệm |
| `main-nokey.lua` | dispatcher gốc | vô nghiệm |
| `bloxfruits-pvp-nokey.lua` | Blox Fruits PVP | vô nghiệm |
| `bloxfruits-farm-nokey.lua` | Blox Fruits farm | vô nghiệm |
| `hub-loader.lua` | loader đời cũ | vô nghiệm |
| `bf-features.md` | danh sách tính năng BF | tham chiếu |

`-clean` là bản đã bỏ cổng kiểm và telemetry trước Harmony. Vẫn vô nghiệm vì VM
gốc đã chết.

## Còn gì dùng được

Xem thư mục gốc repo — 8 module đang sống. `loader.lua` chỉ trỏ vào đó, không có
đường nào lạc vào thư mục này.

## Nếu muốn đọc ruột

`tools/hub_analyze.py` rút được luồng, cổng, handler từ bytecode. Không dịch ngược
được VM, nhưng đủ để hiểu nó gọi gì:

```bash
python3 tools/hub_analyze.py legacy/bs-main.lua
```

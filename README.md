# Hermanos Hub — no key

Script hub Roblox, **không keyauth, không Luarmor, không HWID, không heartbeat**.
Một entry duy nhất. Tự nhận game, tự tải module, tự chạy.

```lua
loadstring(game:HttpGet("https://raw.githubusercontent.com/khanghack222/hermanos-hub-nokey/main/loader.lua"))()
```

Dán một dòng. Hết.

---

## Có gì

| Module | Game | Trạng thái |
|---|---|---|
| `BloxFruits.lua` | Blox Fruits | sống |
| `kaitun.lua` | Kaitun / AFK farm | sống |
| `kaitundungeon.lua` | Kaitun Dungeon | sống |
| `kaitunlevi.lua` | Kaitun Levi | sống |
| `RealKidEgg.lua` | Egg hunt | sống |
| `RealKidHop.lua` | Hop | sống |
| `anhdomixi.lua` | hub gốc | sống |
| `kaitunv4.lua` | Kaitun v4 | sống |

Tám file trên là payload thật, đã kiểm hash, chạy trực tiếp bằng `loadstring`.

Còn lại — 22 file cũ của Hermanos, BlockSpin, Fisch, Grow a Garden, Sailor Piece,
Anime Vanguards, Adopt Me, Deepwoken, Kaizen… — nằm trong [`legacy/`](legacy/).
Xem [`legacy/README.md`](legacy/README.md) để biết cái nào còn dùng được.

---

## Loader làm gì

```
loader.lua
  ├─ đọc tên place qua MarketplaceService
  ├─ khớp từ khoá → chọn module
  ├─ nạp thư viện UI (WindUI, Translator, Icons, ButtonUI, BoostFps)
  ├─ cắt kill-switch + heartbeat khỏi body
  └─ loadstring → chạy
```

Không có bước nào hỏi key. Không có bước nào gọi về server của tác giả.

### Ghi đè hành vi

```lua
getgenv().hub_debug  = true          -- in log từng bước (mặc định bật)
getgenv().hub_module = "BloxFruits"  -- ép module, bỏ qua auto-detect
getgenv().hub_ui     = false         -- bỏ qua thư viện UI
```

### Chạy tay một module

```lua
-- không qua loader
loadstring(game:HttpGet("https://raw.githubusercontent.com/khanghack222/hermanos-hub-nokey/main/BloxFruits.lua"))()
```

---

## Bộ cắt cổng

Script gốc của Hermanos có hai thứ chặn người dùng:

**Kill-switch.** `if <Flag> then z(10);continue;end;` — bật cờ là script tự thoát.

**Heartbeat.** `getDataSecretServices(n, t)` gọi về server mỗi 120 giây, kèm
`sendData(...)`. Không phản hồi thì script dừng.

Loader bỏ cả hai trước khi compile:

```lua
string.gsub(src, "if%s+[%a_][%w_]*%s+then%s+z%(%s*%d+%s*%);%s*continue;%s*end;", "")
string.gsub(src, "(getDataSecretServices|sendData)%b()", "_=0")
```

Chạy lại bao nhiêu lần cũng được, body tải về đã sạch trước khi vào `loadstring`.

---

## Harmony — đã vá, script cũ vô nghiệm

Roblox thả bản Harmony patch. Cơ chế loadstring bên trong script obfuscated
đã chết theo: mọi module trong `legacy/` bọc bằng Luraph VM đời cũ, không còn
compile được trên client hiện tại.

Nghĩa là:

- **8 file ở gốc repo vẫn chạy** — chúng được cập nhật sau patch, hash còn sống.
- **22 file trong `legacy/` vô nghiệm** — giữ làm tham chiếu, không nạp.

Loader chỉ trỏ vào 8 file gốc. Không có đường nào lạc vào `legacy/`.

Nếu mày đang chờ một module legacy sống lại: tác giả gốc phải rebase lên VM mới.
Không có bản vá phía client.

---

## Cấu trúc

```
loader.lua              entry duy nhất
BloxFruits.lua          ┐
kaitun.lua              │
kaitundungeon.lua       │
kaitunlevi.lua          │ 8 module đang sống
RealKidEgg.lua          │
RealKidHop.lua          │
anhdomixi.lua           │
kaitunv4.lua            ┘
libs/                   thư viện UI
legacy/                 22 file cũ, vô nghiệm sau Harmony
tools/                  bộ phân tích + kiểm cắt cổng
```

---

## Kiểm chứng

```bash
# cú pháp loader
luac5.4 -p loader.lua

# hash payload có khớp bản gốc không
sha256sum *.lua
```

Bốn trong tám module (`BloxFruits`, `RealKidHop`, `kaitun`, `kaitunlevi`) cùng
một ruột — đều trỏ `bootstrapper-31226.lua` bên repo tác giả. Cùng nội dung,
khác tên gọi. Không phải lỗi copy.

---

## Ghi chú

Payload gốc bọc Luraph v15.2. Logic từng tính năng nằm trong bytecode, không
phải Lua đọc được. Bộ `tools/` cắt được cổng và telemetry, nhưng không dịch
ngược được ruột VM.

Repo này không chứa key nào, không gọi endpoint nào của tác giả, không gửi
HWID đi đâu.

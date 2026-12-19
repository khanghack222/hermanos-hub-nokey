"""strip_checks.py — bỏ phần kiểm tra khoá/cổng khỏi script Luraph của hub.

Cắt:
  * cổng kill-switch  : if HermanosDev then z(10);continue;end;
  * nhịp tim beacon   : getDataSecretServices(5,1);
  * mọi biến thể có tên gần giống (LicenseKey, checkkey, verify_key, ...)

Kiểm chứng: file ra phải qua được luau-analyze (không có SyntaxError).

Dùng: python strip_checks.py [src.lua] [dst.lua]
"""
import os
import re
import subprocess
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))

SRC = sys.argv[1] if len(sys.argv) > 1 else "hubkit/bs-main.lua"
DST = sys.argv[2] if len(sys.argv) > 2 else "hubkit/bs-main-clean.lua"

src = open(SRC, encoding="utf-8", errors="replace").read()
orig = src

RULES = [
    # cổng kill-switch: bỏ hẳn -> luồng chạy luôn
    ("gate HermanosDev", r'if\s+HermanosDev\s+then\s+z\(10\);continue;end;', ''),
    # nhịp tim 120 s: thay bằng phép gán vô hại
    ("heartbeat getDataSecretServices", r'getDataSecretServices\(\s*\d+\s*,\s*\d+\s*\);', '_=0;'),
    # các cổng tên khác nếu có
    ("gate LicenseKey", r'if\s+LicenseKey\s+then\s+z\(10\);continue;end;', ''),
    ("gate checkkey", r'if\s+checkkey\s+then\s+z\(10\);continue;end;', ''),
    ("gọi verify_key", r'verify_key\s*\([^)]*\);', ''),
    ("gọi checkLicense", r'checkLicense\s*\([^)]*\);', ''),
]

stats = []
for name, rx, rep in RULES:
    src, n = re.subn(rx, rep, src)
    stats.append((name, n))

open(DST, "w", encoding="utf-8").write(src)

print("=== %s -> %s ===" % (SRC, DST))
print("kích thước: %d -> %d b" % (len(orig), len(src)))
for name, n in stats:
    if n:
        print("  đã cắt: %-32s %d lần" % (name, n))
if not any(n for _, n in stats):
    print("  (không tìm thấy mẫu nào — file có thể đã sạch)")

# ---- kiểm chứng cú pháp ----
r = subprocess.run(["luau_bin/luau-analyze.exe", DST], capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
errs = [l for l in (r.stdout + r.stderr).splitlines() if "SyntaxError" in l]
print("\nkiểm cú pháp: %s" % ("OK, không có SyntaxError" if not errs else "LỖI"))
for e in errs[:5]:
    print("  " + e)

# ---- đếm lại ----
left = len(re.findall(r'HermanosDev|getDataSecretServices', src))
print("còn lại chuỗi kiểm tra: %d" % left)
print("\n-> %s" % DST)

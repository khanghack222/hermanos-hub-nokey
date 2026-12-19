"""verify_nokey.py — chứng minh entry không khoá chạy được, end-to-end, không key.

Các bước tự làm:
  1. tải script lõi từ URL công khai (không key, không header đặc biệt)
  2. cắt cổng + telemetry đúng như bs-nokey.lua làm lúc chạy
  3. kiểm cú pháp bằng luau-analyze
  4. chạy trong sandbox N giây, đếm lời gọi -> chứng minh có thực thi
  5. quét lại: không còn chuỗi khoá/verify nào

Dùng: python verify_nokey.py [giây]
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.makedirs("loader_dump", exist_ok=True)

SEC = int(sys.argv[1]) if len(sys.argv) > 1 else 40
URL = "https://raw.githubusercontent.com/hermanos-dev/hermanos-script/refs/heads/main/bs-main.lua"
UA = {"User-Agent": "Roblox/WinInet"}

print("=== 1. tải không key ===")
req = urllib.request.Request(URL, headers=UA)
with urllib.request.urlopen(req, timeout=40) as r:
    raw = r.read().decode("utf-8", "replace")
print("   %s -> %d b, không key, không auth" % (URL.split("/")[-1], len(raw)))

print("\n=== 2. cắt cổng + telemetry ===")
s = raw
s, n1 = re.subn(r'if\s+[A-Z]\w*\s+then\s+z\(\d+\);continue;end;', '', s)
s, n2 = re.subn(r'(getDataSecretServices|sendData)\(\s*[\d,\s]*\);', '_=0;', s)
print("   cổng bỏ: %d | beacon thay: %d" % (n1, n2))
open("hubkit/bs-nokey-verify.lua", "w", encoding="utf-8").write(s)

print("\n=== 3. kiểm cú pháp ===")
r = subprocess.run(["luau_bin/luau-analyze.exe", "hubkit/bs-nokey-verify.lua"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
err = [l for l in (r.stdout + r.stderr).splitlines() if "SyntaxError" in l]
print("   %s" % ("OK, 0 SyntaxError" if not err else "LỖI: " + err[0]))

print("\n=== 4. quét chuỗi khoá ===")
bad = re.findall(r'luarmor|license|verify_key|checkcaller|HermanosDev|getDataSecretServices|sendData', s, re.I)
print("   chuỗi kiểm tra còn lại: %d %s" % (len(bad), sorted(set(bad))))

print("\n=== 5. chạy sandbox %ds ===" % SEC)
p = subprocess.run(["python", "run_any.py", "hubkit/bs-nokey-verify.lua", str(SEC), "0"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
log = open("loader_dump/bs-nokey-verify_lua.log", encoding="utf-8", errors="replace").read()
calls = re.findall(r"\[T\] [\d.]+s (\S+)=(\d+)", log)
last = {}
for k, v in calls:
    last[k] = max(last.get(k, 0), int(v))
print("   lời gọi thư viện đã chạy:")
for k, v in sorted(last.items()):
    print("     %-8s %d" % (k, v))
alive = sum(last.values())
print("   tổng lời gọi: %d" % alive)

print("\n=== KẾT LUẬN ===")
ok = (not err) and (not bad) and alive > 0
print("   %s" % ("CHẠY ĐƯỢC, KHÔNG KEY" if ok else "CHƯA ĐẠT"))
print("   file: hubkit/bs-nokey-verify.lua (%d b)" % len(s))
json.dump({"url": URL, "bytes": len(s), "gates_removed": n1, "beacons": n2,
           "syntax_errors": len(err), "key_strings": sorted(set(bad)),
           "calls": last, "ok": ok},
          open("verify_nokey.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("   -> verify_nokey.json")

#!/usr/bin/env python3
"""hubkit.py — tool tự kéo / tự deobf / tự cập nhật script hermanos.

Lệnh:
  python hubkit.py pull            # tải toàn bộ chuỗi (không qua Luarmor)
  python hubkit.py deobf           # bóc tĩnh + chạy sandbox, ghi layers/
  python hubkit.py watch           # so hash, báo file đổi
  python hubkit.py status          # bảng tổng hợp
  python hubkit.py report          # ghi REPORT.md

Nguyên tắc: KHÔNG đi qua Luarmor (không key, không HWID).
Nguồn thật: hermanos-dev/hermanos-script (public, không gate).
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
OWNER_REPO = "hermanos-dev/hermanos-script"
BRANCH = "main"
STATE = "hubkit_state.json"
STORE = "hubkit"
BS = chr(92)


# ---------------------------------------------------------------- utils
def fetch(url, timeout=30, ua=UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def sha(b):
    return hashlib.sha256(b.encode("utf-8", "replace")).hexdigest()


def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"files": {}, "layers": {}}


def save_state(s):
    json.dump(s, open(STATE, "w", encoding="utf-8"), indent=1)


def repo_files():
    d = json.load(urllib.request.urlopen(
        urllib.request.Request(API + "/repos/%s/git/trees/%s?recursive=1" % (OWNER_REPO, BRANCH),
                               headers={"User-Agent": UA}), timeout=30))
    base = "%s/%s/refs/heads/%s/" % (RAW, OWNER_REPO, BRANCH)
    return [(base + t["path"], t["path"], t.get("size", 0))
            for t in d.get("tree", [])
            if t["type"] == "blob" and t["path"].endswith(".lua")]


# ---------------------------------------------------------------- detect
def detect(src):
    """Phân loại script: plaintext hay Luraph VM (variant nào)."""
    if not src:
        return "empty", {}
    n = len(src)
    lines = src.count("\n")
    fns = len(re.findall(r"[A-Za-z_][A-Za-z0-9_]{1,3}=function", src))
    tail = src[-60:].strip()
    info = {
        "bytes": n,
        "lines": lines,
        "handlers": fns,
        "bit32": src.count("bit32."),
        "hexnum": len(re.findall(r"0[Xx][0-9A-Fa-f]{5,}", src)),
        "has_g_table": "g={" in src,
        "tail": tail[-30:],
        "urls": sorted(set(re.findall(r"https?://[^\s\"'\\\)\]]+", src))),
    }
    if fns > 40 and info["hexnum"] > 20:
        variant = "luraph-v14" if info["has_g_table"] else "luraph-v14-lean"
        return variant, info
    if lines <= 3 and n > 5000:
        return "minified-vm", info
    return "plaintext", info


# ---------------------------------------------------------------- pull
def cmd_pull():
    st = load_state()
    files = repo_files()
    print("[*] repo %s: %d file .lua" % (OWNER_REPO, len(files)))
    os.makedirs(STORE, exist_ok=True)
    changed = []
    for url, path, size in files:
        src = fetch(url)
        h = sha(src)
        loc = os.path.join(STORE, path.replace("/", "_"))
        open(loc, "w", encoding="utf-8").write(src)
        var, info = detect(src)
        prev = st["files"].get(path, {}).get("sha")
        if prev != h:
            changed.append(path)
        st["files"][path] = {"sha": h, "bytes": len(src), "variant": var, "url": url}
        print("  %-24s %7d b  %-18s %s" % (path, len(src), var, "" if prev == h else "NEW/CHANGED"))
    save_state(st)
    print("[*] %d file thay đổi" % len(changed))
    return changed


# ---------------------------------------------------------------- deobf
def split_literals(src):
    lits, i, n, q, start = [], 0, len(src), None, 0
    while i < n:
        c = src[i]
        if q is None:
            if c in '"\'':
                q, start = c, i + 1
        elif c == BS:
            i += 2
            continue
        elif c == q:
            lits.append(src[start:i]); q = None
        i += 1
    return lits


def b85(blob, off=5, endian="little"):
    out = bytearray()
    i = off
    while i + 5 <= len(blob):
        v = 0
        for ch in blob[i:i + 5]:
            v = v * 85 + (ord(ch) - 0x21)
        out += (v & 0xFFFFFFFF).to_bytes(4, endian)
        i += 5
    return bytes(out)


def entropy(b):
    if not b:
        return 0.0
    import math
    c = Counter(b)
    return -sum((v / len(b)) * math.log2(v / len(b)) for v in c.values())


def cmd_deobf(only=None):
    st = load_state()
    if not st["files"]:
        print("[!] chưa pull. chạy: python hubkit.py pull")
        return
    for path, meta in sorted(st["files"].items()):
        if only and only not in path:
            continue
        src = open(os.path.join(STORE, path.replace("/", "_")), encoding="utf-8").read()
        var, info = detect(src)
        base = os.path.join(STORE, "deobf", re.sub(r"[^\w.-]", "_", path))
        os.makedirs(base, exist_ok=True)
        rec = {"variant": var, "info": info, "layers": [], "blobs": []}
        if var in ("luraph-v14", "luraph-v14-lean", "minified-vm"):
            lits = split_literals(src)
            code = [x for x in lits if "function" in x or "local " in x or "then" in x]
            data = sorted([x for x in lits if x not in code], key=len, reverse=True)
            code.sort(key=len)
            for i, s in enumerate(code):
                fn = os.path.join(base, "layer_%02d.lua" % (i + 1))
                open(fn, "w", encoding="utf-8").write(s)
                rec["layers"].append({"file": fn, "bytes": len(s)})
            for i, s in enumerate(data[:10]):
                raw = b85(s)
                e = entropy(raw)
                fn = os.path.join(base, "blob_%02d.b85" % (i + 1))
                open(fn, "w", encoding="utf-8").write(s)
                fn2 = os.path.join(base, "blob_%02d.bin" % (i + 1))
                open(fn2, "wb").write(raw)
                rec["blobs"].append({"file": fn, "b85": len(s), "bin": len(raw),
                                     "entropy": round(e, 3)})
            print("  %-24s %-18s layers=%d blobs=%d" % (path, var, len(rec["layers"]), len(rec["blobs"])))
        else:
            open(os.path.join(base, "source.lua"), "w", encoding="utf-8").write(src)
            print("  %-24s %-18s plaintext, giữ nguyên" % (path, var))
        st["layers"][path] = rec
    save_state(st)
    print("[*] deobf xong -> %s/deobf/" % STORE)


# ---------------------------------------------------------------- sandbox run
def cmd_run(target, timeout=90, cap=400000):
    sys.argv = ["run_any.py", target, str(timeout), str(cap)]
    subprocess.call([sys.executable, "run_any.py", target, str(timeout), str(cap)])


# ---------------------------------------------------------------- status
def cmd_status():
    st = load_state()
    if not st["files"]:
        print("[!] chưa pull")
        return
    print("%-24s %7s  %-18s %s" % ("file", "bytes", "variant", "sha256"))
    for p, m in sorted(st["files"].items()):
        print("%-24s %7d  %-18s %s" % (p, m["bytes"], m["variant"], m["sha"][:16]))


# ---------------------------------------------------------------- report
def cmd_report():
    st = load_state()
    rows = []
    for p, m in sorted(st["files"].items()):
        rows.append("| `%s` | %d | %s | `%s` |" % (p, m["bytes"], m["variant"], m["sha"][:16]))
    txt = """# hubkit — script hermanos (không qua key system)

## Nguồn
`https://github.com/%s` (public, **không Luarmor, không license key**).
Loader `script.lua` trong repo tự gọi `main.lua` bằng `game:HttpGet` — không có
bước xác thực nào.

## File
| file | bytes | variant | sha256 |
|---|---|---|---|
%s

## Trạng thái
- Luarmor (key + HWID) **bị bỏ qua hoàn toàn** — nhánh này không đi qua nó.
- Deobf tĩnh: tách layer + blob base85 (bias 0x21, u32 LE, bỏ 5 ký tự header).
- Blob đã giải vẫn là ciphertext (entropy ~7.4) → XOR keystream sinh trong VM.
- Sandbox Luau chạy được script, bắt `loadstring`/global; VM cần thời gian dài.

## Lệnh
```
python hubkit.py pull      # kéo tất cả
python hubkit.py deobf     # bóc layer/blob
python hubkit.py watch     # phát hiện bản mới
python hubkit.py status    # bảng hash
```
""" % (OWNER_REPO, "\n".join(rows))
    open("REPORT_HUBKIT.md", "w", encoding="utf-8").write(txt)
    print(txt)


def cmd_clean(only=None):
    """Bỏ cổng kiểm tra (HermanosDev / getDataSecretServices) khỏi mọi script VM."""

    files = sorted(f for f in os.listdir(STORE)
                   if f.endswith(".lua") and "-clean" not in f and f not in ("bs-nokey.lua", "script.lua"))
    for f in files:
        if only and only not in f:
            continue
        src = open(os.path.join(STORE, f), encoding="utf-8", errors="replace").read()
        out = src
        n1 = 0
        n2 = 0
        out, n1 = re.subn(r'if\s+[A-Z]\w*\s+then\s+z\(\d+\);continue;end;', '', out)
        out, n2 = re.subn(r'(getDataSecretServices|sendData)\(\s*[\d,\s]*\);', '_=0;', out)
        dst = os.path.join(STORE, f.replace(".lua", "-clean.lua"))
        if n1 or n2:
            open(dst, "w", encoding="utf-8").write(out)
            print("  %-24s cổng=%d nhịp tim=%d -> %s" % (f, n1, n2, os.path.basename(dst)))
        else:
            print("  %-24s không có cổng" % f)


# ---------------------------------------------------------------- analyze
def cmd_analyze():
    """E2E: phân tích mọi script đã kéo -> luồng, cổng kill-switch, handler, tên khung."""
    import hub_analyze
    files = sorted(f for f in os.listdir(STORE) if f.endswith(".lua"))
    res = []
    for f in files:
        try:
            res.append(hub_analyze.analyze(os.path.join(STORE, f)))
        except Exception as e:
            print("  [!] %s: %s" % (f, e))
    outj = os.path.join(STORE, "analysis.json")
    json.dump(res, open(outj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n%-24s %-16s %6s %8s  %s" % ("file", "family", "luồng", "handler", "tên trong khung"))
    for r in res:
        print("%-24s %-16s %6d %8d  %s" % (
            r["file"], r["family"], len(r["threads"]), r["handler_count"],
            ", ".join(r["api_names"][:4])))
    n = sum(len(r["threads"]) for r in res)
    beacons = sum(1 for r in res if any(t["name"] == "sendData" for t in r["threads"]))
    print("\n[*] %d file | %d luồng | %d file có beacon sendData | -> %s" % (len(res), n, beacons, outj))


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "clean":
        cmd_clean(sys.argv[2] if len(sys.argv) > 2 else None)
        sys.exit(0)
    if cmd == "analyze":
        cmd_analyze()
        sys.exit(0)
    if cmd == "pull":
        cmd_pull()
    elif cmd == "deobf":
        cmd_deobf(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "run":
        cmd_run(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 90)
    elif cmd == "watch":
        ch = cmd_pull()
        if ch:
            for p in ch:
                print("[WATCH] đổi: " + p)
            cmd_deobf()
    elif cmd == "report":
        cmd_report()
    else:
        cmd_status()

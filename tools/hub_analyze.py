"""hub_analyze.py — E2E: phân tích một (hoặc nhiều) script obfuscated của hub,
rút ra: luồng chính, cổng kill-switch, nhịp tim, bảng handler, họ obfuscator.

Dùng:
  python hub_analyze.py hubkit/bs-main.lua
  python hub_analyze.py hubkit/*.lua --json out.json
"""
import json
import os
import re
import sys
from collections import Counter

os.chdir(os.path.dirname(os.path.abspath(__file__)))

STDLIB = {
    "string", "table", "bit32", "buffer", "math", "coroutine", "setmetatable", "getmetatable",
    "tostring", "tonumber", "rawget", "rawset", "pcall", "xpcall", "ipairs", "pairs",
    "select", "unpack", "tick", "wait", "spawn", "task", "typeof", "print", "error",
    "assert", "utf8", "vector", "debug", "os", "next", "type", "loadstring", "getgenv",
    "getfenv", "setfenv", "identifyexecutor", "findfirstchild", "function", "while",
}

BASE85 = re.compile(r'"[^"\n]{60,}"')


def strip_blobs(s):
    return BASE85.sub('""', s)


def detect_family(s):
    if "Luraph" in s or "lura.ph" in s:
        return "luraph-marked"
    if re.search(r'\bg\s*==\s*0[xXbB]', s) or s.count("bit32") > 10:
        return "luraph-vm"
    if s.count("x=function") > 40:
        return "vm-other"
    if len(s) < 2000:
        return "plaintext"
    return "unknown"



def threads(s):
    """Các luồng: return function() while true do ... NAME(); z(1) end"""
    pat = re.compile(
        r'return function\(\)while true do if (\w+) then z\((\d+)\);continue;end;'
        r'([A-Za-z_]\w*)\(')
    out = []
    seen = set()
    for gate, pause, name in pat.findall(s):
        if name in seen:
            continue
        seen.add(name)
        out.append({"name": name, "gate": gate, "sleep": int(pause), "kind": "thread"})
    # dạng beacon: while true do NAME(); task.wait(N)
    pat2 = re.compile(r'while true do (\w+)\(\);task\.wait\((\d+)\)')
    for name, per in pat2.findall(s):
        if name in seen:
            continue
        seen.add(name)
        out.append({"name": name, "gate": None, "sleep": int(per), "kind": "beacon"})
    return out


def gates(s):
    return sorted(set(re.findall(r'\bif\s+([A-Z][A-Za-z0-9_]{3,})\s+then', s)))


def heartbeat(s):
    m = re.search(r'getDataSecretServices\((\d+)\s*,\s*(\d+)\)', s)
    per = re.search(r'os\.clock\(\)-?X?>?=?(\d{2,4})', s)
    if m:
        return {"fn": "getDataSecretServices", "args": [int(m.group(1)), int(m.group(2))]}
    return None


def handlers(s):
    """Lá dispatch g==N -> phân loại thân."""
    pat = re.compile(r'\bg\s*==\s*(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)')
    hits = list(pat.finditer(s))
    rows = []
    for i, m in enumerate(hits):
        try:
            num = int(m.group(1).replace("_", ""), 0)
        except ValueError:
            continue
        t0 = s.find("then", m.end())
        if t0 < 0:
            continue
        t0 += 4
        nxt = hits[i + 1].start() if i + 1 < len(hits) else min(len(s), t0 + 400)
        body = s[t0:nxt]
        cut = re.search(r'\belse\b', body)
        if cut:
            body = body[:cut.start()]
        rows.append((num, classify(body.strip()[:260])))
    return rows


RULES = [
    (r'\]\s*=\s*t\[B\[a\]\]\[m\[o\[a\]\]\]', 'GETTABLE'),
    (r'm\[w\[a\]\]\s*=\s*I\[a\]\s*-\s*m\[o\[a\]\]', 'SUB'),
    (r'f\s*\*=\s*H', 'MUL'),
    (r'f\s*\^=\s*H', 'POW'),
    (r'f\s*%=\s*H', 'MOD'),
    (r'f\s*-=\s*H', 'SUB'),
    (r'f\s*\+=\s*H', 'ADD'),
    (r'unpack\(C\+0x1', 'CALL'),
    (r'm\[C\]\s*=\s*m\[C\]\(', 'CALL'),
    (r'for y=w\[a\],o\[a\]do\(m\)\[y\]=nil', 'CLEAR'),
    (r'C\[J\]=f', 'SETUPVAL'),
    (r'f=f\[H\]|f=\(f\[H\]\)', 'GETUPVAL'),
    (r'\)\[k\[a\]\]=\(' , 'SETTABLE'),
    (r'>=', 'GE'),
    (r'<=\s*I\[a\]', 'LE'),
    (r'<=\s*m\[B\[a\]\]', 'LE'),
    (r'<\s*I\[a\]', 'LT'),
    (r'~=', 'NE'),
    (r'setmetatable', 'SETMETA'),
    (r'next\(', 'ITER'),
]


def classify(b):
    for rx, name in RULES:
        if re.search(rx, b):
            return name
    if re.match(r'^[A-Za-z_]=', b):
        return 'MOVE'
    if '=' in b:
        return 'STORE'
    return 'OTHER'


def analyze(path):
    s = open(path, encoding="utf-8", errors="replace").read()
    clean = strip_blobs(s)
    info = {
        "file": os.path.basename(path),
        "bytes": len(s),
        "family": detect_family(s),
        "threads": threads(s),
        "gates": gates(s),
        "heartbeat": heartbeat(s),
        "handler_count": 0,
        "handler_kinds": {},
        "api_names": [],
    }
    h = handlers(s)
    info["handler_count"] = len(h)
    kinds = Counter(k for _, k in h)
    info["handler_kinds"] = dict(kinds.most_common())
    calls = Counter(re.findall(r'\b([a-z][A-Za-z0-9]{6,})\s*\(', clean))
    info["api_names"] = [n for n, _ in calls.most_common()
                         if n.lower() not in STDLIB][:12]
    return info


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_json = None
    if "--json" in sys.argv:
        i = sys.argv.index("--json")
        if i + 1 < len(sys.argv):
            out_json = sys.argv[i + 1]
            args = [a for a in args if a != out_json]
    if not args:
        print("dùng: python hub_analyze.py <file.lua ...>")
        return

    results = []
    for p in args:
        if not p.endswith(".lua") or not os.path.exists(p):
            continue
        r = analyze(p)
        results.append(r)
        print("\n=== %s (%d b, %s) ===" % (r["file"], r["bytes"], r["family"]))
        if r["threads"]:
            print("  luồng chính:")
            for t in r["threads"]:
                print("    - %-24s (sleep z(%d), cổng %s)" % (t["name"], t["sleep"], t["gate"]))
        if r["gates"]:
            print("  cổng kill-switch:", ", ".join(r["gates"]))
        if r["heartbeat"]:
            print("  nhịp tim:", r["heartbeat"])
        if r["handler_count"]:
            print("  handler trích được: %d | %s" % (
                r["handler_count"],
                ", ".join("%s×%d" % (k, v) for k, v in r["handler_kinds"].items())))
        if r["api_names"]:
            print("  tên hàm trong khung:", ", ".join(r["api_names"][:8]))

    if out_json:
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print("\n-> %s (%d file)" % (out_json, len(results)))

    named = [r for r in results if r["threads"]]
    print("\n=== TỔNG HỢP ===")
    print("file phân tích : %d" % len(results))
    print("file có luồng   : %d" % len(named))
    tot = sum(len(r["threads"]) for r in results)
    print("tổng luồng      : %d" % tot)


if __name__ == "__main__":
    main()

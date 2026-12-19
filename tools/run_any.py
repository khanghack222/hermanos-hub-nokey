"""run_any.py — chạy 1 script Luraph bất kỳ trong sandbox Luau, bắt global access + chunk + HTTP.
Dùng: python run_any.py <file.lua> [timeout] [cap_bits]
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
os.makedirs("loader_dump", exist_ok=True)

TARGET = sys.argv[1] if len(sys.argv) > 1 else "real/bs-main.lua"
TIMEOUT = int(sys.argv[2]) if len(sys.argv) > 2 else 60
CAP = int(sys.argv[3]) if len(sys.argv) > 3 else 5000000
NAME = os.path.basename(TARGET).replace(".", "_")

src = open(TARGET, encoding="utf-8", errors="replace").read()


def lua_str(s, chunk=2000):
    toks = []
    for ch in s:
        o = ord(ch)
        if ch == "\\":
            toks.append("\\\\")
        elif ch == '"':
            toks.append('\\"')
        elif ch == "\n":
            toks.append("\\n")
        elif ch == "\r":
            toks.append("\\r")
        elif ch == "\t":
            toks.append("\\t")
        elif 32 <= o < 127:
            toks.append(ch)
        else:
            toks.append("\\%03d" % o)
    parts = ["".join(toks[i:i + chunk]) for i in range(0, len(toks), chunk)] or [""]
    return 'table.concat({' + ",".join('"%s"' % p for p in parts) + '}, "")'


HARNESS = r'''
local SRC = __SRC__
local CAP = __CAP__

local CNT = { buf = 0, bit = 0 }
local function wrap(lib, field, tag)
    return setmetatable({}, { __index = function(_, k)
        local f = lib[k]
        if type(f) ~= "function" then return f end
        return function(...)
            CNT[field] = CNT[field] + 1
            if CNT[field] >= CAP then
                print("[CAP] " .. tag .. "=" .. CNT[field] .. " buf=" .. CNT.buf .. " bit=" .. CNT.bit)
                os.exit(0)
            end
            return f(...)
        end
    end })
end

local function net(url)
    print("[HTTP] " .. tostring(url))
    return nil
end

local env = {}
local seen, seenN = {}, 0
local captured = {}

local realIndex = function(_, k)
    if type(k) == "string" and not seen[k] then
        seen[k] = true; seenN = seenN + 1
        print("[G] " .. k)
    end
    if k == "loadstring" or k == "load" then
        return function(s, nm)
            local fn = string.format("chunk_%02d", #captured + 1)
            captured[fn] = s
            print("[CHUNK] " .. fn .. " len=" .. tostring(type(s) == "string" and #s or -1) .. " nm=" .. tostring(nm))
            if type(s) == "string" then print("<<<CHUNK " .. fn .. ">>>") print(s) print("<<<END " .. fn .. ">>>") end
            return function() return nil end
        end
    end
    local v = _G[k]
    if v == nil and type(k) == "string" then
        print("[NIL] " .. k)
        if k:match("^%u") then
            local empty
            empty = setmetatable({}, {
                __index = function() return function() return setmetatable({}, getmetatable(empty)) end end,
                __call = function() return setmetatable({}, getmetatable(empty)) end })
            return empty
        end
    end
    return v
end
local realNewIndex = function(t, k, v) rawset(t, k, v) end

env.game = {
    HttpGet = function(_, u) return net(u) end,
    HttpGetAsync = function(_, u) return net(u) end,
    GetService = function(_, s) return { HttpGet = function(_, u) return net(u) end,
        HttpGetAsync = function(_, u) return net(u) end, Name = s } end,
    Players = { LocalPlayer = { Name = "S", UserId = 1, Character = {} } },
    PlaceId = 0, GameId = 0, JobId = "sandbox", PlaceVersion = 1,
    Workspace = {}, CoreGui = {}, Lighting = {}, ReplicatedStorage = {},
}
env.workspace = env.game.Workspace
env.HttpGet = net
env.request = function(t) if type(t) == "table" then return net(t.Url or t.url) end return net(t) end
env.syn = { request = env.request }
env.Instance = { new = function(_, c) return { ClassName = c,
    WaitForChild = function(s) return s end, FindFirstChild = function() return nil end,
    GetChildren = function() return {} end, IsA = function() return false end,
    GetPropertyChangedSignal = function() return { Connect = function() end } end,
    Destroy = function() end } end }
env.Vector3 = { new = function(x, y, z) return { X = x or 0, Y = y or 0, Z = z or 0 } end }
env.Vector2 = { new = function(x, y) return { X = x or 0, Y = y or 0 } end }
env.CFrame = { new = function() return {} end }
env.Color3 = { new = function() return {} end }
env.Rect = { new = function() return {} end }
env.UDim = { new = function() return {} end }
env.UDim2 = { new = function() return {} end }
env.Font = { new = function() return {} end }
env.TweenInfo = { new = function() return {} end }
env.Ray = { new = function() return {} end }
env.Region3 = { new = function() return {} end }
env.NumberSequence = { new = function() return {} end }
env.ColorSequence = { new = function() return {} end }
env.NumberRange = { new = function() return {} end }
env.BrickColor = { new = function() return {} end }
env.Random = { new = function() return { NextNumber = function() return 0 end, NextInteger = function() return 0 end } end }
env.DateTime = { now = function() return { UnixTimestamp = 0 } end }
env.Enum = setmetatable({}, { __index = function() return setmetatable({}, { __index = function() return 0 end }) end })
env.task = { wait = function() end, spawn = function() end, delay = function() end, defer = function() end, cancel = function() end }
env.wait = function() end
env.spawn = function() end
env.tick = function() return os.clock() end
env.time = function() return os.clock() end
env.warn = print
env.typeof = type
env.identifyexecutor = function() return "Delta", "1.0" end
env.getexecutorname = function() return "Delta" end
env.getgenv = function() return env end
env.getfenv = function() return env end
env.setfenv = function(f) return f end
env.writefile = function(p, d) print("[WRITE] " .. tostring(p) .. " " .. tostring(d and #d or 0)) return true end
env.readfile = function(p) print("[READ] " .. tostring(p)) return nil end
env.appendfile = function() return true end
env.isfile = function() return false end
env.isfolder = function() return false end
env.makefolder = function() return true end
env.listfiles = function() return {} end
env.delfile = function() return true end
env.setclipboard = function(v) print("[CLIP] " .. tostring(v)) end
env.getclipboard = function() return "" end
env.print = print
env.error = error
env.assert = assert
env.pcall = pcall
env.xpcall = function(f, h) return pcall(f) end
env.select = select
env.type = type
env.tostring = tostring
env.tonumber = tonumber
env.rawget = rawget
env.rawset = rawset
env.rawlen = rawlen
env.rawequal = rawequal
env.next = next
env.pairs = pairs
env.ipairs = ipairs
env.unpack = unpack
env.string = string
env.table = table
env.math = math
env.vector = vector
env.coroutine = coroutine
env.os = { time = os.time, clock = os.clock, date = os.date, difftime = os.difftime }
env.debug = { traceback = function() return "" end, info = function() return {} end }
env.utf8 = utf8
env.newproxy = newproxy
local CNT2 = { str = 0, tab = 0 }
local LIMIT = __LIMIT__
local T0 = os.clock()
local function elapsed() return os.clock() - T0 end
local function wrap2(lib, field, tag, cap)
    return setmetatable({}, { __index = function(_, k)
        local f = lib[k]
        if type(f) ~= "function" then return f end
        return function(...)
            CNT2[field] = CNT2[field] + 1
            if CNT2[field] % 50000 == 0 then
                print(string.rep("~", 4096))
                print(string.format("[T] %.1fs %s=%d str=%d tab=%d", elapsed(), tag, CNT2[field], CNT2.str, CNT2.tab))
                if CNT2[field] % 500000 == 0 then
                    print("=== TRACE n=" .. CNT2[field] .. " ===")
                    print(debug.traceback("", 2))
                end
                if elapsed() > LIMIT then print("[TIMEUP]") os.exit(0) end
            end
            return f(...)
        end
    end })
end
env.string = wrap2(string, "str", "string", 400000)
env.table = wrap2(table, "tab", "table", 400000)
env.buffer = buffer
env.bit32 = bit32

setmetatable(env, { __index = realIndex, __newindex = realNewIndex, __metatable = false })

local fn, err = loadstring(SRC, "=target")
if not fn then print("[!] compile: " .. tostring(err)) os.exit(0) end
setfenv(fn, env)
print("[*] run " .. #SRC .. " bytes")
local ok, e = pcall(fn)
print("[*] done ok=" .. tostring(ok) .. " err=" .. tostring(e))
'''

code = HARNESS.replace("__SRC__", lua_str(src)).replace("__CAP__", str(CAP)).replace("__LIMIT__", str(CAP))
open("sandbox_any.lua", "w", encoding="utf-8").write(code)

log = "loader_dump/%s.log" % NAME
with open(log, "w", encoding="utf-8") as f:
    flags = os.environ.get("LUAU_FLAGS","").split()
    p = subprocess.Popen(["luau_bin/luau.exe"] + flags + ["sandbox_any.lua"], stdout=f, stderr=subprocess.STDOUT)
    try:
        p.wait(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        p.kill(); p.wait()
        open(log, "a", encoding="utf-8").write("\n[TIMEOUT %ds]\n" % TIMEOUT)

out = open(log, encoding="utf-8", errors="replace").read()
for m in re.finditer(r"<<<CHUNK (\S+)>>>\n(.*?)\n<<<END \1>>>", out, re.S):
    open(os.path.join("loader_dump", NAME + "_" + m.group(1) + ".lua"), "w", encoding="utf-8").write(m.group(2))

lines = out.splitlines()
print("=== %s : %d bytes, log %d dòng ===" % (TARGET, len(src), len(lines)))
for l in lines[:60]:
    print(l[:200])

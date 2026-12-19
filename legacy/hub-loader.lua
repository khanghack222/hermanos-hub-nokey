--[[ hub-loader.lua — vào hub Blox Fruits KHÔNG key, nạp đủ thư viện UI trước.
     Bản nokey.lua cũ chỉ chạy script game nên "không lên" (thiếu lib).
     Bản này làm đúng thứ tự Loader.lua gốc + in log từng bước ra console.

     Dùng:
       getgenv().hub_debug = true
       loadstring(game:HttpGet(".../nokey/hub-loader.lua"))()
--]]
local BASE = "https://raw.githubusercontent.com/khanghack222/hermanos-hub-nokey/main/"
local DBG  = getgenv().hub_debug ~= false
local MODE = getgenv().script_mode or "PVP"
getgenv().script_mode = MODE
getgenv().script_h = true

local function log(...) if DBG then print("[hub]", ...) end end

local function get(url)
    local ok, body = pcall(function() return game:HttpGet(url) end)
    if ok and type(body) == "string" and #body > 200 then return body end
    return nil, tostring(body)
end

local function stripChecks(s)
    s = string.gsub(s, "if%s+[A-Z]%w*%s+then%s+z%(%d+%);continue;end;", "")
    s = string.gsub(s, "(getDataSecretServices|sendData)%([%d,%s]*%);", "_=0;")
    return s
end

local function loadLib(name, path, gname)
    local body, err = get(BASE .. path)
    if not body then
        log(name, "tải lỗi:", err)
        return nil
    end
    local fn, cerr = loadstring(body, "=" .. name)
    if not fn then
        log(name, "compile lỗi:", cerr)
        return nil
    end
    pcall(function() setfenv(fn, getgenv()) end)
    local ok, res = pcall(fn)
    if not ok then
        log(name, "runtime lỗi:", res)
        return nil
    end
    -- thư viện trả về table -> gán cả _G và getgenv để script game thấy
    if type(res) == "table" and gname then
        pcall(function() rawset(_G, gname, res) end)
        pcall(function() rawset(getgenv(), gname, res) end)
    end
    log(name, "OK", type(res))
    return res
end

-- 1) thư viện UI
local WindUI = loadLib("WindUI", "libs/WindUI.lua", "WindUI")
if not WindUI then
    log("thử VindUI...")
    WindUI = loadLib("VindUI", "libs/VindUI.lua", "WindUI")
end
loadLib("Translator", "libs/TranslatorModule.lua", "Translator")
loadLib("Icons", "libs/Main-v2.lua", "Icons")
loadLib("ButtonUI", "libs/ButtonUI.lua", "ButtonUI")
loadLib("BoostFps", "libs/BoostFps.lua", "BoostFps")

if not WindUI then
    warn("[hub] KHÔNG nạp được thư viện UI — vẫn thử chạy script game (một số bản tự dựng menu)")
end

-- 2) script game
local target = getgenv().hub_game_file or "nokey/bloxfruits-pvp-nokey.lua"
local body, gerr = get(BASE .. target)
if not body then
    return warn("[hub] không tải được " .. target .. " : " .. tostring(gerr))
end
body = stripChecks(body)

local fn, err = loadstring(body, "=hub")
if fn then pcall(function() setfenv(fn, getgenv()) end) end
if not fn then
    return warn("[hub] compile lỗi: " .. tostring(err))
end

log("chạy script game, mode =", MODE)
local ok, rerr = pcall(fn)
if ok then
    log("xong")
    return
end

warn("[hub] bản cắt lỗi: " .. tostring(rerr) .. " — thử bản gốc")
local raw = get(BASE .. "scripts/bs-main.lua")
if raw then
    local fn2 = loadstring(raw, "=hub_raw")
    if fn2 then
        pcall(function() setfenv(fn2, getgenv()) end)
        local ok2, e2 = pcall(fn2)
        if not ok2 then
            warn("[hub] bản gốc cũng lỗi: " .. tostring(e2))
        else
            log("bản gốc chạy được")
        end
    end
end

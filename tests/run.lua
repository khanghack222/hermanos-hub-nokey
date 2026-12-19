package.path = "./tests/?.lua;" .. package.path
local H = dofile("./tests/harness.lua")
tick = os.clock
getgenv().hub_debug = false
getgenv().hub_module = "BloxFruits"

H.httpResponse = function(url)
	if url:find("libs/") then
		return "return {}\n" .. string.rep("-", 80)
	end
	return "getgenv().__payload = true\n" .. string.rep("-", 80)
end

local realPrint = H.realPrint

local function check(name, cond)
	realPrint(string.format("%-34s %s", name, cond and "PASS" or "FAIL"))
	if not cond then H.failed = true end
end

local f = assert(loadfile("./loader.lua"))
local ok, err = pcall(f)
check("nap loader khong loi", ok)
check("panel duoc dung", getgenv().__hub_log ~= nil)
check("chua tu chay truoc khi bam", getgenv().__payload == nil)

local btn, logBox
for _, o in ipairs(H.created or {}) do
	if o.ClassName == "TextButton" and o.Text == "ACTIVE" then btn = o end
	if o.ClassName == "TextBox" then logBox = o end
end
check("tim thay nut ACTIVE", btn ~= nil)
check("tim thay o log", logBox ~= nil)

if not btn then
	realPrint("")
	realPrint("ket qua: FAIL")
	os.exit(1)
end

local before = #(getgenv().__hub_log and "" or "")
btn.MouseButton1Click:Fire()

check("payload da chay", getgenv().__payload == true)
check("script_h da bat", getgenv().script_h == true)
check("log co noi dung", logBox.Text ~= nil and #logBox.Text > 0)

realPrint("")
realPrint("--- log trong panel ---")
if logBox and logBox.Text then
	for line in logBox.Text:gmatch("[^\n]+") do
		realPrint("  | " .. line)
	end
end

realPrint("")
for _, e in ipairs(H.errors) do
	realPrint("! " .. e)
end

if H.failed or #H.errors > 0 then
	realPrint("ket qua: FAIL")
	os.exit(1)
end
realPrint("ket qua: PASS")
os.exit(0)

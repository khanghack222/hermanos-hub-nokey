package.path = "./tests/?.lua;" .. package.path
local H = dofile("./tests/harness.lua")
tick = os.clock
getgenv().hub_debug = false
getgenv().hub_module = "BloxFruits"

H.httpResponse = function(url)
	if url:find("libs/") then return "return {}\n" .. string.rep("-", 80) end
	return "getgenv().__payload = true\n" .. string.rep("-", 80)
end

local realPrint = H.realPrint

local f = assert(loadfile("./loader.lua"))
local ok, err = pcall(f)
realPrint("nap:", ok, tostring(err))
realPrint("hub_log:", tostring(getgenv().__hub_log ~= nil))

-- Quet Instance da tao de tim nut ACTIVE va logBox
local btn, logBox, dot
for _, o in ipairs(H.created or {}) do
	if o.ClassName == "TextButton" and o.Text == "ACTIVE" then btn = o end
	if o.ClassName == "TextBox" then logBox = o end
	if o.ClassName == "Frame" and o.Size and o.Size.X and o.Size.X.Offset == 8 then dot = o end
end

realPrint("tim thay nut:", btn ~= nil)
realPrint("tim thay logBox:", logBox ~= nil)

if btn then
	realPrint("--- bam ACTIVE ---")
	btn.MouseButton1Click:Fire()
	realPrint("payload da chay:", getgenv().__payload == true)
	realPrint("script_h:", getgenv().script_h == true)
	realPrint("log trong panel:")
	if logBox then
		for line in logBox.Text:gmatch("[^\n]+") do realPrint("   | " .. line) end
	else
		realPrint("   (khong co logBox)")
	end
end

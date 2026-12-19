--[[ loader.lua — Hermanos Hub, no key, v3.

     Một entry. Không keyauth. Không heartbeat.

     Thay ô nhập key của bản gốc: một nút ACTIVE. Bấm là chạy,
     đèn chuyển STANDBY -> LOADING -> EXECUTING -> RUNNING, log từng
     bước ngay trong panel.

     Máy yếu: Instance thuần, không animation, không heartbeat loop.

     Dùng:
       loadstring(game:HttpGet("https://raw.githubusercontent.com/khanghack222/hermanos-hub-nokey/main/loader.lua"))()

     Ghi đè:
       getgenv().hub_module = "BloxFruits"   ép module, bỏ auto-detect
       getgenv().hub_ui     = false          không dựng UI, chạy thẳng
       getgenv().hub_debug  = false          tắt print console

     v3 — chống treo:
       - Không gọi thứ gì yield trong lúc boot. Panel dựng ngay.
       - Tên place lấy từ game.Name (thuộc tính, không gọi server).
         MarketplaceService:GetProductInfo là RemoteFunction — executor
         chặn hoặc server im lặng là treo vô hạn, không lỗi, không log.
       - HttpGet bọc trong coroutine có hạn chờ, quá hạn là bỏ.
       - Mọi lỗi boot đều đổ lên panel thay vì chết im.
--]]

local BASE = "https://raw.githubusercontent.com/khanghack222/hermanos-hub-nokey/main/"
local DEBUG = getgenv().hub_debug ~= false
local HTTP_TIMEOUT = 12

local T0 = os.clock()

local function now()
	return os.clock()
end

local function joinArgs(...)
	local parts = {}
	for i = 1, select("#", ...) do
		parts[i] = tostring((select(i, ...)))
	end
	return table.concat(parts, " ")
end

local function log(...)
	local line = joinArgs(...)
	if DEBUG then pcall(print, "[hub]", line) end
	if getgenv().__hub_log then pcall(getgenv().__hub_log, line) end
end

local function warn_(...)
	local line = joinArgs(...)
	pcall(warn, "[hub]", line)
	if getgenv().__hub_log then pcall(getgenv().__hub_log, "! " .. line) end
end

-- ------------------------------------------------------- HttpGet có hạn

-- game:HttpGet không nhận timeout. Trên executor chặn mạng, nó chờ mãi.
--
-- Lua coroutine không cắt được một lời gọi C đang chờ. Thứ duy nhất cắt
-- được là để nó chạy trên luồng riêng của Roblox (task.spawn) rồi bỏ mặc
-- khi quá hạn — luồng đó chết theo scheduler, không giữ luồng gọi.
--
-- Cách làm: một hộp kết quả, một cờ xong. task.spawn chạy HttpGet, ghi vào
-- hộp. Vòng chờ chỉ đọc cờ và đếm giờ. Không treo vô hạn.
local function httpGet(url)
	local box = { done = false, body = nil, err = nil }

	task.spawn(function()
		local ok, body = pcall(function() return game:HttpGet(url) end)
		if ok and type(body) == "string" then
			box.body = body
		else
			box.err = ok and "phan hoi khong phai string" or tostring(body)
		end
		box.done = true
	end)

	local deadline = now() + HTTP_TIMEOUT
	while not box.done do
		if now() > deadline then
			return nil, string.format("qua han %ds", HTTP_TIMEOUT)
		end
		task.wait(0.05)
	end

	if box.body then return box.body, nil end
	return nil, box.err or "khong ro loi"
end

local function fetch(path)
	local body, err = httpGet(BASE .. path)
	if not body then
		return nil, err
	end
	if type(body) ~= "string" or #body < 64 then
		return nil, "body rong (" .. tostring(#body) .. " B)"
	end
	return body, nil
end

-- ------------------------------------------------- cổng kiểm + telemetry

local function stripChecks(src)
	local out, a = string.gsub(src, "if%s+[%a_][%w_]*%s+then%s+z%(%s*%d+%s*%);%s*continue;%s*end;", "")
	local n = a
	out, a = string.gsub(out, "(getDataSecretServices|sendData)%b()", "_=0")
	n = n + a
	if n > 0 then log("cat " .. n .. " diem goi ve server") end
	return out
end

-- ----------------------------------------------------------- nhận diện

local GAMES = {
	{ kw = { "blox fruits" }, file = "BloxFruits.lua" },
	{ kw = { "kaitun" },      file = "kaitun.lua" },
	{ kw = { "dungeon" },     file = "kaitundungeon.lua" },
	{ kw = { "levi" },        file = "kaitunlevi.lua" },
	{ kw = { "egg" },         file = "RealKidEgg.lua" },
	{ kw = { "hop" },         file = "RealKidHop.lua" },
}

-- game.Name là thuộc tính, đọc tức thì, không gọi server, không yield.
local function placeName()
	local ok, name = pcall(function() return game.Name end)
	if ok and type(name) == "string" and name ~= "" then
		return name
	end
	return ""
end

local function detect(name)
	local low = string.lower(name or "")
	for _, g in ipairs(GAMES) do
		for _, kw in ipairs(g.kw) do
			if string.find(low, kw, 1, true) then
				return g.file, kw
			end
		end
	end
	return nil, nil
end

-- ------------------------------------------------------------- giao diện

local COL = {
	bg    = Color3.fromRGB(18, 18, 22),
	panel = Color3.fromRGB(26, 26, 32),
	line  = Color3.fromRGB(46, 46, 56),
	idle  = Color3.fromRGB(120, 120, 130),
	work  = Color3.fromRGB(230, 180, 60),
	ok    = Color3.fromRGB(80, 200, 120),
	fail  = Color3.fromRGB(220, 80, 80),
	text  = Color3.fromRGB(230, 230, 235),
	dim   = Color3.fromRGB(150, 150, 160),
}

local FRAME_W, FRAME_H = 340, 210
local gui, statusDot, statusText, logBox, btn

local function setStatus(state, text)
	if not statusDot then return end
	local c = COL.idle
	if state == "work" then c = COL.work
	elseif state == "ok" then c = COL.ok
	elseif state == "fail" then c = COL.fail end
	pcall(function()
		statusDot.BackgroundColor3 = c
		statusText.Text = text
		statusText.TextColor3 = c
	end)
end

local function pushLog(line)
	if not logBox then return end
	pcall(function()
		local t = logBox.Text
		if #t > 0 then t = t .. "\n" end
		t = t .. line
		if #t > 1800 then t = string.sub(t, -1800) end
		logBox.Text = t
	end)
end

local function corner(obj, r)
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(0, r or 4)
	c.Parent = obj
	return c
end

local function buildUI(gameName, module)
	local sg = Instance.new("ScreenGui")
	sg.Name = "HubLoader"
	sg.ResetOnSpawn = false
	sg.DisplayOrder = 99
	pcall(function() sg.IgnoreGuiInset = true end)

	-- PlayerGui là nhà an toàn. CoreGui nhiều executor chặn hoặc nhận
	-- im lặng rồi không vẽ. Đặt PlayerGui trước, CoreGui chỉ khi lỗi.
	local parented = false
	local okGui = pcall(function()
		local plr = game:GetService("Players").LocalPlayer
		if not plr then return false end
		sg.Parent = plr:WaitForChild("PlayerGui", 5)
		return sg.Parent ~= nil
	end)
	if okGui and sg.Parent then
		parented = true
	end

	if not parented then
		okGui = pcall(function()
			sg.Parent = game:GetService("CoreGui")
			return sg.Parent ~= nil
		end)
		parented = okGui
	end

	if not parented then
		pcall(warn, "[hub] khong dat duoc ScreenGui vao PlayerGui lan CoreGui")
		return nil
	end

	gui = sg

	local root = Instance.new("Frame")
	root.Name = "Root"
	root.Size = UDim2.fromOffset(FRAME_W, FRAME_H)
	root.Position = UDim2.new(0, 20, 0.5, -FRAME_H / 2)
	root.BackgroundColor3 = COL.bg
	root.BorderSizePixel = 0
	root.Active = true
	root.Parent = sg
	corner(root, 6)

	local head = Instance.new("Frame")
	head.Size = UDim2.new(1, 0, 0, 28)
	head.BackgroundColor3 = COL.panel
	head.BorderSizePixel = 0
	head.Parent = root
	corner(head, 6)

	statusDot = Instance.new("Frame")
	statusDot.Size = UDim2.fromOffset(8, 8)
	statusDot.Position = UDim2.new(0, 10, 0.5, -4)
	statusDot.BackgroundColor3 = COL.idle
	statusDot.BorderSizePixel = 0
	statusDot.Parent = head
	corner(statusDot, 99)

	statusText = Instance.new("TextLabel")
	statusText.Size = UDim2.new(1, -90, 1, 0)
	statusText.Position = UDim2.new(0, 24, 0, 0)
	statusText.BackgroundTransparency = 1
	statusText.Font = Enum.Font.Code
	statusText.TextSize = 12
	statusText.TextXAlignment = Enum.TextXAlignment.Left
	statusText.TextColor3 = COL.idle
	statusText.Text = "STANDBY"
	statusText.Parent = head

	local close = Instance.new("TextButton")
	close.Size = UDim2.fromOffset(22, 22)
	close.Position = UDim2.new(1, -26, 0, 3)
	close.BackgroundColor3 = COL.line
	close.BorderSizePixel = 0
	close.Font = Enum.Font.Code
	close.TextSize = 12
	close.TextColor3 = COL.dim
	close.Text = "x"
	close.Parent = head
	corner(close, 4)
	close.MouseButton1Click:Connect(function()
		pcall(function() sg:Destroy() end)
	end)

	local meta = Instance.new("TextLabel")
	meta.Size = UDim2.new(1, -20, 0, 16)
	meta.Position = UDim2.new(0, 10, 0, 32)
	meta.BackgroundTransparency = 1
	meta.Font = Enum.Font.Code
	meta.TextSize = 11
	meta.TextXAlignment = Enum.TextXAlignment.Left
	meta.TextColor3 = COL.dim
	meta.Text = string.format("%s  ·  %s",
		(gameName ~= "" and gameName or "unknown"),
		module or "chon tay")
	meta.Parent = root

	logBox = Instance.new("TextBox")
	logBox.Size = UDim2.new(1, -20, 1, -110)
	logBox.Position = UDim2.new(0, 10, 0, 52)
	logBox.BackgroundColor3 = COL.panel
	logBox.BorderSizePixel = 0
	logBox.Font = Enum.Font.Code
	logBox.TextSize = 11
	logBox.TextXAlignment = Enum.TextXAlignment.Left
	logBox.TextYAlignment = Enum.TextYAlignment.Top
	logBox.MultiLine = true
	logBox.ClearTextOnFocus = false
	logBox.TextEditable = false
	logBox.TextColor3 = COL.dim
	logBox.Text = ""
	logBox.Parent = root
	corner(logBox, 4)

	local pad = Instance.new("UIPadding")
	pad.PaddingLeft = UDim.new(0, 6)
	pad.PaddingTop = UDim.new(0, 4)
	pad.Parent = logBox

	btn = Instance.new("TextButton")
	btn.Size = UDim2.new(1, -20, 0, 30)
	btn.Position = UDim2.new(0, 10, 1, -40)
	btn.BackgroundColor3 = COL.line
	btn.BorderSizePixel = 0
	btn.Font = Enum.Font.Code
	btn.TextSize = 13
	btn.TextColor3 = COL.text
	btn.Text = "ACTIVE"
	btn.Parent = root
	corner(btn, 4)

	getgenv().__hub_log = pushLog
	return sg
end

-- ---------------------------------------------------------- thư viện phụ

local UI_LIBS = {
	{ path = "libs/WindUI.lua",           gname = "WindUI" },
	{ path = "libs/TranslatorModule.lua", gname = "Translator" },
	{ path = "libs/Main-v2.lua",          gname = "Icons" },
}

local function loadLibs()
	if getgenv().hub_ui == false then return false end
	local loaded = false
	for _, lib in ipairs(UI_LIBS) do
		local body, err = fetch(lib.path)
		if not body then
			log(lib.gname .. " tai loi: " .. tostring(err))
		else
			local fn, cerr = loadstring(body, "=" .. lib.gname)
			if not fn then
				log(lib.gname .. " compile loi: " .. tostring(cerr))
			else
				pcall(setfenv, fn, getgenv())
				local ok, res = pcall(fn)
				if not ok then
					log(lib.gname .. " runtime loi: " .. tostring(res))
				else
					if type(res) == "table" then
						rawset(getgenv(), lib.gname, res)
						rawset(_G, lib.gname, res)
					end
					loaded = true
					log(lib.gname .. " OK")
				end
			end
		end
	end
	return loaded
end

-- ------------------------------------------------------------------ chạy

local running = false

local function execute(forced)
	if running then
		log("dang chay, bo qua lan bam nay")
		return
	end
	running = true
	setStatus("work", "LOADING")

	local target = forced or getgenv().hub_module
	if target then
		if not string.find(target, "%.[lL][uU][aA]$") then target = target .. ".lua" end
		log("ep module: " .. target)
	else
		local name = placeName()
		if name == "" then
			warn_("khong doc duoc ten place — dat hub_module")
			setStatus("fail", "NO PLACE")
			running = false
			return
		end
		log("place: " .. name)
		local file, kw = detect(name)
		if not file then
			warn_("khong khop module nao cho: " .. name)
			setStatus("fail", "NO MODULE")
			running = false
			return
		end
		log("khop '" .. kw .. "' cho " .. file)
		target = file
	end

	local t1 = now()
	loadLibs()
	log(string.format("thu vien xong sau %.2fs", now() - t1))

	local body, err = fetch(target)
	if not body then
		warn_("tai " .. target .. " that bai: " .. tostring(err))
		setStatus("fail", "FETCH FAIL")
		running = false
		return
	end
	log("tai xong " .. #body .. " B")

	body = stripChecks(body)

	local fn, cerr = loadstring(body, "=hub:" .. target)
	if not fn then
		warn_("compile " .. target .. " loi: " .. tostring(cerr))
		setStatus("fail", "COMPILE FAIL")
		running = false
		return
	end
	pcall(setfenv, fn, getgenv())

	getgenv().script_h = true
	setStatus("work", "EXECUTING")
	log("execute " .. target)

	local ok, rerr = pcall(fn)
	if not ok then
		warn_("loi khi chay " .. target .. ": " .. tostring(rerr))
		setStatus("fail", "EXEC FAIL")
		running = false
		return
	end

	local secs = string.format("%.1fs", now() - T0)
	setStatus("ok", "RUNNING " .. secs)
	log("xong sau " .. secs)
	running = false
end

-- -------------------------------------------------------------- khởi động

local function boot()
	-- Bước 1: dựng panel trước, không gọi mạng, không gọi server.
	local name = placeName()
	local file = nil
	if not getgenv().hub_module then
		local f = detect(name)
		file = f
	end

	local uiOk = false
	if getgenv().hub_ui ~= false then
		local okBuild, sg = pcall(buildUI, name, file)
		uiOk = okBuild and sg ~= nil
		if not uiOk then
			pcall(warn, "[hub] dung UI that bai: " .. tostring(sg))
		end
	end

	-- hub_ui=false: chạy thẳng, không panel.
	if not uiOk then
		log("khong co panel, chay thang")
		execute(file)
		return
	end

	log("san sang — bam ACTIVE de chay")
	setStatus("idle", "STANDBY")

	btn.MouseButton1Click:Connect(function()
		task.spawn(function()
			local ok, err = pcall(execute, file)
			if not ok then
				warn_("loi trong execute: " .. tostring(err))
				setStatus("fail", "CRASH")
			end
		end)
	end)
end

local okBoot, errBoot = pcall(boot)
if not okBoot then
	pcall(warn, "[hub] boot loi: " .. tostring(errBoot))
	getgenv().__hub_log = nil
end

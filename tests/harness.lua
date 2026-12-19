-- harness.lua — gia lap Roblox du de chay loader.lua trong Lua 5.4.
-- Khong phai Roblox that. Chi du de bat loi runtime: nil index,
-- sai kieu, vong lap vo han, coroutine chet.

local H = {}

-- ------------------------------------------------------------------ task

local pending = {}
task = {
	wait = function(t)
		-- Khong ngu that. Danh dau va tra ve ngay.
		return
	end,
	spawn = function(fn, ...)
		local ok, err = pcall(fn, ...)
		if not ok then
			H.errors[#H.errors + 1] = "task.spawn: " .. tostring(err)
		end
	end,
	defer = function(fn, ...) return fn(...) end,
	delay = function(_, fn, ...) return fn(...) end,
}

H.errors = {}

-- ------------------------------------------------------------- datatypes

local function newUDim2(xs, xo, ys, yo)
	return { X = { Scale = xs, Offset = xo }, Y = { Scale = ys, Offset = yo } }
end
UDim2 = {
	new = newUDim2,
	fromOffset = function(x, y) return newUDim2(0, x, 0, y) end,
	fromScale = function(x, y) return newUDim2(x, 0, y, 0) end,
}
UDim = { new = function(s, o) return { Scale = s, Offset = o } end }

local function c3(r, g, b)
	return { R = r / 255, G = g / 255, B = b / 255 }
end
Color3 = { fromRGB = c3, new = c3 }
Color3.fromHSV = function() return c3(0, 0, 0) end
Color3.fromHex = function() return c3(0, 0, 0) end

-- ------------------------------------------------------------- Instance

local VALID = {
	ScreenGui = true, Frame = true, TextLabel = true, TextButton = true,
	TextBox = true, UICorner = true, UIPadding = true, ImageLabel = true,
}

-- Roblox co bang Enum toan cuc. Loader dung Enum.Font, Enum.TextXAlignment,
-- Enum.TextYAlignment. Thieu la buildUI chet ngay dong dau tien dat Font.
Enum = {
	Font = {
		Code = "Code", Gotham = "Gotham", GothamBold = "GothamBold",
		SourceSans = "SourceSans", Arial = "Arial",
	},
	TextXAlignment = { Left = "Left", Center = "Center", Right = "Right" },
	TextYAlignment = { Top = "Top", Center = "Center", Bottom = "Bottom" },
}

local created = {}

local function makeInstance(class)
	if not VALID[class] then
		error("Instance.new: lop khong hop le: " .. tostring(class), 2)
	end
	local obj = { ClassName = class, _children = {}, _signals = {} }

	-- thuoc tinh mac dinh, dung kieu
	obj.Size = newUDim2(0, 0, 0, 0)
	obj.Position = newUDim2(0, 0, 0, 0)
	obj.BackgroundColor3 = c3(255, 255, 255)
	obj.TextColor3 = c3(0, 0, 0)
	obj.BorderSizePixel = 1
	obj.BackgroundTransparency = 0
	obj.Text = ""
	obj.Name = class
	obj.Visible = true
	obj.Active = false
	obj.MultiLine = false
	obj.TextEditable = true
	obj.ClearTextOnFocus = true
	obj.TextSize = 14
	obj.Font = "Code"
	obj.DisplayOrder = 0
	obj.ResetOnSpawn = true
	obj.IgnoreGuiInset = false
	obj.TextXAlignment = "Center"
	obj.TextYAlignment = "Center"
	obj.CornerRadius = UDim.new(0, 0)

	local meta = {}

	-- Roblox that: gan Parent la dua vao danh sach con cua cha.
	-- Gia lap ma chi gan bien thi FindFirstChild/ WaitForChild trang tay,
	-- buildUI tuong that bai.
	--
	-- Parent la truong dac biet: ghi qua __newindex, doc qua __index.
	-- Thieu __index la doc ra nil mai.
	meta.__newindex = function(t, k, v)
		if k == "Parent" then
			local old = rawget(t, "_parent")
			if old and old._children then
				for i = #old._children, 1, -1 do
					if old._children[i] == t then
						table.remove(old._children, i)
					end
				end
			end
			rawset(t, "_parent", v)
			if v and v._children and v ~= t then
				v._children[#v._children + 1] = t
			end
			return
		end
		rawset(t, k, v)
	end

	meta.__index = function(t, k)
		if k == "Parent" then
			return rawget(t, "_parent")
		end
		return nil
	end

	setmetatable(obj, meta)

	rawset(obj, "_parent", nil)

	-- Signals
	local function signal(name)
		local s = obj._signals[name]
		if not s then
			s = { _handlers = {} }
			function s:Connect(fn)
				self._handlers[#self._handlers + 1] = fn
				return { Disconnect = function() end }
			end
			function s:Wait() return nil end
			function s:Fire(...)
				for _, fn in ipairs(self._handlers) do
					local ok, err = pcall(fn, ...)
					if not ok then
						H.errors[#H.errors + 1] = name .. " handler: " .. tostring(err)
					end
				end
			end
			obj._signals[name] = s
		end
		return s
	end

	obj.MouseButton1Click = signal("MouseButton1Click")
	obj.MouseButton2Click = signal("MouseButton2Click")

	function obj:Destroy()
		self._destroyed = true
	end

	function obj:FindFirstChild(n)
		for _, c in ipairs(self._children) do
			if c.Name == n then return c end
		end
		return nil
	end

	function obj:WaitForChild(n, _t)
		local c = self:FindFirstChild(n)
		if c then return c end
		-- Gia lap: khong bao gio xuat hien -> tra nil ngay, khong treo.
		return nil
	end

	function obj:GetChildren() return self._children end
	function obj:IsA(c) return self.ClassName == c end

	created[#created + 1] = obj
	return obj
end

Instance = { new = makeInstance }

-- ---------------------------------------------------------------- game

local services = {}

local playerGui = makeInstance("Frame")
playerGui.Name = "PlayerGui"

local coreGui = makeInstance("Frame")
coreGui.Name = "CoreGui"

local localPlayer = makeInstance("Frame")
localPlayer.Name = "LocalPlayer"

local fakeGui = makeInstance("Frame")
fakeGui.Name = "PlayerGui"
fakeGui.Parent = localPlayer

services.Players = {
	LocalPlayer = localPlayer,
}
services.CoreGui = coreGui

-- Game co ten de detect module
local gameName = H.gameName or "Blox Fruits"

game = {
	Name = gameName,
	PlaceId = 2753915549,
	GetService = function(_, name)
		if name == "Players" then return services.Players end
		if name == "CoreGui" then return services.CoreGui end
		if name == "MarketplaceService" then
			return {
				GetProductInfo = function() error("GetProductInfo phai khong duoc goi") end,
			}
		end
		return nil
	end,
	HttpGet = function(_, url)
		H.httpCalls = H.httpCalls or {}
		H.httpCalls[#H.httpCalls + 1] = url
		local body = H.httpResponse and H.httpResponse(url)
		if body == nil then
			error("HttpGet: khong co phan hoi cho " .. tostring(url))
		end
		return body
	end,
}

-- -------------------------------------------------------------- getgenv

-- Payload chay qua loadstring phai thay dung nhung global ma loader thay:
-- getgenv, print, warn, task, tick, Instance, game. Deu nam trong _ENV cua
-- chunk harness nay. Giu tham chieu roi cho loadstring dung chinh no.
local GENV = _ENV
local env = GENV

function getgenv() return GENV end

-- ------------------------------------------------------------- loadstring

function loadstring(src, chunkname)
	if type(src) ~= "string" then
		return nil, "source khong phai string"
	end
	local fn, err = load(src, chunkname or "=chunk", "t", env)
	return fn, err
end

function setfenv(_fn, _t) return _fn end

-- Giu ban goc truoc khi ghi de. Khong luu lai la tu nuot output.
local realPrint = print
local realWarn = warn or function() end

H.realPrint = realPrint
H.created = created

-- Loader goi print/warn. Cho chung chay that de thay loi.
-- Ghi de sau khi da luu lai, va bang wrapper chay tren ban goc.
print = function(...)
	realPrint(...)
end
warn = function(...)
	realWarn("[warn]", ...)
end

return H

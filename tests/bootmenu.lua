-- FreeBSD's own boot-menu code (/boot/lua/drawer.lua) drawing our brand and logo on a pretend text screen.
--   flua bootmenu.lua TREE [graphics]
local tree, graphics = arg[1], arg[2] == "graphics"
local env = {console = "efi", loader_brand = "pangeahillsbsd", loader_logo = "pangeahillsbsd", loader_menu_title = "Welcome to PangeaHillsBSD"}
local grid, cx, cy = {}, 1, 1
local function put(s)
	for ch in tostring(s):gsub("\27%[[%d;]*m", ""):gmatch(".") do
		if ch == "\n" then cx, cy = 1, cy + 1 else
			grid[cy] = grid[cy] or {}; grid[cy][cx] = ch; cx = cx + 1
		end
	end
end
loader = {getenv = function(k) return env[k] end, setenv = function(k, v) env[k] = v end, printc = put, lua_path = "/boot/lua"}
printc = put
if graphics then
	loader.term_putimage = function(file, x, y) print("picture " .. file .. " at " .. x .. "," .. y); return true end
	loader.fb_bezier = function() end; loader.fb_drawrect = function() end; loader.term_drawrect = function() end
	loader.fb_putimage = function() return true end
end
function try_include(name)
	for _, dir in ipairs({tree .. "/boot/lua/", "/boot/lua/"}) do
		local f = io.open(dir .. name .. ".lua")
		if f then f:close(); return dofile(dir .. name .. ".lua") end
	end
end
package.path = "/boot/lua/?.lua"
package.loaded.screen = {setcursor = function(x, y) cx, cy = math.floor(x), math.floor(y) end, clear = function() end, defcursor = function() end,
	default_x = 0, default_y = 25}
package.loaded.color = {isEnabled = function() return true end, escapefg = function() return "" end, resetfg = function() return "" end,
	escapebg = function() return "" end, resetbg = function() return "" end, highlight = function(s) return s end, default = function() return "" end}
-- the constants drawer.lua indexes its tables with
local core = {hasUnicode = function() return false end, KEY_BACKSPACE = 8, MENU_RETURN = "return", MENU_ENTRY = "entry", MENU_SEPARATOR = "separator",
	MENU_SUBMENU = "submenu", MENU_CAROUSEL_ENTRY = "carousel_entry"}
package.loaded.core = core
for k, v in pairs({isSerialConsole = function() return not graphics end, isMenuSkipped = function() return false end,
	getACPI = function() return true end, isUEFIBoot = function() return true end, isFramebufferConsole = function() return graphics end,
	isSystem386 = function() return false end}) do core[k] = v end
package.loaded.config = {}
local drawer = require("drawer")
drawer.drawscreen({entries = {{entry_type = "entry", name = "Boot Multi user [Enter]", alias = {}}}, name = "x"})
for y = 1, 26 do
	local line = ""
	for x = 1, 80 do line = line .. (grid[y] and grid[y][x] or " ") end
	print((line:gsub("%s+$", "")))
end

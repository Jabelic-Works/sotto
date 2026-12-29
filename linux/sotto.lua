-- Optional Hyprland integration. Listen only while Sotto's overlay is mapped.
-- A disabled binding leaves the application's normal Escape handling intact.
local panel, first
local escape = hl.bind("Escape", function()
  if not panel then return end
  if first then
    first = nil
    -- Only signal the process that owns the currently mapped Sotto layer.
    for _, layer in ipairs(hl.get_layers({ namespace = "sotto" })) do
      if layer.mapped and layer.address == panel and layer.pid > 1 then
        hl.exec_cmd(string.format("kill -USR1 %d", layer.pid))
        return
      end
    end
    return
  end

  local tap = {}
  first = tap
  hl.timer(function()
    if first == tap then first = nil end
  end, { type = "oneshot", timeout = 600 })
end, { description = "Sotto: dismiss on double Escape" })

local function set_panel(address)
  panel, first = address, nil
  escape:set_enabled(address ~= nil)
end

hl.on("layer.opened", function(layer)
  if layer.namespace == "sotto" then set_panel(layer.address) end
end)

hl.on("layer.closed", function(layer)
  if layer.namespace == "sotto" and layer.address == panel then set_panel(nil) end
end)

-- A reload while translating does not produce a new layer.opened event.
local function refresh()
  set_panel(nil)
  for _, layer in ipairs(hl.get_layers({ namespace = "sotto" })) do
    if layer.mapped then set_panel(layer.address) end
  end
end
hl.on("config.reloaded", refresh)
refresh()

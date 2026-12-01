-- Installed on demand by the cheat sheet. Keep only the current held set in
-- compositor memory. Polling renews the lease, so a dead shell stops tracking.
local held = {}
local pending = {}
local deadline = 0
local source = { holdDelayMs = 150 }

if hl._ntwCheatSheetHeld then
  hl._ntwCheatSheetHeld.stop()
end

function source.stop()
  deadline = 0
  held = {}
  pending = {}
  return "stopped"
end

function source.poll()
  local now = os.time()
  if now >= deadline and deadline ~= 0 then source.stop() end
  deadline = now + 2
  local codes = {}
  for code in pairs(held) do codes[#codes + 1] = code end
  table.sort(codes)
  return "held:" .. table.concat(codes, ",")
end

hl.on("input.keyboard.key", function(code, _, state)
  if os.time() >= deadline then
    if deadline ~= 0 then source.stop() end
  elseif state == 1 then
    local press = {}
    pending[code] = press
    hl.timer(function()
      if pending[code] ~= press then return end
      pending[code] = nil
      if os.time() < deadline then held[code] = true end
    end, { timeout = source.holdDelayMs, type = "oneshot" })
  elseif state == 0 then
    pending[code] = nil
    held[code] = nil
  end
end)

hl._ntwCheatSheetHeld = source
return source

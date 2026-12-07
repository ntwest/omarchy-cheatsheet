-- Installed on demand by the cheat sheet. Keep only the current held set in
-- compositor memory. A slow heartbeat renews the lease, so a dead shell stops
-- tracking. Held-key changes are pushed via Hyprland's custom event dispatcher.
local held = {}
local pending = {}
local downCount = {}
local deadline = 0
local lastEmitted = ""
local eventPrefix = "ntw.cheatsheet:held:"
local source = { version = 3, holdDelayMs = 150, leaseSeconds = 15, pushEvents = true }

if hl._ntwCheatSheetHeld then
  hl._ntwCheatSheetHeld.stop()
end

local function formatHeld()
  local codes = {}
  for code in pairs(held) do codes[#codes + 1] = code end
  table.sort(codes)
  return table.concat(codes, ",")
end

local function emit()
  local current = formatHeld()
  if current == lastEmitted then return end
  lastEmitted = current
  if hl.dispatch and hl.dsp and hl.dsp.event then
    hl.dispatch(hl.dsp.event(eventPrefix .. current))
  end
end

function source.stop()
  deadline = 0
  held = {}
  pending = {}
  downCount = {}
  emit()
  return "stopped"
end

function source.poll()
  local now = os.time()
  if now >= deadline and deadline ~= 0 then source.stop() end
  deadline = now + source.leaseSeconds
  local current = formatHeld()
  lastEmitted = current
  return "held:" .. current
end

hl.on("input.keyboard.key", function(code, _, state)
  if os.time() >= deadline then
    if deadline ~= 0 then source.stop() end
  elseif state == 1 then
    local count = (downCount[code] or 0) + 1
    downCount[code] = count
    if held[code] or pending[code] then return end
    local press = {}
    pending[code] = press
    hl.timer(function()
      if pending[code] ~= press then return end
      pending[code] = nil
      if os.time() < deadline and (downCount[code] or 0) > 0 then
        held[code] = true
        emit()
      end
    end, { timeout = source.holdDelayMs, type = "oneshot" })
  elseif state == 0 then
    local count = (downCount[code] or 0) - 1
    if count > 0 then
      downCount[code] = count
      return
    end
    downCount[code] = nil
    pending[code] = nil
    if held[code] then
      held[code] = nil
      emit()
    end
  end
end)

hl._ntwCheatSheetHeld = source
return source

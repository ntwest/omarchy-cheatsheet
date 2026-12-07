-- Installed on demand by the cheat sheet. Keep only the current held set in
-- compositor memory. A slow heartbeat renews the lease, so a dead shell stops
-- tracking. Held-key changes are pushed via Hyprland's custom event dispatcher.
local held = {}
local pending = {}
local downCount = {}
local deadline = 0
local lastEmitted = ""
local eventPrefix = "ntw.cheatsheet:held:"
local source = { version = 5, holdDelayMs = 150, leaseSeconds = 15, pushEvents = true }
-- Modifiers never auto-repeat as virtual tap pairs; a single release always clears them.
local modifierCodes = {
  [37] = true, [105] = true, -- Ctrl L/R
  [50] = true, [62] = true,  -- Shift L/R
  [64] = true, [108] = true, -- Alt L/R
  [133] = true, [134] = true -- Super L/R
}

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

local function clearAll()
  held = {}
  pending = {}
  downCount = {}
  emit()
end

local function reconcileHeld()
  if type(hl.is_key_down) ~= "function" then return end
  local changed = false
  for code in pairs(held) do
    local down = hl.is_key_down(code) or (code > 8 and hl.is_key_down(code - 8))
    if not down then
      held[code] = nil
      pending[code] = nil
      downCount[code] = nil
      changed = true
    end
  end
  if changed then emit() end
end

function source.stop()
  deadline = 0
  clearAll()
  return "stopped"
end

function source.poll()
  local now = os.time()
  if now >= deadline and deadline ~= 0 then source.stop() end
  deadline = now + source.leaseSeconds
  reconcileHeld()
  local current = formatHeld()
  lastEmitted = current
  return "held:" .. current
end

local function scheduleReconcile(layer)
  if os.time() >= deadline then return end
  local ns = type(layer) == "table" and tostring(layer.namespace or "") or tostring(layer or "")
  if ns == "ntw-cheatsheet" or ns == "ntw-cheatsheet-backdrop" then return end
  reconcileHeld()
  hl.timer(function()
    if os.time() < deadline then reconcileHeld() end
  end, { timeout = 30, type = "oneshot" })
end

hl.on("layer.opened", scheduleReconcile)
hl.on("layer.closed", scheduleReconcile)

hl.on("input.keyboard.key", function(code, _, state)
  if os.time() >= deadline then
    if deadline ~= 0 then source.stop() end
  elseif state == 1 then
    if modifierCodes[code] then
      downCount[code] = 1
    else
      local count = (downCount[code] or 0) + 1
      downCount[code] = count > 2 and 2 or count
    end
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
    if not modifierCodes[code] then
      local count = (downCount[code] or 0) - 1
      if count > 0 then
        downCount[code] = count
        return
      end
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

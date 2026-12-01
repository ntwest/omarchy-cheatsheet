local keyboard
local elapsed = 0
local timers = {}

hl = {
  on = function(event, callback)
    assert(event == "input.keyboard.key")
    keyboard = callback
  end,
  timer = function(callback, options)
    assert(options.type == "oneshot")
    timers[#timers + 1] = { callback = callback, due = elapsed + options.timeout }
  end,
}

local function advance(ms)
  elapsed = elapsed + ms
  for _, timer in ipairs(timers) do
    if timer.due and timer.due <= elapsed then
      timer.due = nil
      timer.callback()
    end
  end
end

local held = dofile("HeldKeys.lua")
assert(held.poll() == "held:")
keyboard(74, 0, 1)
advance(50)
assert(held.poll() == "held:", "a short press stays dark")
keyboard(74, 0, 0)
keyboard(74, 0, 1)
advance(100)
assert(held.poll() == "held:", "a second press starts its own delay")
advance(50)
assert(held.poll() == "held:74", "holding for 150 ms highlights")
keyboard(74, 0, 0)
assert(held.poll() == "held:", "a release clears the highlight")
keyboard(74, 0, 1)
advance(150)
assert(held.poll() == "held:74", "a later sustained hold also highlights")
held.stop()
advance(150)
assert(held.poll() == "held:", "stopping clears held keys")
keyboard(74, 0, 1)
held.stop()
held.poll()
advance(150)
assert(held.poll() == "held:", "stopping also cancels pending presses")
print("Held key delay checks passed")

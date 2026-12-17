local now = 100
local keyboard
local timers = {}
local events = {}

os.time = function() return now end
hl = {
  on = function(event, callback)
    if event == "input.keyboard.key" then keyboard = callback end
  end,
  is_locked = function() return false end,
  timer = function(callback) timers[#timers + 1] = callback end,
  dsp = { event = function(payload) return payload end },
  dispatch = function(payload) events[#events + 1] = payload end,
}

local held = dofile("ui/HeldKeys.lua")
held.poll()
keyboard(74, 0, 1)
timers[1]()
assert(events[1] == "ntw.cheatsheet:held:74")

now = now + held.leaseSeconds
keyboard(75, 0, 1)
assert(#events == 2 and events[2] == "ntw.cheatsheet:held:", "an event at expiry clears held keys")
assert(#timers == 1, "an event at expiry does not schedule another hold")
keyboard(75, 0, 1)
assert(#events == 2 and #timers == 1, "events stay idle until the next poll")

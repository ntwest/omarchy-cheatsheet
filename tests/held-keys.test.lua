local keyboard
local elapsed = 0
local timers = {}
local events = {}

hl = {
  on = function(event, callback)
    assert(event == "input.keyboard.key")
    keyboard = callback
  end,
  timer = function(callback, options)
    assert(options.type == "oneshot")
    timers[#timers + 1] = { callback = callback, due = elapsed + options.timeout }
  end,
  dsp = {
    event = function(payload)
      return { kind = "event", payload = payload }
    end,
  },
  dispatch = function(dispatcher)
    assert(dispatcher.kind == "event")
    events[#events + 1] = dispatcher.payload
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

local held = dofile("ui/HeldKeys.lua")
assert(held.pushEvents == true)
assert(held.poll() == "held:")
assert(#events == 0, "initial poll emits no redundant event")
keyboard(74, 0, 1)
advance(50)
assert(held.poll() == "held:", "a short press stays dark")
assert(#events == 0, "a short press emits no event")
keyboard(74, 0, 0)
keyboard(74, 0, 1)
advance(100)
assert(held.poll() == "held:", "a second press starts its own delay")
advance(50)
assert(held.poll() == "held:74", "holding for 150 ms highlights")
assert(#events == 1 and events[1] == "ntw.cheatsheet:held:74", "holding for 150 ms pushes held event")
keyboard(74, 0, 0)
assert(#events == 2 and events[2] == "ntw.cheatsheet:held:", "releasing pushes empty held event")
assert(held.poll() == "held:", "a release clears the highlight")
keyboard(74, 0, 1)
advance(150)
assert(#events == 3 and events[3] == "ntw.cheatsheet:held:74", "a later sustained hold also pushes")
assert(held.poll() == "held:74", "a later sustained hold also highlights")
held.stop()
assert(#events == 4 and events[4] == "ntw.cheatsheet:held:", "stopping clears and pushes empty held event")
advance(150)
assert(held.poll() == "held:", "stopping clears held keys")
keyboard(74, 0, 1)
held.stop()
held.poll()
advance(150)
assert(held.poll() == "held:", "stopping also cancels pending presses")
assert(#events == 4, "stopping while empty emits no duplicate event")
-- Virtual keyboard (e.g. fcitx5) forwarding synthetic press+release taps while
-- the physical key stays held must not cancel or clear the highlight.
keyboard(116, 0, 1) -- physical key down
keyboard(116, 0, 1) -- virtual keyboard tap down
keyboard(116, 0, 0) -- virtual keyboard tap up
advance(150)
assert(held.poll() == "held:116", "virtual tap release does not cancel physical hold")
keyboard(116, 0, 1) -- virtual keyboard repeat tap down
keyboard(116, 0, 0) -- virtual keyboard repeat tap up
assert(held.poll() == "held:116", "virtual repeat release keeps physical hold highlighted")
keyboard(116, 0, 0) -- physical key up
assert(held.poll() == "held:", "physical release clears highlight")
print("Held key delay and push event checks passed")

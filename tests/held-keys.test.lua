local keyboard
local handlers = {}
local physicalDown = {}
local compositorLocked = false
local elapsed = 0
local timers = {}
local events = {}

hl = {
  on = function(event, callback)
    assert(
      event == "input.keyboard.key"
        or event == "layer.opened"
        or event == "layer.closed"
        or event == "session.lock"
        or event == "lock"
    )
    handlers[event] = callback
    if event == "input.keyboard.key" then
      keyboard = callback
    end
  end,
  is_locked = function()
    return compositorLocked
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
-- Modifiers never stay stuck when duplicate state=1 presses occur before release.
keyboard(133, 0, 1)
keyboard(133, 0, 1)
advance(150)
assert(held.poll() == "held:133", "modifier highlights while held")
keyboard(133, 0, 0)
assert(held.poll() == "held:", "single release clears modifier even after duplicate press")
-- Opening/closing an external overlay reconciles against physical key state:
-- keys still held stay highlighted, while keys whose release was dropped clear.
hl.is_key_down = function(code)
  return physicalDown[code] == true
end
physicalDown[37] = true
physicalDown[133] = true
keyboard(37, 0, 1)
keyboard(133, 0, 1)
advance(150)
assert(held.poll() == "held:37,133", "modifiers held before overlay opens")
handlers["layer.opened"]({ namespace = "omarchy-keyboard-panel" })
assert(held.poll() == "held:37,133", "keys still physically held remain highlighted on layer.opened")
physicalDown[37] = false -- release dropped while overlay grabbed focus
handlers["layer.closed"]({ namespace = "omarchy-keyboard-panel" })
assert(held.poll() == "held:133", "dropped release clears while still-held key stays highlighted")
physicalDown[133] = false
advance(30)
assert(held.poll() == "held:", "deferred reconcile clears remaining dropped release")

-- Lock transition during an active lease and pending hold:
-- 1) Explicit source.lock() while one key is held and another is pending,
--    plus stale-generation poll() cannot re-arm capture after lock.
hl.is_key_down = nil
local eventsBeforeLock = #events
local preLockGen = held.gen()
keyboard(37, 0, 1)
advance(150)
assert(held.poll(preLockGen) == "held:37", "key is held before lock")
assert(#events == eventsBeforeLock + 1 and events[#events] == "ntw.cheatsheet:held:37")
keyboard(45, 0, 1) -- pending hold (< 150 ms)
advance(50)
assert(held.lock() == "locked", "lock() returns locked")
assert(held.gen() == preLockGen + 1, "lock() increments lockGeneration")
assert(#events == eventsBeforeLock + 2 and events[#events] == "ntw.cheatsheet:held:", "lock clears held key via empty event")
-- An in-flight poll() carrying the pre-lock generation MUST fail closed and not re-arm capture.
assert(held.poll(preLockGen) == "locked", "stale-generation poll cannot unlock after lock")
assert(held.poll() == "locked", "poll without expectedGen cannot unlock after lock")
advance(150) -- pending timer fires after lock
assert(#events == eventsBeforeLock + 2, "pending hold timer does not publish after lock")
-- Pressing and holding keys while locked must never capture or publish.
keyboard(46, 0, 1)
advance(200)
assert(#events == eventsBeforeLock + 2, "key presses during lock are not published")

-- 2) Compositor-reported lock (hl.is_locked() == true) during active lease + pending hold.
compositorLocked = false
assert(held.poll(held.gen()) == "held:", "poll with current generation resumes cleanly after unlock")
local eventsBeforeCompLock = #events
keyboard(50, 0, 1)
advance(150)
assert(held.poll(held.gen()) == "held:50", "key is held before compositor lock")
assert(#events == eventsBeforeCompLock + 1 and events[#events] == "ntw.cheatsheet:held:50")
keyboard(51, 0, 1) -- pending hold
advance(50)
compositorLocked = true
advance(150) -- pending timer fires while compositor is locked
assert(#events == eventsBeforeCompLock + 2 and events[#events] == "ntw.cheatsheet:held:", "compositor lock clears held key and suppresses pending hold")
-- Polling while compositor is locked must fail closed and not renew the lease.
assert(held.poll(held.gen()) == "locked", "poll fails closed while compositor is locked")
keyboard(52, 0, 1)
advance(200)
assert(#events == eventsBeforeCompLock + 2, "key presses while compositor is locked are never published")

-- 3) Compositor session.lock event during active lease + pending hold.
compositorLocked = false
assert(held.poll(held.gen()) == "held:", "poll resumes after compositor unlock")
local eventsBeforeEventLock = #events
keyboard(64, 0, 1)
advance(150)
assert(#events == eventsBeforeEventLock + 1 and events[#events] == "ntw.cheatsheet:held:64")
keyboard(65, 0, 1) -- pending hold
advance(50)
handlers["session.lock"]()
assert(#events == eventsBeforeEventLock + 2 and events[#events] == "ntw.cheatsheet:held:", "session.lock event immediately clears held keys")
advance(150)
assert(#events == eventsBeforeEventLock + 2, "pending hold does not publish after session.lock event")

-- 4) Hyprland v0.57.2 surface (no hl.is_locked, hl.is_key_down present):
--    MUST NOT attach input.keyboard.key; runs in modifier-only mode via hl.is_key_down,
--    only queries Shift when Ctrl/Alt/Super is held, and honors lock() + sticky lockGeneration.
keyboard = nil
handlers = {}
timers = {}
local queriedSyms = {}
local symDown = {}
hl.is_locked = nil
hl.is_session_locked = nil
hl.is_key_down = function(sym)
  queriedSyms[sym] = (queriedSyms[sym] or 0) + 1
  return symDown[sym] == true
end
local held57 = dofile("ui/HeldKeys.lua")
assert(held57.mode == "modifiers", "v0.57.2 uses modifier-only mode")
assert(keyboard == nil, "v0.57.2 MUST NOT register input.keyboard.key")
local gen57 = held57.gen()
assert(held57.poll(gen57) == "held:", "v0.57.2 poll arms when unlocked")
-- Bare Shift alone must never be queried or highlighted.
queriedSyms = {}
symDown = { Shift_L = true }
advance(75)
assert(held57.poll(gen57) == "held:", "bare Shift is not highlighted in modifier-only mode")
assert(queriedSyms["Shift_L"] == nil and queriedSyms["Shift_R"] == nil, "bare Shift is never queried when no primary modifier is down")
-- Super + Shift highlights both via 75 ms poller push event.
local eventsBeforeMod = #events
symDown = { Super_L = true, Shift_L = true }
advance(75)
assert(#events == eventsBeforeMod + 1 and events[#events] == "ntw.cheatsheet:held:50,133", "Super+Shift highlights in modifier-only mode")
assert(held57.poll(gen57) == "held:50,133", "poll returns active Super+Shift chord")
-- Releasing Super drops Shift too (even if Shift_L is still held).
symDown = { Shift_L = true }
advance(75)
assert(#events == eventsBeforeMod + 2 and events[#events] == "ntw.cheatsheet:held:", "releasing primary modifier clears chord even if Shift stays down")
-- Explicit lock() clears active modifier, stops poller, and blocks stale-generation poll().
symDown = { Control_L = true, Alt_R = true }
advance(75)
assert(events[#events] == "ntw.cheatsheet:held:37,108", "Ctrl+AltGr highlights")
local eventsBefore57Lock = #events
assert(held57.lock() == "locked", "v0.57.2 lock() revokes lease immediately")
assert(#events == eventsBefore57Lock + 1 and events[#events] == "ntw.cheatsheet:held:", "v0.57.2 lock() clears held modifiers")
assert(held57.poll(gen57) == "locked", "v0.57.2 stale-generation poll cannot re-arm")
queriedSyms = {}
advance(300)
assert(next(queriedSyms) == nil, "modifier poller stops querying while locked")
assert(#events == eventsBefore57Lock + 1, "no events published while locked")
symDown = {}
assert(held57.poll(held57.gen()) == "held:", "v0.57.2 resumes cleanly on unlocked poll with current generation")
held57.stop()

-- 5) Compositor with neither synchronous lock check nor hl.is_key_down fails closed.
keyboard = nil
handlers = {}
hl.is_locked = nil
hl.is_session_locked = nil
hl.is_key_down = nil
local heldUnsupported = dofile("ui/HeldKeys.lua")
assert(heldUnsupported.mode == "unsupported", "missing both APIs reports unsupported mode")
assert(keyboard == nil, "unsupported compositor never attaches input.keyboard.key")
assert(heldUnsupported.poll(heldUnsupported.gen()) == "unsupported", "unsupported compositor fails closed")

print("Held key delay, push event, modifier-only, and lock boundary checks passed")

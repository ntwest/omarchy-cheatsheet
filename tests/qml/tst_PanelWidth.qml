import QtQuick
import QtTest
import "../../lib/WindowChrome.js" as WindowChrome

TestCase {
  name: "PanelWidth"

  function test_default_width_and_override_bounds() {
    compare(WindowChrome.resolveWidth(1440, { fraction: 0.13, override: 0, min: 210, defaultMin: 240, max: 640, defaultMax: 420 }), 240);
    compare(WindowChrome.resolveWidth(1920, { fraction: 0.13, override: 0, min: 210, defaultMin: 240, max: 640, defaultMax: 420 }), 250);
    compare(WindowChrome.resolveWidth(2560, { fraction: 0.13, override: 0, min: 210, defaultMin: 240, max: 640, defaultMax: 420 }), 333);
    compare(WindowChrome.resolveWidth(5120, { fraction: 0.13, override: 0, min: 210, defaultMin: 240, max: 640, defaultMax: 420 }), 420);
    compare(WindowChrome.resolveWidth(1920, { fraction: 0.10, override: 370, min: 210, max: 640, defaultMax: 420 }), 370);
    compare(WindowChrome.resolveWidth(1920, { fraction: 0.10, override: 800, min: 210, max: 640, defaultMax: 420 }), 640);
    compare(WindowChrome.resolveWidth(1200, { fraction: 0.10, override: 640, min: 210, max: 640, defaultMax: 420 }), 540);
  }

  function test_widen_and_narrow_steps_clamp_cleanly() {
    var width = WindowChrome.resolveWidth(1920, { fraction: 0.10, override: 0, min: 210, max: 640, defaultMax: 420 });
    width = WindowChrome.stepWidth(width, 40, 210, 640, 1920);
    compare(width, 250);
    width = WindowChrome.stepWidth(width, -80, 210, 640, 1920);
    compare(width, 210);
    width = WindowChrome.stepWidth(620, 40, 210, 640, 1920);
    compare(width, 640);
  }

  function test_payload_and_step_parsing() {
    var parsed = WindowChrome.parsePayload('{"step": 55}');
    compare(WindowChrome.parseStep(parsed, 40), 55);
    compare(WindowChrome.parseStep(WindowChrome.parsePayload("bad"), 40), 40);
    compare(WindowChrome.parseStep({ step: 0 }, 40), 40);
  }

  function test_horizontal_height_bounds_and_steps() {
    compare(WindowChrome.resolveHeight(1080, { fraction: 0.25, override: 0, min: 180, max: 640, defaultMin: 220 }), 270);
    compare(WindowChrome.resolveHeight(720, { fraction: 0.25, override: 0, min: 180, max: 640, defaultMin: 220 }), 220);
    compare(WindowChrome.resolveHeight(1080, { fraction: 0.25, override: 640, min: 180, max: 640, defaultMin: 220 }), 540);
    compare(WindowChrome.resolveHeight(1440, { fraction: 0.25, override: 640, min: 180, max: 640, defaultMin: 220 }), 640);
    var height = WindowChrome.stepHeight(270, 40, 180, 640, 1080);
    compare(height, 310);
    height = WindowChrome.stepHeight(height, -200, 180, 640, 1080);
    compare(height, 180);
  }

  function test_separate_lr_and_tb_prefs_roundtrip() {
    var saved = WindowChrome.serializePrefs(330, 350);
    var parsed = WindowChrome.parsePrefs(saved);
    compare(parsed.railWidth, 330);
    compare(parsed.horizontalHeight, 350);
    var partial = WindowChrome.parsePrefs(WindowChrome.serializePrefs(0, 310));
    compare(partial.railWidth, 0);
    compare(partial.horizontalHeight, 310);
  }
}

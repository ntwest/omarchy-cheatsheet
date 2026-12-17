import QtQuick
import QtTest
import "../../ui"
import "../../lib/ShortcutTransforms.js" as Shortcuts

TestCase {
  name: "KeyCombo"
  when: windowShown
  width: 400
  height: 200

  Component {
    id: comboComponent
    KeyCombo {
      fontSize: 10
      symbolSize: 12
      returnSize: 14
    }
  }

  function test_pressed_keys_highlight_only_matching_caps() {
    var combo = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("Ctrl + F8 / F9"),
      pressedKeys: { "⌃": true, "F8": true }
    });
    verify(combo !== null);
    var caps = combo.children[0].children;
    var labels = function() {
      return caps.filter(function(cap) { return cap.pressed === true; })
        .map(function(cap) { return cap.modelData.label; });
    };
    compare(labels(), ["⌃", "F8"]);
    combo.pressedKeys = {};
    compare(labels(), []);
  }

  function test_chords_fit_their_measured_width_data() {
    return [
      { tag: "period and comma", text: "⌥\u202f(./,)" },
      { tag: "commas and periods with modifiers", text: "⌃\u202f⇧\u202f(./,)" },
      { tag: "bracket alternatives", text: "⌥\u202f([/])" },
      { tag: "prefix release", text: "⌃\u202fSpace then Q" },
      { tag: "prefix followed by comma key", text: "⌃\u202fSpace then ," }
    ];
  }

  function test_chords_fit_their_measured_width(data) {
    var combo = createTemporaryObject(comboComponent, this, { text: data.text });
    verify(combo !== null);
    tryVerify(function() { return combo.contentHeight > 0; });
    var count = 0;
    for (var i = 0; i < combo.children[0].children.length; i++) {
      var cap = combo.children[0].children[i];
      if (cap.modelData !== undefined && !cap.modelData.gap) {
        count++;
        compare(cap.y, 0, "A key should not wrap when the chord has its full measured width: " + cap.modelData.label);
        verify(cap.x + cap.width <= combo.width + 0.01);
        compare(cap.children[1].lineCount, 1, "A key label should stay on one line");
        verify(cap.children[1].paintedWidth <= cap.width - (cap.modelData.separator ? 0 : 2) + 0.01);
      }
    }
    verify(count >= 3);
  }

  function test_key_tokens_data() {
    return [
      { tag: "modifier and page", text: "Ctrl + Page Up", labels: ["⌃", "Pg↑"], separators: [] },
      { tag: "slash alternatives", text: "/ / ?", labels: ["/", "|", "?"], separators: ["|"] },
      { tag: "literal slash chord", text: "Ctrl + /", labels: ["⌃", "/"], separators: [] },
      { tag: "sequence", text: "g b", labels: ["g", "b"], separators: [] },
      { tag: "prefix", text: "Space then c", labels: ["Space", ",", "c"], separators: [","] },
      { tag: "plus", text: "Ctrl + plus / minus", labels: ["⌃", "+", "|", "-"], separators: ["|"] },
      { tag: "choices", text: "Ctrl + Alt + (T/R/W)", labels: ["⌃", "⌥", "T", "|", "R", "|", "W"], separators: ["|", "|"] },
      { tag: "page choices", text: "Ctrl + Alt + (PageUp/PageDown)", labels: ["⌃", "⌥", "Pg↑", "|", "Pg↓"], separators: ["|"] },
      { tag: "parenthesis left", text: "(", labels: ["("], separators: [] },
      { tag: "parenthesis right", text: ")", labels: [")"], separators: [] },
      { tag: "brace left", text: "{", labels: ["{"], separators: [] },
      { tag: "brace right", text: "}", labels: ["}"], separators: [] },
      { tag: "legacy alternatives", text: "Ctrl + Alt + [ / ]", labels: ["⌃", "⌥", "[", "|", "]"], separators: ["|"] },
      { tag: "prefix and literal comma", text: "Ctrl + Space then ,", labels: ["⌃", "Space", ",", ","], separators: [","] },
      { tag: "comma chord", text: "Alt + ,", labels: ["⌥", ","], separators: [] },
      { tag: "four arrows as alternatives", text: "SUPER + SHIFT + ALT + (Left/Right/Up/Down)", labels: ["❖", "⌥", "⇧", "←", "|", "→", "|", "↑", "|", "↓"], separators: ["|", "|", "|"] }
    ];
  }

  function test_key_tokens(data) {
    var combo = createTemporaryObject(comboComponent, this, { text: Shortcuts.compactKeys(data.text) });
    verify(combo !== null);
    var tokens = combo.tokens.filter(function(token) { return !token.gap; });
    compare(tokens.map(function(token) { return token.label; }), data.labels);
    compare(tokens.filter(function(token) { return token.separator; }).map(function(token) { return token.label; }), data.separators);
  }

  function test_prefix_and_alternative_spacing() {
    var combo = createTemporaryObject(comboComponent, this, { text: "Space then Q" });
    var comma = combo.tokens.findIndex(function(token) { return token.label === "," && token.separator; });
    verify(!combo.tokens[comma - 1].gap);
    verify(combo.tokens[comma + 1].gap);
    combo.text = Shortcuts.compactKeys("Ctrl + Alt + [ / ]");
    verify(combo.tokens.some(function(token) { return token.gap && token.label === " "; }));
    var line = combo.tokens.findIndex(function(token) { return token.label === "|"; });
    verify(!combo.tokens[line - 1].gap);
    verify(!combo.tokens[line + 1].gap);
  }

  function test_chord_pressed_uses_distinct_color() {
    var combo = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("SUPER + CTRL + ALT + K"),
      pressedColor: "#00ff00",
      chordPressedColor: "#ff0000",
      pressedKeys: { "❖": true }
    });
    verify(combo !== null);
    // Only Super held: partial modifier match -> key pressed color, not chord color.
    verify(!combo.chordModifiersMatch(0));
    // All three modifiers held: exact modifier chord match -> chord pressed color.
    combo.pressedKeys = { "❖": true, "⌃": true, "⌥": true };
    verify(combo.chordModifiersMatch(0));
    // Extra modifier held (Shift): no longer an exact chord match.
    combo.pressedKeys = { "❖": true, "⌃": true, "⌥": true, "⇧": true };
    verify(!combo.chordModifiersMatch(0));
    // Shift + Up: both Shift and the final key Up match the chord and use chordPressedColor.
    var shiftUp = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("Shift + Up"),
      pressedColor: "#00ff00",
      chordPressedColor: "#ffaa00",
      pressedKeys: { "⇧": true, "↑": true }
    });
    verify(shiftUp !== null);
    var flowChildren = shiftUp.children[0].children;
    var upCap = null;
    for (var i = 0; i < flowChildren.length; i++) {
      if (flowChildren[i].modelData && flowChildren[i].modelData.label === "↑")
        upCap = flowChildren[i];
    }
    verify(upCap !== null && upCap.chordMatched === true);
    compare(String(upCap.highlightColor), "#ffaa00");
  }

  function test_altgr_and_sided_modifiers_and_nerd_font_spacing() {
    var combo = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("SUPER + ISO_Level3_Shift + K"),
      pressedKeys: { "❖": true, "⇨": true }
    });
    verify(combo !== null);
    verify(combo.chordModifiersMatch(0));
    // Plain Super chord should NOT match when AltGr is also held.
    var plainSuper = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("SUPER + K"),
      pressedKeys: { "❖": true, "⇨": true }
    });
    verify(!plainSuper.chordModifiersMatch(0));
    // Sided modifier chord matches only when that side is held.
    var sided = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("SUPER + Alt_R + K"),
      pressedKeys: { "❖": true, "⌥": true, "L⌥": true }
    });
    verify(!sided.chordModifiersMatch(0));
    sided.pressedKeys = { "❖": true, "⌥": true, "R⌥": true };
    verify(sided.chordModifiersMatch(0));
    // Nerd Font icon (BMP and supplementary MDI) + trailing sign gets a separating space.
    compare(combo.displayLabel("\uf185+"), "\uf185 +");
    compare(combo.displayLabel("\udb81\udff8+"), "\udb81\udff8 +");
  }

  function test_grouped_plain_shared_suffix_and_range_keys_highlight() {
    // Plain grouped choice (Up / Down) matches chordPressedColor when no modifiers are held.
    var arrows = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("Up / Down"),
      pressedColor: "#00ff00",
      chordPressedColor: "#ffaa00",
      pressedKeys: { "↓": true }
    });
    verify(arrows !== null);
    verify(arrows.chordModifiersMatch(2));
    // With Shift held, plain Down is no longer an exact chord match.
    arrows.pressedKeys = { "⇧": true, "↓": true };
    verify(!arrows.chordModifiersMatch(2));

    // Shared prefix with mixed-modifier choices: SUPER + (Tab / SHIFT + Tab).
    var prefix = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("SUPER"),
      sharedSuffix: Shortcuts.compactKeys("(Tab/SHIFT + Tab)"),
      pressedKeys: { "❖": true, "⇧": true }
    });
    verify(prefix !== null);
    verify(prefix.chordModifiersMatch(0));
    prefix.pressedKeys = { "❖": true, "⌥": true };
    verify(!prefix.chordModifiersMatch(0));

    // Range and group tokens (Arrows, 1-0) highlight when any member key is held.
    var range = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("SUPER + 1-0"),
      pressedKeys: { "❖": true, "3": true }
    });
    verify(range !== null);
    verify(range.isTokenPressed("1-0"));
    verify(!range.isTokenPressed("Arrows"));
    range.pressedKeys = { "❖": true, "↓": true };
    verify(range.isTokenPressed("Arrows"));

    // First-class Hold prefix renders as a non-keycap tag while the held key still highlights.
    var holdCombo = createTemporaryObject(comboComponent, this, {
      text: Shortcuts.compactKeys("Hold ALT + Alt_R"),
      pressedColor: "#00ff00",
      chordPressedColor: "#ffaa00",
      pressedKeys: { "⌥": true, "R⌥": true }
    });
    verify(holdCombo !== null);
    var holdTokens = holdCombo.tokens.filter(function(tok) { return !tok.gap; });
    compare(holdTokens.map(function(tok) { return tok.label; }), ["hold", "R⌥"]);
    verify(holdTokens[0].separator === true && holdTokens[0].holdTag === true);
    var rAltIdx = holdCombo.tokens.findIndex(function(tok) { return tok.label === "R⌥"; });
    verify(rAltIdx > 0 && holdCombo.chordModifiersMatch(rAltIdx));
  }
}

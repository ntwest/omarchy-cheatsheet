.pragma library

// Shared by the docked panel and embedded page for this shell session.
var choices = [];

function remember(window, paneId, tabKey) {
  if (!window || !tabKey)
    return;
  choices = choices.filter(function(choice) {
    return choice.window !== window || choice.paneId !== paneId;
  });
  choices.push({ window: window, paneId: paneId, tabKey: tabKey });
}

function recall(window, paneId) {
  var choice = choices.find(function(entry) {
    return entry.window === window && entry.paneId === paneId;
  });
  return choice ? choice.tabKey : "";
}

function prune(windows) {
  choices = choices.filter(function(choice) {
    return windows.indexOf(choice.window) >= 0;
  });
}

function resolveTabIndex(tabKeys, previousKey, rememberedKey, defaultIndex, keepSelectedTab) {
  if (keepSelectedTab && previousKey) {
    var kept = tabKeys.indexOf(previousKey);
    if (kept >= 0)
      return kept;
  }
  if (rememberedKey) {
    var recalled = tabKeys.indexOf(rememberedKey);
    if (recalled >= 0)
      return recalled;
  }
  return defaultIndex;
}

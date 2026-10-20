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

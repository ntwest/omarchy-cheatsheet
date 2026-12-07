/* Omarchy Cheatsheet Manual — search palette, TOC, anchor links, copy buttons, theme picker */
(function () {
  "use strict";

  const THEMES = [
    { id: "solitude", name: "Solitude (Default)", colors: ["#101315", "#798186", "#cacccc", "#4b4e55"] },
    { id: "tokyo-night", name: "Tokyo Night", colors: ["#1a1b26", "#9ece6a", "#7aa2f7", "#e0af68"] },
    { id: "catppuccin", name: "Catppuccin Mocha", colors: ["#1e1e2e", "#89b4fa", "#a6e3a1", "#f9e2af"] },
    { id: "gruvbox", name: "Gruvbox Dark", colors: ["#282828", "#83a598", "#b8bb26", "#fabd2f"] },
    { id: "nord", name: "Nord", colors: ["#2e3440", "#88c0d0", "#a3be8c", "#ebcb8b"] },
    { id: "light", name: "Paper Light", colors: ["#f8f9fc", "#2c62d6", "#2b7a3d", "#996515"] },
  ];

  const storageKey = "omarchy-cheatsheet-manual-theme-v2";
  const toastEl = document.getElementById("toast");
  let toastTimer = null;

  function showToast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.add("visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      toastEl.classList.remove("visible");
    }, 1800);
  }

  function applyTheme(themeId) {
    const valid = THEMES.some((t) => t.id === themeId) ? themeId : "solitude";
    if (valid === "solitude") {
      document.documentElement.removeAttribute("data-theme");
    } else {
      document.documentElement.setAttribute("data-theme", valid);
    }
    try {
      window.localStorage.setItem(storageKey, valid);
    } catch {
      // Ignore storage failures in restricted browsing modes.
    }
    document.querySelectorAll(".theme-option").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.theme === valid);
    });
  }

  // Initialize saved theme
  let savedTheme = "solitude";
  try {
    savedTheme = window.localStorage.getItem(storageKey) || "solitude";
  } catch {
    savedTheme = "solitude";
  }
  applyTheme(savedTheme);

  // Mobile sidebar toggle
  const sidebar = document.getElementById("sidebar");
  const menuBtn = document.getElementById("menu-btn");
  if (menuBtn && sidebar) {
    menuBtn.addEventListener("click", () => {
      const open = sidebar.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", String(open));
    });
    sidebar.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        sidebar.classList.remove("open");
        menuBtn.setAttribute("aria-expanded", "false");
      });
    });
  }

  // Build anchor copy links, right-hand TOC, and search index from DOM headings
  const headings = Array.from(document.querySelectorAll(".content h2, .content h3[id]")).filter((h) => {
    return Boolean(h.id || h.closest(".manual-section")?.id);
  });
  const tocList = document.getElementById("toc-list");
  const searchEntries = [];

  function headingIdFor(el) {
    return el.id || el.closest(".manual-section")?.id || "";
  }

  function sectionTitleFor(el) {
    const sec = el.closest(".manual-section");
    if (!sec) return "Manual";
    const h2 = sec.querySelector("h2");
    return h2 ? h2.textContent.replace(/#$/, "").trim() : "Manual";
  }

  function collectSnippet(heading) {
    const parts = [];
    let node = heading.nextElementSibling;
    while (node && !/^H[23]$/.test(node.tagName)) {
      const text = node.textContent.replace(/\s+/g, " ").trim();
      if (text) parts.push(text);
      if (parts.join(" ").length > 360) break;
      node = node.nextElementSibling;
    }
    return parts.join(" ");
  }

  headings.forEach((heading) => {
    const id = headingIdFor(heading);
    const rawTitle = heading.textContent.trim();
    const anchor = document.createElement("a");
    anchor.className = "anchor-link";
    anchor.href = "#" + id;
    anchor.textContent = "#";
    anchor.setAttribute("aria-label", "Copy link to " + rawTitle);
    anchor.addEventListener("click", (ev) => {
      ev.preventDefault();
      const url = window.location.origin + window.location.pathname + "#" + id;
      window.history.replaceState(null, "", "#" + id);
      (document.getElementById(id) || heading).scrollIntoView({ behavior: "instant" });
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(() => showToast("Link copied")).catch(() => {});
      }
    });
    heading.appendChild(anchor);

    if (tocList) {
      const li = document.createElement("li");
      if (heading.tagName === "H3") li.className = "toc-sub";
      const a = document.createElement("a");
      a.href = "#" + id;
      a.textContent = rawTitle;
      a.dataset.targetId = id;
      li.appendChild(a);
      tocList.appendChild(li);
    }

    const snippet = collectSnippet(heading);
    searchEntries.push({
      id,
      title: rawTitle,
      section: sectionTitleFor(heading),
      snippet: snippet.slice(0, 150) + (snippet.length > 150 ? "…" : ""),
      haystack: (rawTitle + " " + sectionTitleFor(heading) + " " + snippet).toLowerCase(),
    });
  });

  // Also index keybinding table rows so searching a chord or action finds the exact section
  document.querySelectorAll(".content table tbody tr").forEach((row) => {
    const cells = Array.from(row.querySelectorAll("td")).map((td) => td.textContent.replace(/\s+/g, " ").trim());
    if (cells.length < 2) return;
    const sec = row.closest(".manual-section");
    const nearestHeading = row.closest(".table-wrap")?.previousElementSibling;
    let targetId = sec?.id || "";
    let node = row.closest(".table-wrap")?.previousElementSibling;
    while (node) {
      if (/^H[23]$/.test(node.tagName) && node.id) {
        targetId = node.id;
        break;
      }
      node = node.previousElementSibling;
    }
    if (!targetId) return;
    const title = cells[0] + " — " + cells[1];
    const rest = cells.slice(2).join(" · ");
    searchEntries.push({
      id: targetId,
      title,
      section: sectionTitleFor(nearestHeading || row),
      snippet: rest || cells.join(" · "),
      haystack: cells.join(" ").toLowerCase(),
    });
  });

  // Copy buttons on code blocks (icon-only with checkmark feedback)
  const COPY_ICON = '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="5" y="5" width="8.5" height="8.5"/><path d="M11 5V2.5H2.5V11H5"/></svg>';
  const CHECK_ICON = '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M3 8.5l3 3 7-7"/></svg>';
  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.innerHTML = COPY_ICON;
    btn.setAttribute("aria-label", "Copy to clipboard");
    btn.setAttribute("title", "Copy");
    btn.addEventListener("click", () => {
      const block = btn.closest(".code-block");
      const code = block?.querySelector("pre code");
      if (!code) return;
      const text = code.textContent || "";
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(() => {
          btn.innerHTML = CHECK_ICON;
          btn.classList.add("copied");
          showToast("Copied");
          window.setTimeout(() => {
            btn.innerHTML = COPY_ICON;
            btn.classList.remove("copied");
          }, 1500);
        }).catch(() => showToast("Copy failed"));
      }
    });
  });

  // Active nav & TOC tracking on scroll
  const sidebarLinks = Array.from(document.querySelectorAll(".sidebar a[href^='#']"));
  const tocLinks = Array.from(document.querySelectorAll(".toc a[href^='#']"));
  let lockedTargetId = "";
  let lockTimer = null;

  function setActiveId(currentId) {
    const hasExactSidebar = sidebarLinks.some((a) => a.getAttribute("href").slice(1) === currentId);
    const activeSection = document.getElementById(currentId)?.closest(".manual-section")?.id || currentId;
    const sidebarTarget = hasExactSidebar ? currentId : activeSection;

    sidebarLinks.forEach((a) => {
      a.classList.toggle("active", a.getAttribute("href").slice(1) === sidebarTarget);
    });
    tocLinks.forEach((a) => {
      a.classList.toggle("active", a.dataset.targetId === currentId);
    });
  }

  function updateActiveNav() {
    if (lockedTargetId) {
      setActiveId(lockedTargetId);
      return;
    }
    let currentId = headings[0] ? headingIdFor(headings[0]) : "";
    const offset = 120;
    for (const h of headings) {
      if (h.getBoundingClientRect().top <= offset) {
        currentId = headingIdFor(h);
      } else {
        break;
      }
    }
    setActiveId(currentId);
  }

  sidebarLinks.concat(tocLinks).forEach((link) => {
    link.addEventListener("click", () => {
      const targetId = link.getAttribute("href").slice(1);
      if (!targetId) return;
      lockedTargetId = targetId;
      setActiveId(targetId);
      window.clearTimeout(lockTimer);
      lockTimer = window.setTimeout(() => {
        lockedTargetId = "";
      }, 650);
    });
  });

  window.addEventListener("scroll", updateActiveNav, { passive: true });
  updateActiveNav();

  // Return focus to whatever opened a dialog once every dialog is closed.
  let returnFocusEl = null;

  function rememberFocus() {
    if (!document.querySelector(".modal-backdrop.open")) {
      returnFocusEl = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    }
  }

  function restoreFocus() {
    window.setTimeout(() => {
      if (returnFocusEl && !document.querySelector(".modal-backdrop.open")) {
        returnFocusEl.focus({ preventScroll: true });
        returnFocusEl = null;
      }
    }, 0);
  }

  // Search modal
  const searchModal = document.getElementById("search-modal");
  const searchInput = document.getElementById("search-input");
  const searchResults = document.getElementById("search-results");
  const searchTrigger = document.getElementById("search-trigger");
  let activeResultIndex = 0;
  let currentMatches = [];

  function openSearch() {
    if (!searchModal || !searchInput) return;
    rememberFocus();
    closeThemeModal();
    closeKbdModal();
    searchModal.classList.add("open");
    searchInput.value = "";
    renderSearchResults("");
    window.setTimeout(() => searchInput.focus(), 10);
  }

  function closeSearch() {
    if (!searchModal?.classList.contains("open")) return;
    searchModal.classList.remove("open");
    restoreFocus();
  }

  function renderSearchResults(query) {
    if (!searchResults) return;
    const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    currentMatches = terms.length === 0
      ? searchEntries.slice(0, 12)
      : searchEntries.filter((entry) => terms.every((t) => entry.haystack.includes(t))).slice(0, 20);
    activeResultIndex = 0;

    searchResults.innerHTML = "";
    if (currentMatches.length === 0) {
      const empty = document.createElement("div");
      empty.className = "search-empty";
      empty.textContent = "No matching sections or shortcuts.";
      searchResults.appendChild(empty);
      return;
    }

    currentMatches.forEach((entry, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "search-item" + (idx === 0 ? " selected" : "");
      btn.dataset.index = String(idx);

      const titleRow = document.createElement("div");
      titleRow.className = "search-item-title";
      const titleSpan = document.createElement("span");
      titleSpan.textContent = entry.title;
      const secSpan = document.createElement("span");
      secSpan.className = "search-item-section";
      secSpan.textContent = entry.section;
      titleRow.appendChild(titleSpan);
      titleRow.appendChild(secSpan);

      const snippet = document.createElement("div");
      snippet.className = "search-item-snippet";
      snippet.textContent = entry.snippet;

      btn.appendChild(titleRow);
      if (entry.snippet) btn.appendChild(snippet);
      btn.addEventListener("click", () => navigateToMatch(idx));
      searchResults.appendChild(btn);
    });
  }

  function setSelectedResult(index) {
    if (currentMatches.length === 0) return;
    activeResultIndex = (index + currentMatches.length) % currentMatches.length;
    searchResults.querySelectorAll(".search-item").forEach((el, idx) => {
      const selected = idx === activeResultIndex;
      el.classList.toggle("selected", selected);
      if (selected) el.scrollIntoView({ block: "nearest" });
    });
  }

  function navigateToMatch(index) {
    const match = currentMatches[index];
    if (!match) return;
    closeSearch();
    if (match.href) {
      window.location.href = match.href;
      return;
    }
    const target = document.getElementById(match.id);
    if (target) {
      window.history.replaceState(null, "", "#" + match.id);
      target.scrollIntoView({ behavior: "instant" });
    }
  }

  if (searchTrigger) searchTrigger.addEventListener("click", openSearch);
  if (searchInput) {
    searchInput.addEventListener("input", () => renderSearchResults(searchInput.value));
    searchInput.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowDown") {
        ev.preventDefault();
        setSelectedResult(activeResultIndex + 1);
      } else if (ev.key === "ArrowUp") {
        ev.preventDefault();
        setSelectedResult(activeResultIndex - 1);
      } else if (ev.key === "Enter") {
        ev.preventDefault();
        navigateToMatch(activeResultIndex);
      } else if (ev.key === "Escape") {
        ev.preventDefault();
        closeSearch();
      }
    });
  }
  if (searchModal) {
    searchModal.addEventListener("click", (ev) => {
      if (ev.target === searchModal) closeSearch();
    });
  }

  // Theme modal
  const themeModal = document.getElementById("theme-modal");
  const themeGrid = document.getElementById("theme-grid");
  const themeTrigger = document.getElementById("theme-trigger");
  let activeThemeIndex = Math.max(0, THEMES.findIndex((t) => t.id === savedTheme));

  function openThemeModal() {
    if (!themeModal) return;
    rememberFocus();
    closeSearch();
    closeKbdModal();
    themeModal.classList.add("open");
    activeThemeIndex = Math.max(0, THEMES.findIndex((t) => t.id === (document.documentElement.getAttribute("data-theme") || "solitude")));
    highlightThemeOption(activeThemeIndex);
  }

  function closeThemeModal() {
    if (!themeModal?.classList.contains("open")) return;
    themeModal.classList.remove("open");
    restoreFocus();
  }

  function highlightThemeOption(idx) {
    const options = Array.from(themeGrid ? themeGrid.querySelectorAll(".theme-option") : []);
    if (!options.length) return;
    activeThemeIndex = (idx + options.length) % options.length;
    options.forEach((el, i) => {
      el.classList.toggle("active", i === activeThemeIndex);
      if (i === activeThemeIndex) el.focus();
    });
  }

  if (themeGrid) {
    THEMES.forEach((theme, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "theme-option" + (theme.id === savedTheme ? " active" : "");
      btn.dataset.theme = theme.id;

      const swatches = document.createElement("div");
      swatches.className = "theme-swatches";
      theme.colors.forEach((c) => {
        const dot = document.createElement("span");
        dot.className = "theme-swatch";
        dot.style.background = c;
        swatches.appendChild(dot);
      });

      const label = document.createElement("span");
      label.textContent = theme.name;
      btn.appendChild(swatches);
      btn.appendChild(label);
      btn.addEventListener("click", () => {
        activeThemeIndex = idx;
        applyTheme(theme.id);
        closeThemeModal();
        showToast("Theme: " + theme.name);
      });
      themeGrid.appendChild(btn);
    });
  }

  if (themeTrigger) themeTrigger.addEventListener("click", openThemeModal);
  if (themeModal) {
    themeModal.addEventListener("click", (ev) => {
      if (ev.target === themeModal) closeThemeModal();
    });
    themeModal.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowRight" || ev.key === "ArrowDown") {
        ev.preventDefault();
        highlightThemeOption(activeThemeIndex + 1);
      } else if (ev.key === "ArrowLeft" || ev.key === "ArrowUp") {
        ev.preventDefault();
        highlightThemeOption(activeThemeIndex - 1);
      } else if (ev.key === "Enter") {
        ev.preventDefault();
        const chosen = THEMES[activeThemeIndex];
        if (chosen) {
          applyTheme(chosen.id);
          closeThemeModal();
          showToast("Theme: " + chosen.name);
        }
      }
    });
  }

  // Keyboard navigation modal ("Navigate this manual with the keyboard!") + sidebar trigger
  const PAGE_ORDER = [
    { file: "index.html", title: "Getting Started" },
    { file: "install.html", title: "Install" },
    { file: "configure.html", title: "Configure" },
    { file: "use.html", title: "Using the Panel" },
    { file: "apps.html", title: "App Shortcuts & Updates" },
    { file: "chords.html", title: "What's a Chord?" },
    { file: "symbols.html", title: "Key Symbols" },
    { file: "advanced.html", title: "Advanced" },
    { file: "keyboard.html", title: "Even Better Omarchy Keyboard" },
    { file: "herdr.html", title: "Custom Herdr & Patches" },
  ];

  // Index all manual pages so Ctrl+K / "/" jumps across pages as well as headings on this page
  PAGE_ORDER.forEach((p) => {
    if (p.file === (window.location.pathname.endsWith("/") ? "index.html" : window.location.pathname.split("/").pop() || "index.html")) {
      return;
    }
    searchEntries.push({
      id: "",
      href: p.file,
      title: p.title,
      section: "Manual Page",
      snippet: "Open " + p.title + " (" + p.file + ")",
      haystack: (p.title + " " + p.file + " manual page").toLowerCase(),
    });
  });

  // Left-sidebar arrow navigation (matches Omarchy Manual left-rail navigation)
  if (sidebar) {
    sidebar.addEventListener("keydown", (ev) => {
      const links = Array.from(sidebar.querySelectorAll("a[href]"));
      const idx = links.indexOf(document.activeElement);
      if (idx < 0) return;
      if (ev.key === "ArrowDown") {
        ev.preventDefault();
        links[(idx + 1) % links.length].focus();
      } else if (ev.key === "ArrowUp") {
        ev.preventDefault();
        links[(idx - 1 + links.length) % links.length].focus();
      } else if (ev.key === "Home") {
        ev.preventDefault();
        links[0].focus();
      } else if (ev.key === "End") {
        ev.preventDefault();
        links[links.length - 1].focus();
      }
    });
  }

  function currentPageIndex() {
    const path = window.location.pathname;
    const file = path.endsWith("/") ? "index.html" : path.split("/").pop() || "index.html";
    const idx = PAGE_ORDER.findIndex((p) => p.file === file);
    return idx >= 0 ? idx : 0;
  }

  function stepHeading(delta, majorOnly) {
    const list = majorOnly ? headings.filter((h) => h.tagName === "H2") : headings;
    if (!list.length) return;
    const offset = 130;
    let idx = 0;
    for (let i = 0; i < list.length; i++) {
      if (list[i].getBoundingClientRect().top <= offset) {
        idx = i;
      } else {
        break;
      }
    }
    const nextIdx = Math.max(0, Math.min(list.length - 1, idx + delta));
    const targetHeading = list[nextIdx];
    const id = headingIdFor(targetHeading);
    if (!id) return;
    lockedTargetId = id;
    setActiveId(id);
    window.history.replaceState(null, "", "#" + id);
    (document.getElementById(id) || targetHeading).scrollIntoView({ behavior: "instant" });
    window.clearTimeout(lockTimer);
    lockTimer = window.setTimeout(() => {
      lockedTargetId = "";
    }, 650);
  }

  function stepPage(delta) {
    const idx = currentPageIndex();
    const nextIdx = idx + delta;
    if (nextIdx < 0 || nextIdx >= PAGE_ORDER.length) {
      showToast(delta < 0 ? "First manual page" : "Last manual page");
      return;
    }
    window.location.href = PAGE_ORDER[nextIdx].file;
  }

  function stepContentAction(delta) {
    const controls = Array.from(document.querySelectorAll(".content button, .content a[href]")).filter((el) => {
      if (el.classList.contains("anchor-link")) return false;
      const rect = el.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0;
    });
    if (!controls.length) return;
    const currentIdx = controls.indexOf(document.activeElement);
    let target = null;
    if (currentIdx >= 0) {
      target = controls[(currentIdx + delta + controls.length) % controls.length];
      target.focus();
      target.scrollIntoView({ behavior: "instant", block: "nearest" });
    } else {
      const visible = controls.filter((el) => {
        const rect = el.getBoundingClientRect();
        return rect.bottom >= 60 && rect.top <= window.innerHeight;
      });
      target = visible.length
        ? (delta < 0 ? visible[visible.length - 1] : visible[0])
        : (delta < 0 ? controls[controls.length - 1] : controls[0]);
      target.focus({ preventScroll: true });
    }
  }

  function focusSidebarNav() {
    const active = document.querySelector(".sidebar a.active") || document.querySelector(".sidebar a[href]");
    if (active) {
      active.focus();
      showToast("Focused sidebar");
    }
  }

  const kbdModal = document.createElement("div");
  kbdModal.id = "kbd-modal";
  kbdModal.className = "modal-backdrop";
  kbdModal.setAttribute("role", "dialog");
  kbdModal.setAttribute("aria-modal", "true");
  kbdModal.setAttribute("aria-label", "Navigate this manual with the keyboard");
  kbdModal.innerHTML = [
    '<div class="modal">',
    '  <div class="modal-head">',
    '    <strong>Navigate this manual with the keyboard!</strong>',
    '    <kbd>Esc</kbd>',
    '  </div>',
    '  <div class="kbd-list">',
    '    <div class="kbd-row"><span class="kbd-row-label">Search pages, headings &amp; shortcuts</span><span class="chord"><kbd>Ctrl</kbd><span class="chord-sep">+</span><kbd>K</kbd> / <kbd>/</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Previous / next manual page (left sidebar)</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>Pg↑</kbd> / <kbd>Pg↓</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Previous / next manual page (alternate)</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>[</kbd> / <kbd>]</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Previous / next heading on page</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>↑</kbd> / <kbd>↓</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Focus left sidebar (↑↓ move, ⏎ open)</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>S</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Next / prev content button or link</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>C</kbd> / <kbd>Shift</kbd><span class="chord-sep">+</span><kbd>C</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Choose manual theme</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>T</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Show these keyboard shortcuts</span><span class="chord"><kbd>Shift</kbd><span class="chord-sep">+</span><kbd>/</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Close modal or drawer</span><span class="chord"><kbd>Esc</kbd></span></div>',
    '    <div class="kbd-divider">Browser &amp; Page</div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Back / forward in history</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>←</kbd> / <kbd>→</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Find text on page</span><span class="chord"><kbd>Ctrl</kbd><span class="chord-sep">+</span><kbd>F</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Top / bottom of page</span><span class="chord"><kbd>Home</kbd> / <kbd>End</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Zoom in / out / reset</span><span class="chord"><kbd>Ctrl</kbd><span class="chord-sep">+</span><kbd>+</kbd> / <kbd>-</kbd> / <kbd>0</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Reload page</span><span class="chord"><kbd>Ctrl</kbd><span class="chord-sep">+</span><kbd>R</kbd></span></div>',
    '  </div>',
    '</div>',
  ].join("\n");
  document.body.appendChild(kbdModal);

  function openKbdModal() {
    rememberFocus();
    closeSearch();
    closeThemeModal();
    kbdModal.classList.add("open");
  }

  function closeKbdModal() {
    if (!kbdModal.classList.contains("open")) return;
    kbdModal.classList.remove("open");
    restoreFocus();
  }

  kbdModal.addEventListener("click", (ev) => {
    if (ev.target === kbdModal) closeKbdModal();
  });

  document.querySelectorAll("[data-open-kbd-modal]").forEach((btn) => {
    btn.addEventListener("click", openKbdModal);
  });

  // Global keyboard shortcuts (arrows move, Ctrl/Alt act — no bare-letter hijacks)
  document.addEventListener("keydown", (ev) => {
    const tag = (ev.target && ev.target.tagName) || "";
    const inInput = tag === "INPUT" || tag === "TEXTAREA" || ev.target?.isContentEditable;

    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
      ev.preventDefault();
      if (searchModal?.classList.contains("open")) {
        closeSearch();
      } else {
        openSearch();
      }
      return;
    }

    if (ev.key === "/" && !inInput && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
      ev.preventDefault();
      openSearch();
      return;
    }

    if ((ev.key === "?" || (ev.shiftKey && ev.code === "Slash")) && !inInput && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
      ev.preventDefault();
      if (kbdModal.classList.contains("open")) {
        closeKbdModal();
      } else {
        openKbdModal();
      }
      return;
    }

    if (ev.altKey && !ev.ctrlKey && !ev.metaKey && !inInput) {
      if (ev.key === "PageDown") {
        ev.preventDefault();
        stepPage(1);
        return;
      }
      if (ev.key === "PageUp") {
        ev.preventDefault();
        stepPage(-1);
        return;
      }
      if (ev.key === "ArrowDown") {
        ev.preventDefault();
        stepHeading(1, false);
        return;
      }
      if (ev.key === "ArrowUp") {
        ev.preventDefault();
        stepHeading(-1, false);
        return;
      }
      if (ev.key === "]") {
        ev.preventDefault();
        stepPage(1);
        return;
      }
      if (ev.key === "[") {
        ev.preventDefault();
        stepPage(-1);
        return;
      }
      if (ev.key.toLowerCase() === "c") {
        ev.preventDefault();
        stepContentAction(ev.shiftKey ? -1 : 1);
        return;
      }
      if (ev.key.toLowerCase() === "s") {
        ev.preventDefault();
        focusSidebarNav();
        return;
      }
      if (ev.key.toLowerCase() === "t") {
        ev.preventDefault();
        if (themeModal?.classList.contains("open")) {
          closeThemeModal();
        } else {
          openThemeModal();
        }
        return;
      }
    }

    if (ev.key === "Escape") {
      closeSearch();
      closeThemeModal();
      closeKbdModal();
      if (sidebar) sidebar.classList.remove("open");
    }
  });
})();

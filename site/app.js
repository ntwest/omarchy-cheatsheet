/* Omarchy Cheatsheet Manual — search palette, TOC, anchor links, copy buttons, keyboard nav */
(function () {
  "use strict";

  const toastEl = document.getElementById("toast");
  let toastTimer = null;

  // Always-visible Key Reference card below the left sidebar menu
  const sidebarEl = document.getElementById("sidebar");
  if (sidebarEl) {
    const keyRefBox = document.createElement("div");
    keyRefBox.className = "sidebar-key-ref";
    keyRefBox.setAttribute("aria-label", "Key Reference");
    keyRefBox.innerHTML = [
      '<p class="nav-group-title">Key Reference</p>',
      '<div class="sidebar-key-grid">',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Super (Windows / Command)">❖</kbd> Super</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Control">⌃</kbd> Ctrl</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Left Alt">⌥</kbd> L-Alt</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Right Alt (ANSI)">R⌥</kbd> R-Alt</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="AltGr (ISO Level 3 Shift)">⇨</kbd> AltGr</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Shift">⇧</kbd> Shift</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Tab">⇥</kbd> Tab</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Return / Enter">⏎</kbd> Return</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Backspace">⌫</kbd> Bksp</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Escape">⎋</kbd> Esc</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Page Up">Pg↑</kbd> PgUp</span>',
      '  <span class="key-ref-pair"><kbd class="key-tip" data-key-name="Page Down">Pg↓</kbd> PgDn</span>',
      '</div>',
    ].join("\n");
    sidebarEl.appendChild(keyRefBox);

    const kbdNavBox = document.createElement("div");
    kbdNavBox.className = "sidebar-kbd-nav";
    kbdNavBox.setAttribute("aria-label", "Navigate this page with the keyboard");
    kbdNavBox.innerHTML = [
      '<p class="nav-group-title">Navigate with Keyboard</p>',
      '<div class="sidebar-kbd-list">',
      '  <div class="sidebar-kbd-row"><span class="chord"><kbd>⌃</kbd><kbd>K</kbd></span><span>Search manual</span></div>',
      '  <div class="sidebar-kbd-row"><span class="chord"><kbd>⌥</kbd><kbd>Pg↑</kbd><kbd>Pg↓</kbd></span><span>Prev / next page</span></div>',
      '  <div class="sidebar-kbd-row"><span class="chord"><kbd>⌥</kbd><kbd>↑</kbd><kbd>↓</kbd></span><span>Prev / next heading</span></div>',
      '  <div class="sidebar-kbd-row"><span class="chord"><kbd>⌥</kbd><kbd>S</kbd></span><span>Focus sidebar</span></div>',
      '  <div class="sidebar-kbd-row"><span class="chord"><kbd>⌥</kbd><kbd>C</kbd></span><span>Next item / zoom</span></div>',
      '  <button class="sidebar-kbd-more" type="button" data-open-kbd-modal><span class="chord"><kbd>⇧</kbd><kbd>/</kbd></span><span>All shortcuts…</span></button>',
      '</div>',
    ].join("\n");
    sidebarEl.appendChild(kbdNavBox);
  }

  function showToast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.add("visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      toastEl.classList.remove("visible");
    }, 1800);
  }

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
  let currentActiveId = "";
  let lockTimer = null;

  function setActiveId(currentId) {
    currentActiveId = currentId;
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

  function hasOpenDialog() {
    return Boolean(document.querySelector(".modal-backdrop.open, .lightbox-backdrop.open"));
  }

  function rememberFocus() {
    if (!hasOpenDialog()) {
      returnFocusEl = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    }
  }

  function restoreFocus() {
    window.setTimeout(() => {
      if (returnFocusEl && !hasOpenDialog()) {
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
    closeKbdModal();
    closeLightbox();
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

  // Keyboard navigation modal ("Navigate this manual with the keyboard!") + sidebar trigger
  const PAGE_ORDER = [
    { file: "index.html", title: "Getting Started" },
    { file: "install.html", title: "Install" },
    { file: "configure.html", title: "Configure" },
    { file: "use.html", title: "Using the Panel" },
    { file: "tabs.html", title: "Global Tabs" },
    { file: "apps.html", title: "App Shortcuts & Updates" },
    { file: "keyboard.html", title: "Even Better Omarchy Keyboard" },
    { file: "herdr.html", title: "Custom Herdr & Patches" },
  ];

  // Index all manual pages so Ctrl+K / "/" jumps across pages as well as headings on this page
  const currentFile = window.location.pathname.endsWith("/")
    ? "index.html"
    : window.location.pathname.split("/").pop() || "index.html";
  const currentPageIdx = PAGE_ORDER.findIndex((p) => p.file === currentFile);

  PAGE_ORDER.forEach((p) => {
    if (p.file === currentFile) {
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

  // Render prev / next page bars with live Alt+PgUp / Alt+PgDn hotkeys at top and bottom of main content
  const mainContent = document.querySelector("main.content");
  if (mainContent && currentPageIdx >= 0) {
    const prevPage = currentPageIdx > 0 ? PAGE_ORDER[currentPageIdx - 1] : null;
    const nextPage = currentPageIdx < PAGE_ORDER.length - 1 ? PAGE_ORDER[currentPageIdx + 1] : null;

    function buildPagePager(position) {
      const nav = document.createElement("nav");
      nav.className = "page-pager page-pager-" + position;
      nav.setAttribute("aria-label", position === "top" ? "Page navigation (top)" : "Page navigation (bottom)");
      const prevHtml = prevPage
        ? '<a class="page-pager-link page-pager-prev" href="' + prevPage.file + '">'
          + '<span class="chord"><kbd>⌥</kbd><kbd>Pg↑</kbd></span>'
          + '<span>← ' + prevPage.title + '</span>'
          + '</a>'
        : '<span></span>';
      const nextHtml = nextPage
        ? '<a class="page-pager-link page-pager-next" href="' + nextPage.file + '">'
          + '<span>' + nextPage.title + ' →</span>'
          + '<span class="chord"><kbd>⌥</kbd><kbd>Pg↓</kbd></span>'
          + '</a>'
        : '<span></span>';
      nav.innerHTML = prevHtml + nextHtml;
      return nav;
    }

    mainContent.insertBefore(buildPagePager("top"), mainContent.firstChild);
    const footerEl = mainContent.querySelector(".manual-footer");
    if (footerEl) {
      mainContent.insertBefore(buildPagePager("bottom"), footerEl);
    } else {
      mainContent.appendChild(buildPagePager("bottom"));
    }
  }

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
    let idx = -1;
    for (let i = 0; i < list.length; i++) {
      if (list[i].getBoundingClientRect().top <= offset) {
        idx = i;
      } else {
        break;
      }
    }
    const atBottom =
      window.scrollY > 0 &&
      window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
    if (atBottom && currentActiveId) {
      const activeIdx = list.findIndex((h) => headingIdFor(h) === currentActiveId);
      if (activeIdx > idx) idx = activeIdx;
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
    const controls = Array.from(document.querySelectorAll(".content button, .content a[href], .content summary, .content figure.shot img")).filter((el) => {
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
  kbdModal.tabIndex = -1;
  kbdModal.setAttribute("role", "dialog");
  kbdModal.setAttribute("aria-modal", "true");
  kbdModal.setAttribute("aria-label", "Navigate this manual with the keyboard");
  kbdModal.innerHTML = [
    '<div class="modal">',
    '  <div class="modal-head">',
    '    <strong>Navigate this manual with the keyboard!</strong>',
    '    <button class="modal-close-btn" type="button" aria-label="Close keyboard shortcuts"><kbd>Esc</kbd></button>',
    '  </div>',
    '  <div class="kbd-list">',
    '    <div class="kbd-row"><span class="kbd-row-label">Search pages, headings &amp; shortcuts</span><span class="chord"><kbd>Ctrl</kbd><span class="chord-sep">+</span><kbd>K</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Previous / next manual page</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>Pg↑</kbd> / <kbd>Pg↓</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Previous / next heading on page</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>↑</kbd> / <kbd>↓</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Focus left sidebar (↑↓ move, ⏎ open)</span><span class="chord"><kbd>Alt</kbd><span class="chord-sep">+</span><kbd>S</kbd></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Next / prev content button, link, or image</span><span><span class="chord"><kbd>Alt</kbd><kbd>C</kbd></span> / <span class="chord"><kbd>Alt</kbd><kbd>Shift</kbd><kbd>C</kbd></span></span></div>',
    '    <div class="kbd-row"><span class="kbd-row-label">Zoom focused screenshot (←→ prev/next)</span><span class="chord"><kbd>Enter</kbd> / <kbd>Esc</kbd></span></div>',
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
  const kbdCloseBtn = kbdModal.querySelector(".modal-close-btn");

  function openKbdModal() {
    rememberFocus();
    closeSearch();
    closeLightbox();
    kbdModal.classList.add("open");
    window.setTimeout(() => (kbdCloseBtn || kbdModal).focus(), 10);
  }

  function closeKbdModal() {
    if (!kbdModal.classList.contains("open")) return;
    kbdModal.classList.remove("open");
    restoreFocus();
  }

  if (kbdCloseBtn) kbdCloseBtn.addEventListener("click", closeKbdModal);
  kbdModal.addEventListener("click", (ev) => {
    if (ev.target === kbdModal) closeKbdModal();
  });

  document.querySelectorAll("[data-open-kbd-modal]").forEach((btn) => {
    btn.addEventListener("click", openKbdModal);
  });

  // Keyboard-accessible screenshot pop-out lightbox (Enter/Space/Click to zoom, Left/Right to step, Esc to close)
  const shotImgs = Array.from(document.querySelectorAll(".content figure.shot img"));
  const lightbox = document.createElement("div");
  lightbox.id = "lightbox-modal";
  lightbox.className = "lightbox-backdrop";
  lightbox.tabIndex = -1;
  lightbox.setAttribute("role", "dialog");
  lightbox.setAttribute("aria-modal", "true");
  lightbox.setAttribute("aria-label", "Zoomed screenshot");
  lightbox.innerHTML =
    '<button class="lightbox-close-btn" type="button" aria-label="Close zoomed screenshot">Close <kbd>Esc</kbd></button>' +
    '<div class="lightbox-stage"><img class="lightbox-img" alt=""></div>' +
    '<div class="lightbox-caption"></div>' +
    '<div class="lightbox-hint"><kbd>←</kbd> <kbd>→</kbd> prev/next · <kbd>+</kbd>/<kbd>-</kbd> or click image to toggle 1:1 zoom · <kbd>Esc</kbd> close</div>';
  document.body.appendChild(lightbox);

  const lightboxCloseBtn = lightbox.querySelector(".lightbox-close-btn");
  const lightboxStage = lightbox.querySelector(".lightbox-stage");
  const lightboxImg = lightbox.querySelector(".lightbox-img");
  const lightboxCaption = lightbox.querySelector(".lightbox-caption");
  let lightboxIndex = -1;
  let lightboxZoom = 1;

  function applyLightboxZoom(scale) {
    lightboxZoom = Math.max(1, Math.min(3, scale));
    if (lightboxZoom <= 1.01) {
      lightboxImg.classList.remove("zoomed");
      lightboxImg.style.width = "";
      lightboxImg.style.height = "";
    } else {
      lightboxImg.classList.add("zoomed");
      const baseW = Math.max(lightboxImg.naturalWidth || 1200, Math.round(window.innerWidth * 0.9));
      lightboxImg.style.width = Math.round(baseW * (lightboxZoom / 1.5)) + "px";
      lightboxImg.style.height = "auto";
    }
  }

  function showLightboxAt(index) {
    if (!shotImgs.length) return;
    lightboxIndex = (index + shotImgs.length) % shotImgs.length;
    const img = shotImgs[lightboxIndex];
    lightboxImg.src = img.currentSrc || img.src;
    lightboxImg.alt = img.alt || "";
    applyLightboxZoom(1);
    if (lightboxStage) {
      lightboxStage.scrollTop = 0;
      lightboxStage.scrollLeft = 0;
    }
    const cap = img.closest("figure")?.querySelector("figcaption");
    lightboxCaption.textContent = cap ? cap.textContent.trim() : (img.alt || "");
  }

  function openLightbox(index) {
    rememberFocus();
    closeSearch();
    closeKbdModal();
    showLightboxAt(index);
    lightbox.classList.add("open");
    window.setTimeout(() => (lightboxCloseBtn || lightbox).focus(), 10);
  }

  function closeLightbox() {
    if (!lightbox.classList.contains("open")) return;
    lightbox.classList.remove("open");
    applyLightboxZoom(1);
    restoreFocus();
  }

  if (lightboxCloseBtn) {
    lightboxCloseBtn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      closeLightbox();
    });
  }

  lightbox.addEventListener("click", (ev) => {
    if (ev.target === lightboxImg) {
      applyLightboxZoom(lightboxZoom > 1.01 ? 1 : 1.75);
      return;
    }
    closeLightbox();
  });

  shotImgs.forEach((img, idx) => {
    img.tabIndex = 0;
    img.setAttribute("role", "button");
    img.setAttribute("aria-label", "Zoom image: " + (img.alt || "screenshot"));
    img.addEventListener("click", () => openLightbox(idx));
    img.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        ev.stopPropagation();
        openLightbox(idx);
      }
    });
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

    if (lightbox.classList.contains("open")) {
      if (ev.key === "ArrowRight" && !ev.altKey && !ev.ctrlKey && !ev.metaKey) {
        ev.preventDefault();
        showLightboxAt(lightboxIndex + 1);
        return;
      }
      if (ev.key === "ArrowLeft" && !ev.altKey && !ev.ctrlKey && !ev.metaKey) {
        ev.preventDefault();
        showLightboxAt(lightboxIndex - 1);
        return;
      }
      if (ev.key === "+" || ev.key === "=") {
        ev.preventDefault();
        applyLightboxZoom(lightboxZoom + 0.5);
        return;
      }
      if (ev.key === "-") {
        ev.preventDefault();
        applyLightboxZoom(lightboxZoom - 0.5);
        return;
      }
      if (ev.key === "0") {
        ev.preventDefault();
        applyLightboxZoom(1);
        return;
      }
      if (ev.key === "Escape" || ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        closeLightbox();
        return;
      }
      if (ev.altKey) {
        ev.preventDefault();
        return;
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
    }

    if (ev.key === "Escape") {
      closeSearch();
      closeKbdModal();
      closeLightbox();
      if (sidebar) sidebar.classList.remove("open");
    }
  });

  // Live keypress highlighting on <kbd> elements (matches the panel's partial + full-chord states)
  const MOD_TOKENS = new Set(["❖", "⌃", "⌥", "R⌥", "⇨", "⇧"]);
  const heldSet = new Set();
  const codeToToken = new Map();

  function normalizeKbdText(raw) {
    const t = String(raw || "").trim();
    const map = {
      SUPER: "❖",
      Super: "❖",
      CTRL: "⌃",
      Ctrl: "⌃",
      ALT: "⌥",
      Alt: "⌥",
      "L-Alt": "⌥",
      "R-Alt": "R⌥",
      AltGr: "⇨",
      SHIFT: "⇧",
      Shift: "⇧",
      Tab: "⇥",
      Enter: "⏎",
      Return: "⏎",
      Backspace: "⌫",
      Esc: "⎋",
      Escape: "⎋",
      PgUp: "Pg↑",
      PgDn: "Pg↓",
      Delete: "Del",
    };
    if (map[t]) return map[t];
    if (t.length === 1) return t.toUpperCase();
    return t;
  }

  function tokensFromEvent(ev) {
    const out = [];
    if (ev.key === "Control" || ev.code === "ControlLeft" || ev.code === "ControlRight") out.push("⌃");
    else if (ev.key === "Shift" || ev.code === "ShiftLeft" || ev.code === "ShiftRight") out.push("⇧");
    else if (ev.key === "AltGraph") out.push("⇨");
    else if (ev.code === "AltLeft" || ev.code === "AltRight" || ev.key === "Alt") out.push((ev.location === 2 || ev.code === "AltRight") ? "R⌥" : "⌥");
    else if (ev.key === "Meta" || ev.key === "Super" || ev.key === "OS" || ev.code === "MetaLeft" || ev.code === "MetaRight") out.push("❖");
    else if (ev.key === "Tab") out.push("⇥");
    else if (ev.key === "Enter") out.push("⏎");
    else if (ev.key === "Backspace") out.push("⌫");
    else if (ev.key === "Escape") out.push("⎋");
    else if (ev.key === "ArrowLeft") out.push("←");
    else if (ev.key === "ArrowRight") out.push("→");
    else if (ev.key === "ArrowUp") out.push("↑");
    else if (ev.key === "ArrowDown") out.push("↓");
    else if (ev.key === "PageUp") out.push("Pg↑");
    else if (ev.key === "PageDown") out.push("Pg↓");
    else if (ev.key === "Delete") out.push("Del");
    else if (ev.key === " ") out.push("Space");
    else if (ev.key && ev.key.length === 1) out.push(ev.key.toUpperCase());
    else if (ev.key) out.push(ev.key);
    return out;
  }

  function syncHeldModifiers(ev) {
    if (ev.ctrlKey) heldSet.add("⌃"); else heldSet.delete("⌃");
    if (ev.shiftKey) heldSet.add("⇧"); else heldSet.delete("⇧");
    if (ev.metaKey) heldSet.add("❖"); else heldSet.delete("❖");
    if (ev.getModifierState && ev.getModifierState("AltGraph")) {
      heldSet.add("⇨");
    } else {
      heldSet.delete("⇨");
    }
    if (!ev.altKey) {
      heldSet.delete("⌥");
      heldSet.delete("R⌥");
    }
  }

  function isTokenHeld(tok) {
    if (heldSet.has(tok)) return true;
    if (tok === "⌥" && heldSet.has("R⌥")) return true;
    return false;
  }

  function renderHeldKeys() {
    document.querySelectorAll("kbd").forEach((el) => {
      const tok = normalizeKbdText(el.textContent);
      const pressed = isTokenHeld(tok);
      let chordMatched = false;
      if (pressed) {
        const chord = el.closest(".chord");
        if (chord) {
          const mods = [];
          chord.querySelectorAll("kbd").forEach((k) => {
            const kt = normalizeKbdText(k.textContent);
            if (MOD_TOKENS.has(kt)) mods.push(kt);
          });
          if (mods.length > 0) {
            const allRequiredHeld = mods.every((m) => isTokenHeld(m));
            const noExtraMods = Array.from(MOD_TOKENS).every((m) => {
              if (!isTokenHeld(m)) return true;
              if (m === "R⌥" && mods.includes("⌥")) return true;
              return mods.includes(m);
            });
            chordMatched = allRequiredHeld && noExtraMods;
          }
        }
      }
      el.classList.toggle("is-pressed", pressed && !chordMatched);
      el.classList.toggle("is-chord-match", pressed && chordMatched);
    });
  }

  window.addEventListener("keydown", (ev) => {
    syncHeldModifiers(ev);
    tokensFromEvent(ev).forEach((t) => {
      heldSet.add(t);
      if (!MOD_TOKENS.has(t) && ev.code) {
        const prev = codeToToken.get(ev.code);
        if (prev && prev !== t) heldSet.delete(prev);
        codeToToken.set(ev.code, t);
      }
    });
    renderHeldKeys();
  });

  window.addEventListener("keyup", (ev) => {
    syncHeldModifiers(ev);
    tokensFromEvent(ev).forEach((t) => heldSet.delete(t));
    if (ev.code && codeToToken.has(ev.code)) {
      heldSet.delete(codeToToken.get(ev.code));
      codeToToken.delete(ev.code);
    }
    renderHeldKeys();
  });

  function reconcileHeldModifiersFromPointer(ev) {
    if (heldSet.size === 0) return;
    const before = heldSet.size;
    syncHeldModifiers(ev);
    if (heldSet.size !== before) renderHeldKeys();
  }

  window.addEventListener("pointermove", reconcileHeldModifiersFromPointer, { passive: true });
  window.addEventListener("mousedown", reconcileHeldModifiersFromPointer, { passive: true });

  function clearHeldKeys() {
    if (heldSet.size === 0 && codeToToken.size === 0) return;
    heldSet.clear();
    codeToToken.clear();
    renderHeldKeys();
  }

  window.addEventListener("blur", clearHeldKeys);
  window.addEventListener("focus", clearHeldKeys);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) clearHeldKeys();
  });
})();

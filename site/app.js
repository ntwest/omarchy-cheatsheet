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
      (document.getElementById(id) || heading).scrollIntoView({ behavior: "smooth" });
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

  // Copy buttons on code blocks
  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const block = btn.closest(".code-block");
      const code = block?.querySelector("pre code");
      if (!code) return;
      const text = code.textContent || "";
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(() => {
          btn.textContent = "Copied";
          window.setTimeout(() => {
            btn.textContent = "Copy";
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

  // Search modal
  const searchModal = document.getElementById("search-modal");
  const searchInput = document.getElementById("search-input");
  const searchResults = document.getElementById("search-results");
  const searchTrigger = document.getElementById("search-trigger");
  let activeResultIndex = 0;
  let currentMatches = [];

  function openSearch() {
    if (!searchModal || !searchInput) return;
    closeThemeModal();
    searchModal.classList.add("open");
    searchInput.value = "";
    renderSearchResults("");
    window.setTimeout(() => searchInput.focus(), 10);
  }

  function closeSearch() {
    if (!searchModal) return;
    searchModal.classList.remove("open");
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
    const target = document.getElementById(match.id);
    if (target) {
      window.history.replaceState(null, "", "#" + match.id);
      target.scrollIntoView({ behavior: "smooth" });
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

  function openThemeModal() {
    if (!themeModal) return;
    closeSearch();
    themeModal.classList.add("open");
  }

  function closeThemeModal() {
    if (!themeModal) return;
    themeModal.classList.remove("open");
  }

  if (themeGrid) {
    THEMES.forEach((theme) => {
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
  }

  // Global keyboard shortcuts (Ctrl acts, arrows move — no bare-letter hijacks)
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

    if (ev.key === "Escape") {
      closeSearch();
      closeThemeModal();
      if (sidebar) sidebar.classList.remove("open");
    }
  });
})();

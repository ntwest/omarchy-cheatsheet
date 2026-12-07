---
name: refresh-docs-links
description: >
  Use when auditing or repairing broken documentation links (docsUrl) in
  omarchy-cheatsheet's library/*.json files, user-cached shortcut files, or
  lib/ManualLinks.js (omarchy.org/manual/ pages).
---

<!-- agent-practice-docs: ignore -->

# Refresh broken documentation links

Use this workflow when a `docsUrl` in `library/*.json` or `~/.local/share/omarchy-cheatsheet/shortcuts/*.json`, or a manual slug in `lib/ManualLinks.js`, returns a 404, times out, or moves to a new address.

## 1. Audit all existing links

Run a read-only link check across `library/*.json` and `lib/ManualLinks.js`:

```bash
python3 - <<'PY'
import glob, json, re, urllib.request, urllib.error

urls = []
for fp in sorted(glob.glob("library/*.json")):
    data = json.load(open(fp))
    if data.get("docsUrl"):
        urls.append((fp, data["docsUrl"]))

manual = open("lib/ManualLinks.js").read()
base = re.search(r'BASE_URL\s*=\s*"([^"]+)"', manual).group(1)
for slug in re.findall(r'slug:\s*"([^"]+)"', manual):
    urls.append(("lib/ManualLinks.js", base + slug))

broken = []
for src, url in urls:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status >= 400:
                broken.append((src, url, resp.status))
    except urllib.error.HTTPError as err:
        if err.code == 405:
            continue
        broken.append((src, url, err.code))
    except Exception as err:
        broken.append((src, url, str(err)))

for item in broken:
    print(f"BROKEN {item[2]}  {item[0]}  {item[1]}")
print(f"Checked {len(urls)} links; {len(broken)} flagged.")
PY
```

Note: Some web-app help hosts (for example Google Support, Cloudflare-protected docs, or Apple Support) return `403` to automated `HEAD`/`curl` requests while loading normally in a browser. Treat `404`, `410`, DNS errors, or redirects to unrelated domains as broken; verify `403` URLs with web search before replacing or removing them.

## 2. Refind replacement URLs

For each confirmed broken link:

1. **Omarchy manual (`lib/ManualLinks.js`):** Fetch `https://omarchy.org/manual/` and list its current `/manual/<slug>/` table of contents. Update `PAGES` in `lib/ManualLinks.js` and `tests/manual-links.test.cjs` with the live slug.
2. **Bundled or user apps (`library/*.json`):**
   - Check `pacman -Qi <package>` first for an updated official `URL`.
   - Search the web for the app's official keyboard-shortcuts documentation page first, falling back to its official docs or repository homepage.
   - Confirm the replacement URL uses `https://` and resolves cleanly without whitespace.
   - If an app no longer has a verified official documentation page, remove `"docsUrl"` from that JSON file rather than leaving a dead link or guessing.

## 3. Validate and verify

After updating `lib/ManualLinks.js` or `library/*.json`:

```bash
python3 scripts/check-shortcuts.py library/
just ci
```

If you changed `lib/ManualLinks.js`, restart the shell (`omarchy restart shell`) and run `node --test tests/shell-smoke.cjs`.

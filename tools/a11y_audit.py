"""Automated accessibility / usability audit for Cozmo Companion.

Runs the app against the isolated twin in a temp data folder, opens it in
headless Chrome via CDP and checks:
- landmarks, skip link, language, duplicate IDs, images alt
- interactive controls accessible names (Chrome Accessibility tree)
- WCAG AA contrast for visible text (computed colors + effective backgrounds)
- touch target sizes
- keyboard focus: skip link, focus trap in Blackjack / voice / wizard, Esc + focus restore
- reflow at 320 px width (main panel + Blackjack modal)
- prefers-reduced-motion support

Usage:
    python tools/a11y_audit.py
    python tools/a11y_audit.py --json out.json

It prints a summary and exits non-zero if any hard check fails.
Manual checks that still need a human (NVDA/Narrator, real user tests) are
listed in docs/ACCESSIBILITY.md.
"""
from __future__ import annotations

import argparse
import base64
import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class CDP:
    def __init__(self, profile: Path, width: int = 1414, height: int = 1000):
        self.proc = None
        self.ws = None
        self.counter = 0
        self.profile = profile
        self.width = width
        self.height = height
        self.dbg_port = free_port()

    def __enter__(self):
        from websockets.sync.client import connect
        self.proc = subprocess.Popen(
            [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
             f"--remote-debugging-port={self.dbg_port}",
             f"--user-data-dir={self.profile}",
             f"--window-size={self.width},{self.height}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        url = None
        for _ in range(80):
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{self.dbg_port}/json/list", timeout=2
                ) as r:
                    targets = json.loads(r.read().decode())
                page = next((t for t in targets if t.get("type") == "page"), None)
                if page:
                    url = page["webSocketDebuggerUrl"]
                    break
            except Exception:
                time.sleep(0.25)
        if not url:
            raise RuntimeError("Chrome CDP target not found")
        self.ws = connect(url, max_size=60 * 1024 * 1024)
        self.call("Page.enable")
        self.call("Runtime.enable")
        self.call("Accessibility.enable")
        self.set_size(self.width, self.height)
        return self

    def __exit__(self, *exc):
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except Exception:
                self.proc.kill()

    def call(self, method, params=None):
        self.counter += 1
        mid = self.counter
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                return msg.get("result", {})

    def ev(self, expr):
        res = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                             "awaitPromise": True})
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS error: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def set_size(self, width: int, height: int):
        self.call("Emulation.setDeviceMetricsOverride", {
            "width": width, "height": height, "deviceScaleFactor": 1, "mobile": False,
        })

    def goto(self, url: str, wait: float = 4.0):
        self.call("Page.navigate", {"url": url})
        time.sleep(wait)

    def key(self, key: str, code: str = "", key_code: int = 0, shift: bool = False):
        mods = 8 if shift else 0
        for typ in ("keyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", {
                "type": typ, "key": key, "code": code or key,
                "windowsVirtualKeyCode": key_code, "modifiers": mods,
            })


CONTRAST_JS = r"""
(() => {
  function parseColor(s) {
    s = (s || "").trim();
    let m = s.match(/^rgba?\(([^)]+)\)$/i);
    if (m) {
      const p = m[1].split(",").map(x => parseFloat(x.trim()));
      return [p[0]||0, p[1]||0, p[2]||0, p.length > 3 ? p[3] : 1];
    }
    m = s.match(/^#([0-9a-f]{6})$/i);
    if (m) {
      const v = parseInt(m[1], 16);
      return [(v>>16)&255, (v>>8)&255, v&255, 1];
    }
    return [0,0,0,0];
  }
  function over(fg, bg) {
    const a = fg[3];
    return [fg[0]*a + bg[0]*(1-a), fg[1]*a + bg[1]*(1-a), fg[2]*a + bg[2]*(1-a), 1];
  }
  function lum(c) {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); };
    return 0.2126*f(c[0]) + 0.7152*f(c[1]) + 0.0722*f(c[2]);
  }
  function ratio(a, b) {
    const l1 = lum(a), l2 = lum(b);
    return (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
  }
  function effectiveBg(el) {
    const layers = [];
    let node = el;
    while (node && node.nodeType === 1) {
      const cs = getComputedStyle(node);
      const c = parseColor(cs.backgroundColor);
      if (c[3] > 0.01) layers.push(c);
      if (c[3] >= 0.999) break;
      node = node.parentElement;
    }
    let bg = [15, 20, 32, 1]; // page base
    for (let i = layers.length - 1; i >= 0; i--) bg = over(layers[i], bg);
    return bg;
  }
  function cumulativeOpacity(el) {
    let op = 1, node = el;
    while (node && node.nodeType === 1) {
      op *= parseFloat(getComputedStyle(node).opacity || "1");
      node = node.parentElement;
    }
    return op;
  }
  function sel(el) {
    let s = el.tagName.toLowerCase();
    if (el.id) s += "#" + el.id;
    if (el.classList && el.classList.length) s += "." + [...el.classList].slice(0,2).join(".");
    return s;
  }
  const out = [];
  const seen = new Set();
  for (const el of document.querySelectorAll("body *")) {
    if (!el.offsetParent && getComputedStyle(el).position !== "fixed") continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none") continue;
    if (el.closest("[disabled]") || el.disabled || el.getAttribute("aria-hidden") === "true") continue;
    if (el.closest(".sr-only, .skip-link")) continue;
    let text = "";
    for (const n of el.childNodes) if (n.nodeType === 3) text += n.textContent;
    text = text.replace(/\s+/g, " ").trim();
    if (!text || text.length < 2) continue;
    // Skip gradient/background-image overlays where solid approximation lies.
    let node = el, hasImage = false;
    while (node && node.nodeType === 1) {
      const ncs = getComputedStyle(node);
      if (ncs.backgroundImage && ncs.backgroundImage !== "none") { hasImage = true; break; }
      if (ncs.backgroundColor && parseColor(ncs.backgroundColor)[3] >= 0.999) break;
      node = node.parentElement;
    }
    if (hasImage) continue;
    const fg0 = parseColor(cs.color);
    const bg = effectiveBg(el);
    const op = cumulativeOpacity(el);
    const fg = over([fg0[0], fg0[1], fg0[2], fg0[3] * op], bg);
    const r = ratio(fg, bg);
    const fs = parseFloat(cs.fontSize) || 16;
    const fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fw >= 700 && fs >= 18.66);
    const need = large ? 3.0 : 4.5;
    if (r < need - 0.05) {
      const key = [sel(el), text.slice(0,40), cs.color, cs.backgroundColor, fs, fw].join("|");
      if (seen.has(key)) continue;
      seen.add(key);
      out.push({
        selector: sel(el), text: text.slice(0, 60),
        ratio: Math.round(r * 100) / 100, need,
        font_size: fs, bold: fw >= 700, color: cs.color,
        bg: "rgb(" + bg.slice(0,3).map(x => Math.round(x)).join(",") + ")",
      });
    }
  }
  return out.slice(0, 80);
})()
"""


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", default="", help="write raw results JSON")
    args = parser.parse_args()

    import uvicorn
    from companion.config import Config
    from companion.server import create_app

    tmp = Path(tempfile.mkdtemp(prefix="cozmo_a11y_"))
    (tmp / "photos").mkdir()
    (tmp / "recordings").mkdir()
    data = tmp / "data"
    data.mkdir()
    (data / "settings.json").write_text(json.dumps({
        "lang": "es", "personality": "unleashed", "pet_enabled": False,
        "wake_mode": False, "faces_live": False, "conv_mode": "button",
    }), encoding="utf-8")
    port = free_port()
    cfg = Config()
    cfg.host, cfg.port, cfg.language, cfg.lang = "127.0.0.1", port, "es", "es"
    cfg.photos_dir, cfg.recordings_dir, cfg.data_dir = tmp / "photos", tmp / "recordings", data
    cfg.vosk_model = None
    cfg.ollama_url = "http://127.0.0.1:9"
    cfg.sim_mode = True
    app = create_app(cfg)
    hub = app.state.hub
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1).read()
            break
        except Exception:
            time.sleep(0.2)

    results = {}
    failures = []
    try:
        with CDP(tmp / "chrome") as cdp:
            # ---- A. Main panel (advanced mode so every card is audited) ----
            cdp.goto(f"http://127.0.0.1:{port}/?nowizard=1&simple=0", wait=4.5)
            base = cdp.ev(r"""(() => {
              const ids = [...document.querySelectorAll("[id]")].map(e => e.id);
              const dup = ids.filter((id, i) => ids.indexOf(id) !== i);
              const inter = [...document.querySelectorAll('button, [role="button"], a[href], input, select, textarea')]
                .filter(e => e.offsetParent !== null);
              const small = inter.filter(e => {
                if (e.matches("a[href]")) return false;
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && (r.width < 24 || r.height < 24);
              }).map(e => {
                const r = e.getBoundingClientRect();
                return {id: e.id || e.textContent.trim().slice(0,20) || e.tagName,
                        w: Math.round(r.width), h: Math.round(r.height)};
              });
              return {
                lang: document.documentElement.lang,
                title: document.title,
                skipLink: !!document.querySelector(".skip-link"),
                mainLandmark: !!document.querySelector("main#main-content"),
                h1: document.querySelectorAll("h1").length,
                duplicateIds: [...new Set(dup)],
                imagesWithoutAlt: [...document.querySelectorAll("img:not([alt])")].map(i => i.id || i.src),
                liveRegions: document.querySelectorAll("[aria-live]").length,
                dialogRoles: document.querySelectorAll('[role="dialog"]').length,
                smallTargets: small,
                horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth + 2,
                focusVisibleRule: (() => {
                  let found = false;
                  for (const sheet of document.styleSheets) {
                    try {
                      for (const rule of sheet.cssRules) {
                        if (rule.selectorText && rule.selectorText.includes("focus-visible")) found = true;
                      }
                    } catch (e) {}
                  }
                  return found;
                })(),
                reducedMotionRule: (() => {
                  let found = false;
                  for (const sheet of document.styleSheets) {
                    try {
                      for (const rule of sheet.cssRules) {
                        if (rule.conditionText && rule.conditionText.includes("prefers-reduced-motion")) found = true;
                      }
                    } catch (e) {}
                  }
                  return found;
                })(),
              };
            })()""")

            def check(name, ok, detail=""):
                results.setdefault("checks", []).append({"name": name, "ok": bool(ok), "detail": detail})
                if not ok:
                    failures.append(name)

            # Audit every workspace tab (the SPA is grouped into tab panels),
            # opening Casa's folded memories so every card is checked too.
            small_targets = []
            contrast = []
            for tab in ("cozmo", "jugar", "casa"):
                cdp.ev(f"window.activateTab && window.activateTab('{tab}')")
                time.sleep(0.35)
                if tab == "casa":
                    cdp.ev("(() => { const m = document.getElementById('card-memories'); if (m) m.open = true; })()")
                    time.sleep(0.35)
                small_targets.extend(cdp.ev(r"""(() => {
                  const inter = [...document.querySelectorAll('button, [role="button"], a[href], input, select, textarea')]
                    .filter(e => e.offsetParent !== null);
                  return inter.filter(e => {
                    if (e.matches("a[href]")) return false;
                    const r = e.getBoundingClientRect();
                    return r.width > 0 && r.height > 0 && (r.width < 24 || r.height < 24);
                  }).map(e => {
                    const r = e.getBoundingClientRect();
                    return {id: e.id || e.textContent.trim().slice(0,20) || e.tagName,
                            w: Math.round(r.width), h: Math.round(r.height)};
                  });
                })()""") or [])
                for item in (cdp.ev(CONTRAST_JS) or []):
                    if item not in contrast:
                        contrast.append(item)

            check("document lang is set (es)", base["lang"] == "es", base["lang"])
            check("skip link present", base["skipLink"])
            check("main landmark present", base["mainLandmark"])
            check("single h1 heading", base["h1"] == 1, str(base["h1"]))
            check("no duplicate IDs", not base["duplicateIds"], str(base["duplicateIds"]))
            check("all images have alt", not base["imagesWithoutAlt"], str(base["imagesWithoutAlt"]))
            check("ARIA live regions present", base["liveRegions"] >= 2, str(base["liveRegions"]))
            check("dialog roles declared", base["dialogRoles"] >= 3, str(base["dialogRoles"]))
            check("focus-visible CSS rule present", base["focusVisibleRule"])
            check("prefers-reduced-motion CSS rule present", base["reducedMotionRule"])
            small_ok = [s for s in small_targets if not (s.get("id", "").startswith("btn-help") or "help" in str(s.get("id", "")))]
            check("interactive targets >= 24px (except help pills)", not small_ok, json.dumps(small_ok[:10], ensure_ascii=False))
            check("no horizontal overflow at 1414px", not base["horizontalOverflow"])

            # ---- B. Accessible names from the Chrome accessibility tree ----
            ax = cdp.call("Accessibility.getFullAXTree")
            bad_ax = []
            interactive_roles = {"button", "link", "textbox", "combobox", "checkbox", "radio", "switch", "menuitem", "tab"}
            for node in ax.get("nodes", []):
                if node.get("ignored"):
                    continue
                role = (node.get("role") or {}).get("value")
                if role not in interactive_roles:
                    continue
                name = ((node.get("name") or {}).get("value") or "").strip()
                if not name:
                    bad_ax.append({"role": role, "nodeId": node.get("nodeId")})
            check("interactive controls have accessible names (AX tree)", not bad_ax, json.dumps(bad_ax[:10]))
            results["unlabeled_ax_nodes"] = bad_ax

            # ---- C. WCAG AA contrast audit on rendered text (all tabs) ----
            results["contrast_failures"] = contrast
            check("AA text contrast (visible text, main panel)", not contrast,
                  f"{len(contrast)} low-contrast element(s): " + json.dumps(contrast[:5], ensure_ascii=False))

            # ---- C2. Settings dialog (header gear): focus, names, contrast, trap ----
            cdp.ev("document.getElementById('btn-settings').focus(); document.getElementById('btn-settings').click()")
            time.sleep(0.5)
            settings_open = cdp.ev("document.getElementById('settings-overlay').classList.contains('active') && !!document.activeElement.closest('#settings-overlay')")
            settings_small = cdp.ev(r"""(() => {
              const inter = [...document.querySelectorAll('#settings-overlay button, #settings-overlay a[href], #settings-overlay input, #settings-overlay select')]
                .filter(e => e.offsetParent !== null);
              return inter.filter(e => {
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && (r.width < 24 || r.height < 24);
              }).map(e => {
                const r = e.getBoundingClientRect();
                return {id: e.id || e.textContent.trim().slice(0,20) || e.tagName,
                        w: Math.round(r.width), h: Math.round(r.height)};
              });
            })()""") or []
            settings_contrast = cdp.ev(CONTRAST_JS) or []
            results["contrast_failures_settings"] = settings_contrast
            check("Settings dialog opens from the header gear and takes focus", bool(settings_open))
            check("settings dialog interactive targets >= 24px", not settings_small,
                  json.dumps(settings_small[:10], ensure_ascii=False))
            settings_ax = cdp.call("Accessibility.getFullAXTree")
            settings_bad = []
            for node in settings_ax.get("nodes", []):
                if node.get("ignored"):
                    continue
                role = (node.get("role") or {}).get("value")
                if role not in interactive_roles:
                    continue
                name = ((node.get("name") or {}).get("value") or "").strip()
                if not name:
                    settings_bad.append({"role": role, "nodeId": node.get("nodeId")})
            check("settings dialog controls have accessible names", not settings_bad, json.dumps(settings_bad[:8]))
            check("AA text contrast (settings dialog)", not settings_contrast,
                  f"{len(settings_contrast)} low-contrast element(s): " + json.dumps(settings_contrast[:5], ensure_ascii=False))
            settings_stayed = True
            for _ in range(18):
                cdp.key("Tab", "Tab", 9)
                if not cdp.ev("!!document.activeElement.closest('#settings-overlay')"):
                    settings_stayed = False
                    break
            check("Settings dialog keeps keyboard focus trapped", settings_stayed)
            cdp.key("Escape", "Escape", 27)
            time.sleep(0.35)
            check("Esc closes Settings dialog and returns focus to the gear",
                  bool(cdp.ev("!document.getElementById('settings-overlay').classList.contains('active') && document.activeElement && document.activeElement.id === 'btn-settings'")))

            # ---- C3. Help pills stay hidden until the single ? button asks for them ----
            cdp.ev("window.scrollTo(0, 0)")
            help_default = cdp.ev("({total: document.querySelectorAll('.btn-help').length, visible: [...document.querySelectorAll('.btn-help')].filter(b => b.offsetParent !== null).length})")
            cdp.ev("document.getElementById('btn-help-mode').click()")
            time.sleep(0.35)
            help_on = cdp.ev("({pressed: document.getElementById('btn-help-mode').getAttribute('aria-pressed'), visible: [...document.querySelectorAll('.btn-help')].filter(b => b.offsetParent !== null).length})")
            check("help pills are hidden by default", help_default["total"] > 0 and help_default["visible"] == 0,
                  json.dumps(help_default))
            check("single ? button reveals per-control help pills",
                  help_on["pressed"] == "true" and help_on["visible"] > 0, json.dumps(help_on))
            cdp.ev("document.getElementById('btn-help-mode').click()")
            time.sleep(0.25)
            check("? button hides help pills again",
                  bool(cdp.ev("[...document.querySelectorAll('.btn-help')].every(b => b.offsetParent === null)")))

            # ---- D. Keyboard: first Tab reaches skip link + focus visible ----
            # Reload so sequential focus starts at the very top of the page
            # (the settings/help checks above left focus in the header).
            cdp.goto(f"http://127.0.0.1:{port}/?nowizard=1&simple=0", wait=4.0)
            cdp.call("Runtime.evaluate", {"expression": "document.body.focus(); window.scrollTo(0, 0);"})
            cdp.key("Tab", "Tab", 9)
            time.sleep(0.2)
            first_focus = cdp.ev(r"""(() => {
              const el = document.activeElement;
              if (!el) return null;
              const cs = getComputedStyle(el);
              return {cls: el.className, tag: el.tagName,
                      outline: cs.outlineStyle + " " + cs.outlineWidth,
                      focusVisible: el.matches(":focus-visible")};
            })()""")
            check("first Tab focuses the skip link", bool(first_focus and "skip-link" in str(first_focus.get("cls"))),
                  json.dumps(first_focus, ensure_ascii=False))
            check("keyboard focus has visible outline",
                  bool(first_focus and first_focus.get("outline") not in ("none 0px", "none 1px", "none 2px")
                       and first_focus.get("focusVisible")),
                  json.dumps(first_focus, ensure_ascii=False))

            # ---- E. Blackjack modal: accessible names, contrast, focus trap, Esc, restore ----
            cdp.ev("window.activateTab && window.activateTab('cozmo')")
            time.sleep(0.35)
            cdp.ev("document.getElementById('btn-blackjack').focus(); document.getElementById('btn-blackjack').click()")
            time.sleep(0.6)
            modal_ax = cdp.call("Accessibility.getFullAXTree")
            modal_bad = []
            for node in modal_ax.get("nodes", []):
                if node.get("ignored"):
                    continue
                role = (node.get("role") or {}).get("value")
                if role not in interactive_roles:
                    continue
                name = ((node.get("name") or {}).get("value") or "").strip()
                if not name:
                    modal_bad.append({"role": role, "nodeId": node.get("nodeId")})
            check("Blackjack modal controls have accessible names", not modal_bad, json.dumps(modal_bad[:8]))
            focus_inside_start = cdp.ev("!!document.activeElement.closest('#blackjack-overlay')")
            check("Blackjack modal receives focus on open", bool(focus_inside_start))
            stayed = True
            for _ in range(18):
                cdp.key("Tab", "Tab", 9)
                if not cdp.ev("!!document.activeElement.closest('#blackjack-overlay')"):
                    stayed = False
                    break
            check("Blackjack modal keeps keyboard focus trapped", stayed)
            cdp.key("Escape", "Escape", 27)
            time.sleep(0.3)
            closed = cdp.ev("!document.getElementById('blackjack-overlay').classList.contains('active')")
            focus_back = cdp.ev("document.activeElement && document.activeElement.id === 'btn-blackjack'")
            check("Esc closes Blackjack modal", closed)
            check("focus returns to the Blackjack trigger", bool(focus_back))
            modal_contrast = []
            # contrast inside blackjack was skipped while closed; open again for contrast check
            cdp.ev("document.getElementById('btn-blackjack').click()")
            time.sleep(0.4)
            modal_contrast = cdp.ev(CONTRAST_JS) or []
            results["contrast_failures_blackjack"] = modal_contrast
            check("AA text contrast (Blackjack modal)", not modal_contrast,
                  f"{len(modal_contrast)} low-contrast element(s): " + json.dumps(modal_contrast[:5], ensure_ascii=False))
            cdp.key("Escape", "Escape", 27)
            time.sleep(0.2)

            # ---- F. Voice overlay: focus trap + Esc + reduced motion ----
            cdp.ev("document.getElementById('btn-voice-mode').click()")
            time.sleep(0.5)
            voice_focus = cdp.ev("!!document.activeElement.closest('#voice-overlay')")
            check("voice overlay receives focus on open", bool(voice_focus))
            voice_stayed = True
            for _ in range(10):
                cdp.key("Tab", "Tab", 9)
                if not cdp.ev("!!document.activeElement.closest('#voice-overlay')"):
                    voice_stayed = False
                    break
            check("voice overlay keeps keyboard focus trapped", voice_stayed)
            cdp.call("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
            time.sleep(0.2)
            rm = cdp.ev(r"""(() => {
              const orb = document.getElementById('voice-orb');
              const cs = getComputedStyle(orb);
              const dur = parseFloat(cs.animationDuration) || 0;
              return {matches: matchMedia('(prefers-reduced-motion: reduce)').matches, dur};
            })()""")
            check("prefers-reduced-motion disables animations", rm["matches"] and rm["dur"] < 0.01, json.dumps(rm))
            cdp.call("Emulation.setEmulatedMedia", {"features": []})
            cdp.key("Escape", "Escape", 27)
            time.sleep(0.3)
            check("Esc closes voice overlay and restores focus",
                  bool(cdp.ev("!document.getElementById('voice-overlay').classList.contains('active') && document.body.classList.contains('simple-mode') === false")))
            # Focus should be back on the trigger (or at least outside the overlay)
            check("focus restored after voice overlay",
                  bool(cdp.ev("document.activeElement && document.activeElement.id === 'btn-voice-mode'")))

            # ---- G. Reflow at 320px (panel + Blackjack modal) ----
            cdp.set_size(320, 800)
            time.sleep(0.6)
            reflow = cdp.ev("({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
            check("panel reflows without horizontal scroll at 320px", reflow["sw"] <= reflow["iw"] + 2, json.dumps(reflow))
            cdp.ev("document.getElementById('btn-blackjack').click()")
            time.sleep(0.5)
            bj_reflow = cdp.ev("""(() => {
              const ov = document.getElementById('blackjack-overlay');
              const panel = ov.querySelector('.bj-panel');
              return {ovw: ov.scrollWidth, ovc: ov.clientWidth,
                      pw: panel.getBoundingClientRect().width,
                      vw: window.innerWidth};
            })()""")
            check("Blackjack modal reflows at 320px", bj_reflow["ovw"] <= bj_reflow["ovc"] + 2 and bj_reflow["pw"] <= bj_reflow["vw"],
                  json.dumps(bj_reflow))
            cdp.key("Escape", "Escape", 27)

            results["summary"] = {
                "checks": len(results.get("checks", [])),
                "failed": len(failures),
                "failures": failures,
            }
    finally:
        server.should_exit = True
        th.join(timeout=15)
        time.sleep(0.3)
        try:
            hub._close_memories()
        except Exception:
            pass
        try:
            hub.pet.stop()
        except Exception:
            pass
        try:
            hub.robot.shutdown()
        except Exception:
            pass

    print(json.dumps(results, ensure_ascii=False, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    s = results.get("summary", {})
    print(f"\n{int(s.get('checks',0)) - int(s.get('failed',0))}/{s.get('checks',0)} automated accessibility checks passed")
    if failures:
        print("FAILED:", ", ".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

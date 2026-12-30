#!/usr/bin/env python3
"""Optional browser checks on the staged site. Needs Playwright and Chrome; the build does not.

    python3 dev/browser_qa.py --shots DIR [--axe path/to/axe.min.js]

Renders 5 locales x 5 widths x light and dark, then checks motion, menu and no-JavaScript behaviour.
"""
import argparse
import functools
import http.server
import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CONTENT, STAGE, load_json  # noqa: E402

WIDTHS = {320: 720, 390: 844, 768: 1024, 1280: 800, 1920: 1080}

MEASURE = """() => {
  const vw = document.documentElement.clientWidth, out = {}, visible = e => e.checkVisibility();
  out.overflow = document.documentElement.scrollWidth - vw;
  out.outside = [...document.querySelectorAll('body *')].filter(e => visible(e) && !e.closest('.skip')
      && (e.getBoundingClientRect().right > vw + 1 || e.getBoundingClientRect().left < -1)).map(e => e.outerHTML.slice(0, 90));
  out.broken = [];
  const cjk = /[\\u3000-\\u9fff\\uff00-\\uffef]/, walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    if (!visible(n.parentElement)) continue;
    for (const m of n.data.matchAll(/[^\\s—/·]+/g)) {
      if (cjk.test(m[0])) continue;
      const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
      if (new Set([...r.getClientRects()].map(b => Math.round(b.top))).size > 1) out.broken.push(m[0]);
    }
  }
  out.small = [...document.querySelectorAll('a,button,summary')].filter(e => visible(e) && !e.closest('.skip,p,h4'))
      .map(e => [e.getBoundingClientRect(), e.textContent.trim()]).filter(([b]) => b.height < 24 || b.width < 24).map(x => x[1]);
  const css = (s, p) => getComputedStyle(document.querySelector(s))[p], g = document.getElementById('globe');
  out.h1 = css('h1', 'fontSize'); out.h2 = css('main h2', 'fontSize'); out.body = css('body', 'lineHeight');
  out.canvas = css('body', 'backgroundColor'); out.globe = g.naturalWidth; out.globeBox = Math.round(g.getBoundingClientRect().width);
  out.square = Math.abs(g.getBoundingClientRect().width - g.getBoundingClientRect().height) < 1;
  out.upper = [...document.querySelectorAll('*')].some(e => getComputedStyle(e).textTransform !== 'none');
  out.cls = window.__cls; out.cookies = document.cookie; out.storage = localStorage.length + sessionStorage.length;
  out.nav = visible(document.querySelector('.nav')); out.menu = visible(document.querySelector('.menu'));
  out.langs = visible(document.querySelector('.langs'));
  return out; }"""
CLS = """window.__cls = 0; new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; })
  .observe({type: 'layout-shift', buffered: true});"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shots", type=Path, required=True)
    ap.add_argument("--axe", type=Path)
    args = ap.parse_args()
    args.shots.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(STAGE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    failures, views, checks, axe_rules = [], 0, 0, set()

    def expect(ok, where, what):
        nonlocal checks
        checks += 1
        if not ok:
            failures.append(f"{where}: {what}")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")

        def open_page(path, width, **options):
            context = browser.new_context(viewport={"width": width, "height": WIDTHS.get(width, 800)}, **options)
            tab = context.new_page()
            tab.requests, tab.errors = [], []
            tab.on("request", lambda r: tab.requests.append(r.url))
            tab.on("console", lambda m: tab.errors.append(m.text) if m.type in ("error", "warning") else None)
            tab.on("pageerror", lambda e: tab.errors.append(str(e)))
            if options.get("java_script_enabled", True):
                tab.add_init_script(CLS)
            tab.goto(f"{base}/{path}", wait_until="networkidle")
            return tab

        for page in load_json(CONTENT / "facts.json")["locales"]:
            for width in WIDTHS:
                for scheme in ("light", "dark"):
                    where = f"{page['key']} {width} {scheme}"
                    tab = open_page(page["path"], width, color_scheme=scheme)
                    m = tab.evaluate(MEASURE)
                    views += 1
                    expect(m["overflow"] <= 0 and not m["outside"], where, f"overflow {m['overflow']} {m['outside'][:3]}")
                    expect(not m["broken"], where, f"words split across lines: {m['broken'][:5]}")
                    expect(not m["small"], where, f"targets under 24px: {m['small'][:5]}")
                    expect(m["h1"] == ("44px" if width >= 768 else "32px"), where, f"h1 {m['h1']}")
                    expect(m["h2"] == ("28px" if width >= 768 else "24px"), where, f"h2 {m['h2']}")
                    expect(m["canvas"] == ("rgb(248, 248, 246)" if scheme == "light" else "rgb(11, 13, 16)"), where, m["canvas"])
                    expect(m["globe"] == 672 and m["square"], where, "globe not loaded or not square")
                    expect(width >= 640 or 230 <= m["globeBox"] <= 280, where, f"globe box {m['globeBox']}")
                    expect(not m["upper"], where, "text-transform is used")
                    expect(m["cls"] < 0.01, where, f"layout shift {m['cls']}")
                    expect(m["cookies"] == "" and m["storage"] == 0, where, "browser storage used")
                    expect(m["nav"] == (width >= 1024) and m["langs"] == (width >= 1280) and m["menu"] == (width < 1280), where, "wrong navigation")
                    expect(all(u.startswith(base) for u in tab.requests), where, f"third-party request {tab.requests}")
                    expect(not tab.errors, where, f"console: {tab.errors[:3]}")
                    if args.axe:
                        # The page policy blocks injected scripts, so axe runs in a context that ignores it.
                        a = open_page(page["path"], width, color_scheme=scheme, bypass_csp=True)
                        a.add_script_tag(path=str(args.axe))
                        r = a.evaluate("async () => await axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']})")
                        axe_rules |= {x["id"] for x in r["passes"]}
                        expect(not r["violations"], where, "axe: " + json.dumps(
                            [[v["id"], v["nodes"][0]["html"][:100], v["nodes"][0].get("failureSummary", "")[:160]] for v in r["violations"]]))
                        a.context.close()
                    tab.screenshot(path=str(args.shots / f"{page['key']}-{width}-{scheme}.png"), full_page=True)
                    tab.context.close()

        for page in load_json(CONTENT / "facts.json")["locales"]:
            k = page["key"]
            state = "() => [document.getElementById('globe').getAttribute('src').includes('static'), document.getElementById('globe-motion').getAttribute('aria-pressed'), document.getElementById('globe-motion').hidden]"
            tab = open_page(page["path"], 390)
            button = tab.locator("#globe-motion")
            box = button.bounding_box()
            expect(tab.evaluate(state) == [False, "true", False], k, "motion should start when allowed")
            expect(box["width"] >= 44 and box["height"] >= 44, k, f"button size {box}")
            one = tab.locator(".frame").screenshot()
            tab.wait_for_timeout(1500)
            expect(tab.locator(".frame").screenshot() != one, k, "globe does not move")
            button.focus()
            tab.keyboard.press("Space")
            expect(tab.evaluate(state) == [True, "false", False], k, "Space should pause")
            tab.wait_for_timeout(300)
            one = tab.locator(".frame").screenshot()
            tab.wait_for_timeout(1000)
            expect(tab.locator(".frame").screenshot() == one, k, "paused globe still moves")
            tab.keyboard.press("Enter")
            expect(tab.evaluate(state) == [False, "true", False], k, "Enter should play")
            tab.emulate_media(reduced_motion="reduce")
            tab.wait_for_timeout(100)
            expect(tab.evaluate(state) == [True, "false", True], k, "live switch to reduced motion")
            tab.locator("summary").focus()
            tab.keyboard.press("Enter")
            expect(tab.evaluate("document.querySelector('.menu').open"), k, "menu opens by keyboard")
            tab.screenshot(path=str(args.shots / f"{k}-390-menu.png"))
            expect(tab.evaluate("document.documentElement.scrollWidth <= innerWidth"), k, "menu overflows")
            tab.keyboard.press("Escape")
            expect(tab.evaluate("!document.querySelector('.menu').open && document.activeElement.tagName === 'SUMMARY'"), k, "Escape closes and returns focus")
            tab.context.close()
            tab = open_page(page["path"], 390, reduced_motion="reduce")
            expect(tab.evaluate(state) == [True, "false", True], k, "reduced motion stays still")
            expect(not any("detail.svg" in u for u in tab.requests), k, "animated file fetched under reduced motion")
            tab.context.close()
            tab = open_page(page["path"], 390, java_script_enabled=False)
            expect(not any("detail.svg" in u for u in tab.requests) and not tab.locator("#globe-motion").is_visible(), k, "no-JavaScript state")
            tab.locator("summary").click()
            expect(tab.locator(".panel").is_visible(), k, "menu works without JavaScript")
            tab.context.close()
            tab = open_page(page["path"], 1280)
            tab.keyboard.press("Tab")
            expect(tab.evaluate("document.activeElement.className") == "skip", k, "skip link is the first stop")
            tab.context.close()
        browser.close()
    server.shutdown()
    print(json.dumps({"views": views, "checks": checks, "axe_rules_passed": len(axe_rules), "failures": failures}, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

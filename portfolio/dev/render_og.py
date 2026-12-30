#!/usr/bin/env python3
"""Optional: redraw the typographic share images. Needs Playwright and Chrome; the build does not.

    python3 dev/render_og.py
"""
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CONTENT, SRC, load_json  # noqa: E402

PAGE = """<!doctype html><html lang="{lang}"><meta charset="utf-8"><style>
*{{margin:0;box-sizing:border-box}}
body{{width:1200px;height:630px;background:#F8F8F6;color:#111315;padding:72px;display:grid;grid-template-rows:auto 1fr auto;
font-family:"Inter","Noto Sans CJK {cjk}",sans-serif}}
p{{font:400 21px/1.45 "Liberation Mono","Noto Sans CJK {cjk}",monospace;color:#5B636E}}
h1{{align-self:center;font-size:{size}px;line-height:1.12;font-weight:600;letter-spacing:{track};text-wrap:balance;word-break:{wb}}}
h1 span{{display:block;color:#A61C1C}}
footer{{border-top:1px solid #111315;padding-top:22px}}
</style><p>{eyebrow}</p><h1>{name}<span>{tagline}</span></h1><footer><p>cagdasinalaof.github.io/{path}</p></footer></html>"""


def main() -> None:
    from playwright.sync_api import sync_playwright
    facts = load_json(CONTENT / "facts.json")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        tab = browser.new_page(viewport={"width": 1200, "height": 630})
        for page in facts["locales"]:
            t = load_json(CONTENT / f"{page['key']}.json")["hero"]
            asian = page["key"] in ("zh-hans", "ko")
            tab.set_content(PAGE.format(
                lang=page["lang"], cjk="KR" if page["key"] == "ko" else "SC", size=84, path=page["path"],
                track="0" if asian else "-.025em", wb="keep-all" if page["key"] == "ko" else "normal",
                eyebrow=escape(t["eyebrow"]), name=escape(facts["person"]["name"]), tagline=escape(t["tagline"])))
            tab.screenshot(path=str(SRC / "assets" / f"og-{page['key']}.png"))
        browser.close()


if __name__ == "__main__":
    main()

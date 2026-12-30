import copy
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html import unescape
from pathlib import Path

import tests  # noqa: F401
import build
import blog
import derive_globe
from common import CONTENT, HERE, ORIGIN, SNAPSHOT, SRC, STAGE, Rejected, is_protected, load_json, write_stage

FACTS = load_json(CONTENT / "facts.json")
SNAP = load_json(Path(__file__).parent / "fixtures/initial_snapshot.json")
LIVE_FILES = build.render_site(load_json(SNAPSHOT))
FILES = build.render_site(SNAP)
PAGES = {o["key"]: FILES[f"{o['path']}index.html"].decode("utf-8") for o in FACTS["locales"]}
TEXT = {k: re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", re.sub(r"<script.*?</script>", "", v, flags=re.S)))) for k, v in PAGES.items()}


def shape(value):
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    return [shape(v) for v in value] if isinstance(value, list) else type(value).__name__


def graph(html):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)[1])["@graph"]


class Output(unittest.TestCase):
    def test_complete_file_set(self):
        self.assertEqual({k for k in FILES if not k.startswith("assets/")},
                         ({"index.html", "tr/index.html", "zh-hans/index.html", "es/index.html", "ko/index.html", "sitemap.xml"}
                         | {blog.blog_index(o).lstrip("/")+"index.html" for o in FACTS["locales"]}
                         | {blog.article_path(a).lstrip("/")+"index.html" for a in load_json(CONTENT/"blog.json")["articles"]}))

    def test_shipped_site_matches_the_source(self):
        self.assertEqual({p.relative_to(STAGE).as_posix(): p.read_bytes() for p in STAGE.rglob("*") if p.is_file()}, LIVE_FILES)

    def test_same_bytes_in_separate_processes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for seed, zone in (("0", "UTC"), ("1", "Asia/Seoul")):
                subprocess.run([sys.executable, str(HERE / "build.py"), "--out", f"{tmp}/{seed}"], check=True, capture_output=True,
                               cwd=tmp, env={**os.environ, "PYTHONHASHSEED": seed, "TZ": zone, "LC_ALL": "C"})
                built = {p.relative_to(Path(tmp, seed)).as_posix(): p.read_bytes() for p in Path(tmp, seed).rglob("*") if p.is_file()}
                self.assertEqual(built, LIVE_FILES)

    def test_protected_paths(self):
        for rel in FILES:
            self.assertFalse(is_protected(rel), rel)
        with tempfile.TemporaryDirectory() as tmp:
            for rel in ("llms.txt", "robots.txt", ".well-known/ard.json", "skills/x/SKILL.md", "README.md", "local-release-check/index.html",
                        "depth-of-field/x", ".github/workflows/x.yml", "../x", "/x", "a//b", ".nojekyll", "CNAME"):
                with self.subTest(rel), self.assertRaises(Rejected):
                    write_stage({rel: b""}, Path(tmp) / "site")

    def test_compact_portfolio_structure(self):
        for html in PAGES.values():
            self.assertLess(html.index('class="author-portrait"'), html.index('id="books"'))
            self.assertLess(html.index('id="discovery"'), html.index('id="portfolio-globe"'))
            self.assertIn('class="discovery-cells"', html)
            self.assertEqual(html.count('class="discovery-path mono"'), 8)
            self.assertLess(html.index('id="books"'), html.index('id="projects"'))
            self.assertIn('<details class="ig-disclosure">', html)
            self.assertEqual(html.count('<details class="project-disclosure">'), 4)
            self.assertIn('<details class="repo-disclosure">', html)
            self.assertIn('class="repo-scroll" tabindex="0"', html)

    def test_budgets(self):
        def packed(*names):
            return sum(len(gzip.compress(FILES[n], 9, mtime=0)) for n in names)
        for o in FACTS["locales"]:
            self.assertLessEqual(packed(f"{o['path']}index.html"), 25 * 1024)
        self.assertLessEqual(packed("assets/site.css"), 12 * 1024)
        self.assertLessEqual(packed("assets/site.js"), 3 * 1024)
        self.assertLessEqual(packed(*("assets/" + name for name in ("inal-globe.js", "inal-globe.css", "globe-vendor.js", "globe-atlas.js", "portfolio-globe.js", "portfolio-globe.css", "portfolio-globe-poster.svg", "favicon.svg"))), 150 * 1024)

    def test_no_remote_dependency(self):
        for name in ("assets/site.css", "assets/site.js"):
            self.assertNotRegex(FILES[name].decode(), r"https?:|//[a-z]|@import|url\(|fetch\(|XMLHttp|cookie|localStorage|text-transform")
        for html in PAGES.values():
            self.assertIn("default-src 'none'", html)
            self.assertNotRegex(html, r"<iframe|<form|onerror=|preconnect|dns-prefetch")

    def test_no_placeholder_or_address(self):
        for key, html in PAGES.items():
            self.assertNotRegex(html, r"(?i:lorem|placeholder|mailto:|undefined)|\bTODO\b|\{[a-z]+\}|None<")
            self.assertNotRegex(TEXT[key], r"[\w.]+@[\w.]+")


class Localisation(unittest.TestCase):
    def test_same_structure(self):
        first = shape(load_json(CONTENT / "en.json"))
        for o in FACTS["locales"]:
            self.assertEqual(shape(load_json(CONTENT / f"{o['key']}.json")), first, o["key"])

    def test_nothing_left_in_english(self):
        # Names, product terms and one-word labels may match. Sentences may not.
        def sentences(value):
            if isinstance(value, dict):
                value = list(value.values())
            return [s for v in value for s in sentences(v)] if isinstance(value, list) else [value] * (value.count(" ") >= 3)
        english = set(sentences(load_json(CONTENT / "en.json")))
        for key in ("tr", "zh-hans", "es", "ko"):
            self.assertEqual(english & set(sentences(load_json(CONTENT / f"{key}.json"))), set(), key)

    def test_name_and_turkish_capitals(self):
        for html in PAGES.values():
            self.assertIn("Çağdaş \u0130NAL", html)
            self.assertNotRegex(html, r"Çağdaş INAL|Cagdas|Çağdaş İnal")
        self.assertIn("BAĞIMSIZ ARAŞTIRMA VE AÇIK KAYNAK MÜHENDİSLİĞİ", PAGES["tr"])

    def test_language_links_are_reciprocal(self):
        expected = {(o["lang"], f"{ORIGIN}/{o['path']}") for o in FACTS["locales"]} | {("x-default", f"{ORIGIN}/")}
        for o in FACTS["locales"]:
            html = PAGES[o["key"]]
            self.assertIn(f'<html lang="{o["lang"]}">', html)
            self.assertIn(f'<link rel="canonical" href="{ORIGIN}/{o["path"]}">', html)
            self.assertEqual(set(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', html)), expected)
            self.assertEqual(html.count('aria-current="page"'), 2)
            self.assertNotIn("location", FILES["assets/site.js"].decode())

    def test_sitemap(self):
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}
        urls = ET.fromstring(FILES["sitemap.xml"]).findall("s:url", ns)
        self.assertEqual([u.find("s:loc", ns).text for u in urls], [f"{ORIGIN}/{o['path']}{suffix}" for suffix in ("", "blog/") for o in FACTS["locales"]])
        self.assertTrue(all(len(u.findall("x:link", ns)) == 6 for u in urls))


class Facts(unittest.TestCase):
    def test_every_required_link_in_every_locale(self):
        required = """/bibliographic-verification-lab/ /local-release-check/ /depth-of-field/ /local-release-check/llms.txt /llms.txt /robots.txt /sitemap.xml
            /.well-known/ard.json /.well-known/ai-catalog.json /skills/local-release-check/SKILL.md /skills/bibliographic-verification-lab/SKILL.md
            https://github.com/cagdasinalaof https://github.com/cagdasinalaof/bibliographic-verification-lab https://github.com/cagdasinalaof/defensive-source-audit
            https://github.com/cagdasinalaof/defensive-source-audit/releases/tag/v0.4.1 https://github.com/cagdasinalaof/local-release-check
            https://github.com/cagdasinalaof/local-release-check/releases/tag/v0.1.1 https://github.com/cagdasinalaof/depth-of-field
            https://huggingface.co/spaces/cagdasinal/bibliographic-verification-demo https://orcid.org/0009-0006-2721-8749 https://www.cagdasinal.com.tr/
            https://www.linkedin.com/in/cagdasinal/ https://doi.org/10.2139/ssrn.7089919 https://doi.org/10.2139/ssrn.7200358 https://doi.org/10.2139/ssrn.7210139
            https://istihbaratteorisi.com.tr/ https://www.kobo.com/tr/tr/ebook/stihbarat-teorisi-2026 https://www.kobo.com/ca/en/ebook/intelligence-theory-2026
            https://www.kobo.com/mx/es/ebook/teoria-de-la-inteligencia-2026-es https://chronolife.com.tr/ https://kpopworld.blog/eventica-events/en/
            https://www.ekinseyir.com.tr/""".split()
        for key, html in PAGES.items():
            links = set(re.findall(r'<a [^>]*?href="([^"]+)"', html))
            self.assertEqual(set(required) - links, set(), key)
            self.assertIn('<link rel="ard" href="/.well-known/ard.json">', html)

    def test_titles_and_numbers(self):
        for text in TEXT.values():
            for item in FACTS["papers"] + FACTS["books"]:
                self.assertIn(item["title"], text)
            for value in ("9798240930553", "9798256121396", "9798349455094", "Eventica®", "Jack Herrington", "0.4.1", "0.1.1"):
                self.assertIn(value, text)
            self.assertRegex(text, r"(?<!\d)90(?!\d)")

    def test_limits_are_stated(self):
        for phrase in ("Not a validated benchmark", "Intel macOS and Windows are untested", "macOS is untested", "Not a penetration test",
                       "does not sign releases", "Not entirely original software", "not peer-reviewed", "No human study is reported here",
                       "NOT LIVE DATA"):
            self.assertIn(phrase, TEXT["en"])

    def test_structured_data(self):
        for html in PAGES.values():
            nodes = graph(html)
            kinds = [n["@type"] for n in nodes]
            self.assertEqual(sorted(kinds), sorted(["Person", "WebSite", "ProfilePage"] + ["SoftwareSourceCode"] * 4 + ["CreativeWork"] * 3 + ["Book"] * 3))
            text = json.dumps(nodes)
            for word in ("affiliation", "alumniOf", "award", "hasCredential", "worksFor", "aggregateRating", "ScholarlyArticle"):
                self.assertNotIn(f'"{word}"', text)
            books = {n["isbn"]: (n["name"], n["inLanguage"]) for n in nodes if n["@type"] == "Book"}
            self.assertEqual(books, {"9798240930553": ("İstihbarat Teorisi 2026", "tr"),
                                     "9798256121396": ("Intelligence Theory 2026", "en"),
                                     "9798349455094": ("Teoría de la Inteligencia 2026", "es")})
            adapted = next(n for n in nodes if n["name"] == "Depth of Field")
            self.assertNotIn("author", adapted)
            self.assertEqual(adapted["isBasedOn"]["author"]["name"], "Jack Herrington")

    def test_social_cards_exist(self):
        for o in FACTS["locales"]:
            image = re.search(r'property="og:image" content="([^"]+)"', PAGES[o["key"]])[1]
            data = FILES[image.removeprefix(f"{ORIGIN}/")]
            self.assertEqual((int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")), (1200, 630))


class Snapshot(unittest.TestCase):
    def test_first_snapshot_holds_only_supplied_facts(self):
        self.assertEqual({r["name"]: (r["id"], r["language"]) for r in SNAP["repos"]}, {
            "bibliographic-verification-lab": (1511882278, "Python"), "cagdasinalaof": (1513516913, None),
            "cagdasinalaof.github.io": (1517457862, "HTML"), "defensive-source-audit": (1513596949, "Python"),
            "depth-of-field": (1474259729, "TypeScript"), "first": (1388820795, None), "local-release-check": (1517266400, "Python")})
        for r in SNAP["repos"]:
            self.assertEqual([r[k] for k in ("description", "updated_at", "archived", "fork")], [None] * 4)

    def test_hand_edited_snapshot_is_checked_again(self):
        def change(path, value):
            snap = copy.deepcopy(SNAP)
            target = snap
            for step in path[:-1]:
                target = target[step]
            target[path[-1]] = value
            return snap
        for path, value in ((("repos", 0, "name"), "../x"), (("repos", 0, "description"), "a\u202eb"), (("repos", 0, "language"), "<b>"),
                            (("profile", "bio"), "me@example.org"), (("readme", "publications", 0, "url"), "https://evil.example/"),
                            (("taken_at",), "today"), (("repos",), []), (("schema",), 2), (("readme", "flagship", 0, "repo"), "a/b")):
            with self.subTest(path), self.assertRaises(Rejected):
                build.render_site(change(path, value))

    def test_timestamp_is_shown(self):
        for text in TEXT.values():
            self.assertIn("2026-12-30 UTC", text)


class Globe(unittest.TestCase):
    ORIGINAL = (SRC / "assets" / "profile-globe-gold.svg").read_text(encoding="utf-8")

    def test_assets_derive_from_the_original(self):
        moving, still = derive_globe.derive(self.ORIGINAL)
        self.assertEqual(FILES["assets/profile-globe-detail.svg"].decode(), moving)
        self.assertEqual(FILES["assets/profile-globe-detail-static.svg"].decode(), still)
        body = moving[moving.index("</style>") + 8:-7]
        self.assertGreater(len(body), 70_000)
        self.assertIn(body, self.ORIGINAL)
        self.assertEqual(still[still.index("</style>") + 8:-7], body)
        self.assertNotRegex(still, r"animation|@keyframes|<animate|<script|https?://(?!www\.w3\.org)")

    def test_page_ships_still(self):
        for html in PAGES.values():
            img = re.search(r'<img src="/assets/portfolio-globe-poster.svg[^"]*"[^>]+>', html)[0]
            self.assertIn('width="620" height="620"', img)
            self.assertIn('alt="', img)
            self.assertIn('<section class="ig-visual">', html)
            self.assertEqual(html.count('class="ig-location" aria-pressed='), 6)
            self.assertEqual(len(re.findall(r'class="ig-location" aria-pressed="[^"]+" disabled', html)), 6)
            self.assertIn('<section class="ig-detail">', html)
            self.assertRegex(html, r'<div id="portfolio-globe" class="inal-globe" data-locale="[^"]+" aria-label="[^"]+">')
            self.assertNotRegex(html, r'src="/assets/profile-globe-detail')
            for name in ("globe-vendor.js", "globe-atlas.js", "inal-globe.js", "portfolio-globe.js"):
                self.assertRegex(html, r'<script src="/assets/' + re.escape(name) + r'\?v=[0-9a-f]{8}" defer>')
        poster = FILES["assets/portfolio-globe-poster.svg"].decode()
        self.assertIn('INAL Interactive Globe, original initial İzmir projection', poster)
        self.assertNotRegex(poster, r"<script|<animate|@keyframes|https?://(?!www\.w3\.org)")
    
    def test_exact_city_labelled_original_and_motion(self):
        expected = {
            "inal-globe.js": "40bb09f78f0854b01fe7ac8a13ef110803eef097cc3ab54c6a09a339ff78db31",
            "inal-globe.css": "92b73dc80734a6874e5245e23bcdc40fc68a0c0fcaa6a2ba52deccbacbaeaf42",
            "globe-vendor.js": "d90ef17b71c20c046d9b09b253475ebc969581dcdf282675367a66737974caba",
            "globe-atlas.js": "57aaf00bd96efac605fbf802ec93a0de9601a66ceb481329e8b94c652acbbf7f",
        }
        for name, digest in expected.items():
            self.assertEqual(hashlib.sha256(FILES["assets/" + name]).hexdigest(), digest)
        source = FILES["assets/inal-globe.js"].decode()
        for city in ("İzmir", "İstanbul", "Seoul", "London", "Paris", "Singapore"):
            self.assertIn(f"name:'{city}'", source)
        self.assertIn("prefers-reduced-motion: reduce", source)
        self.assertIn("rotating=opts.autoRotate!==false && !reduced", source)
        adapter = FILES["assets/portfolio-globe.js"].decode()
        self.assertIn("window.INALGlobe.defaultLocations.map", adapter)
        self.assertIn("initialLocation:'izmir'", adapter)
        self.assertIn("c[2]", adapter)
        self.assertIn("Natural Earth", FILES["assets/LICENSE-world-atlas.txt"].decode())


class Contrast(unittest.TestCase):
    def test_palette_reaches_aa(self):
        css = FILES["assets/site.css"].decode()
        light, dark = (dict(re.findall(r"--([\w-]+): (#[0-9A-F]{6})", block)) for block in (css[:css.index("@media")], css[css.index("@media"):css.index(":lang")]))

        def lum(c):
            v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
            return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
        for c in (light, dark):
            pairs = [(f, b) for f in ("text", "text-2", "muted", "accent") for b in ("canvas", "surface")] + [("ok", "ok-bg"), ("proto", "proto-bg")]
            for f, b in pairs:
                hi, lo = sorted((lum(c[f]), lum(c[b])), reverse=True)
                self.assertGreaterEqual((hi + .05) / (lo + .05), 4.5, (f, b))


if __name__ == "__main__":
    unittest.main()

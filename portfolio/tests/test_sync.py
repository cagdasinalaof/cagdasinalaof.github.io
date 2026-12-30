import http.server
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from tests.fake_github import OWNER, README, SEVEN, GitHub, readme_answer, repo

import build
import sync_public as sync
from common import SNAPSHOT, Rejected, load_json

NOW = "2026-12-31T06:00:00Z"
PAPER = ("- **[A New Paper & Its Title](https://doi.org/10.2139/ssrn.7300001)** — a short description. "
         "DOI: 10.2139/ssrn.7300001. *SSRN working paper, 2027.*\n")
LAST = "- **[The Organizational"


def with_paper(line=PAPER, count="Four"):
    return README.replace("<strong>Three SSRN", f"<strong>{count} SSRN").replace(LAST, line + LAST)


class Case(unittest.TestCase):
    """Each test works on its own copy of the snapshot and the staged site."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.snapshot, self.stage = Path(tmp.name) / "snapshot.json", Path(tmp.name) / "site"
        self.snapshot.write_bytes((Path(__file__).parent / "fixtures/initial_snapshot.json").read_bytes())
        # Start from a state that already matches the fake API, so each test shows one change.
        code, _ = self.run_sync(GitHub(), apply=True, ack=True)
        self.assertEqual(code, 3)
        self.before = self.state()

    def state(self):
        files = {str(p): p.read_bytes() for p in self.stage.rglob("*") if p.is_file()}
        return self.snapshot.read_bytes(), files

    def run_sync(self, get, **options):
        return sync.run(get, pause=0, snapshot=self.snapshot, stage=self.stage, now=NOW, **options)

    def page(self, path="index.html"):
        return (self.stage / path).read_text(encoding="utf-8")

    def assertRejected(self, get, text=""):
        code, report = self.run_sync(get, apply=True)
        self.assertEqual((code, report["status"], report["applied"]), (2, "rejected", False), report)
        self.assertIn(text, report["reason"])
        self.assertEqual(self.state(), self.before, "last-known-good state changed")


class Snapshots(Case):
    def test_no_change_writes_nothing(self):
        code, report = self.run_sync(GitHub(), apply=True)
        self.assertEqual((code, report["changed"], report["applied"]), (0, False, False))
        self.assertEqual(self.state(), self.before)

    def test_dry_run_reports_and_writes_nothing(self):
        code, report = self.run_sync(GitHub(SEVEN + [repo(9, "new-tool")]))
        self.assertEqual((code, report["applied"]), (3, False))
        self.assertEqual(report["repositories"]["added"], ["new-tool"])
        self.assertEqual(self.state(), self.before)

    def test_reads_everything_twice(self):
        get = GitHub()
        self.run_sync(get)
        self.assertEqual(len(get.calls), 6)
        self.assertEqual(get.calls[:3], get.calls[3:])

    def test_addition_is_escaped_labelled_and_in_every_locale(self):
        text = "Fast <script>alert(1)</script> & \"quoted\" tool"
        code, report = self.run_sync(GitHub(SEVEN + [repo(9, "new-tool", "Go", text)]), apply=True)
        self.assertEqual((code, report["applied"]), (3, True))
        for path, label in (("index.html", "English text from GitHub"), ("tr/index.html", "çevrilmedi"),
                            ("zh-hans/index.html", "未翻译"), ("es/index.html", "sin traducir"), ("ko/index.html", "번역 안 됨")):
            html = self.page(path)
            self.assertIn('href="https://github.com/cagdasinalaof/new-tool"', html)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;quoted&quot;", html)
            self.assertNotIn("<script>alert", html)
            self.assertIn(label, html)
        self.assertTrue(any("new-tool" in note for note in report["editorial_review"]))

    def test_removal_drops_row_card_and_structured_data(self):
        repos = [r for r in SEVEN if r["name"] != "local-release-check"]
        code, report = self.run_sync(GitHub(repos), apply=True)
        self.assertEqual((code, report["repositories"]["removed"]), (3, ["local-release-check"]))
        html = self.page()
        self.assertNotIn("github.com/cagdasinalaof/local-release-check", html)
        self.assertIn("Defensive Source Audit", html)

    def test_removal_seen_in_one_read_only_is_rejected(self):
        def vanish(gh, n, url):
            if n == 4:
                gh.repos.pop()
        get = GitHub()
        get.on_call = vanish
        self.assertRejected(get, "disagree")

    def test_metadata_change_and_archived_flag(self):
        repos = [dict(r, archived=True) if r["name"] == "first" else r for r in SEVEN]
        code, report = self.run_sync(GitHub(repos), apply=True)
        self.assertEqual((code, report["repositories"]["modified"]), (3, {"first": ["archived"]}))
        self.assertIn("Archived", self.page())

    def test_rename_withholds_curated_text(self):
        repos = [repo(1513596949, "renamed-audit", "Python", "raw") if r["id"] == 1513596949 else r for r in SEVEN]
        readme = README.replace("cagdasinalaof/defensive-source-audit", "cagdasinalaof/renamed-audit")
        code, report = self.run_sync(GitHub(repos, readme), apply=True)
        self.assertEqual(code, 3)
        self.assertTrue(any("renamed" in note for note in report["editorial_review"]))
        self.assertNotIn("releases/tag/v0.4.1", self.page())
        self.assertIn("/renamed-audit", self.page())

    def test_same_name_with_another_id_is_not_the_curated_project(self):
        repos = [repo(77, "depth-of-field", "Rust", "another") if r["name"] == "depth-of-field" else r for r in SEVEN]
        self.run_sync(GitHub(repos), apply=True)
        self.assertNotIn("Jack Herrington", self.page())
        self.assertNotIn("adapted from an", self.page())

    def test_three_pages(self):
        code, report = self.run_sync(GitHub(SEVEN + [repo(1000 + i, f"r{i}") for i in range(243)]), apply=True)
        self.assertEqual((code, len(report["repositories"]["added"])), (3, 243))

    def test_private_and_unneeded_fields_are_never_stored(self):
        text = self.snapshot.read_text(encoding="utf-8") + "".join(b.decode("utf-8", "ignore") for b in self.state()[1].values())
        for word in ("private@example.org", "evil.example", "Hidden", "avatar"):
            self.assertNotIn(word, text)
        self.assertEqual(set(json.loads(self.snapshot.read_text(encoding="utf-8"))["repos"][0]),
                         {"id", "name", "description", "language", "archived", "fork", "updated_at"})

    def test_addresses_and_credentials_are_withheld(self):
        for text in ("Mail me: someone@example.org", "token ghp_" + "a" * 36, "password: hunter2", "me [at] example [dot] org"):
            with self.subTest(text):
                code, report = self.run_sync(GitHub(SEVEN + [repo(9, "leaky", None, text)]))
                self.assertEqual(code, 3)
                self.assertTrue(any("withheld" in note for note in report["editorial_review"]))
        self.run_sync(GitHub(SEVEN + [repo(9, "leaky", None, "Mail me: someone@example.org")]), apply=True)
        self.assertNotIn("someone@", self.page())

    def test_failed_build_keeps_everything(self):
        with mock.patch.object(build, "check_site", side_effect=Rejected("broken page")):
            self.assertRejected(GitHub(SEVEN + [repo(9, "x")]), "broken page")

    def test_failed_swap_keeps_the_old_stage(self):
        real, state = os.replace, {"hit": False}

        def fail_once(a, b):
            if Path(b) == self.stage and ".new." in str(a) and not state["hit"]:
                state["hit"] = True
                raise OSError("disk problem")
            return real(a, b)
        with mock.patch("os.replace", fail_once):
            self.assertRejected(GitHub(SEVEN + [repo(9, "x")]), "disk problem")
        self.assertEqual([p.name for p in self.stage.parent.iterdir() if p.name.startswith(".")], [])


class Rejections(Case):
    def test_repository_fields(self):
        first = SEVEN[0]
        faults = {
            "private": {"private": True}, "private unknown": {"private": None}, "internal": {"visibility": "internal"},
            "visibility missing": {"visibility": None}, "other owner": {"owner": {"login": "someone", "id": OWNER}},
            "other owner id": {"owner": {"login": "cagdasinalaof", "id": 1}}, "full name": {"full_name": "someone/x"},
            "path in name": {"name": "../x", "full_name": "cagdasinalaof/../x"},
            "markup in name": {"name": "<b>", "full_name": "cagdasinalaof/<b>"}, "dots": {"name": "..", "full_name": "cagdasinalaof/.."},
            "language": {"language": "<img>"}, "boolean id": {"id": True}, "text id": {"id": "1"}, "archived": {"archived": "no"},
            "date": {"updated_at": "yesterday"}, "bidi override": {"description": "safe \u202etxt.exe"},
            "zero width": {"description": "a\u200bb"}, "control": {"description": "a\x00b"},
            "surrogate": {"description": "\ud800"}, "tag character": {"description": "x\U000e0041"},
            "long": {"description": "x" * 1001}, "number": {"description": 5},
        }
        for name, change in faults.items():
            with self.subTest(name):
                self.assertRejected(GitHub([{**first, **change}, *SEVEN[1:]]))
        with self.subTest("description missing"):
            self.assertRejected(GitHub([{k: v for k, v in first.items() if k != "description"}, *SEVEN[1:]]))

    def test_duplicates(self):
        message = "duplicate repository id or name"
        self.assertRejected(GitHub(SEVEN + [repo(SEVEN[0]["id"], "other")]), message)
        self.assertRejected(GitHub(SEVEN + [repo(5, "FIRST")]), message)

    def test_profile(self):
        for change in ({"login": "someone"}, {"login": "Cagdasinalaof"}, {"type": "Organization"}, {"id": None},
                       {"public_repos": 8}, {"public_repos": 6}, {"public_repos": True}, {"bio": "x\u2066y"}):
            with self.subTest(change):
                get = GitHub()
                get.profile.update(change)
                self.assertRejected(get)

    def test_empty_listing(self):
        self.assertRejected(GitHub([]), "incomplete")

    def test_json_faults(self):
        page = sync.repos_url(1)
        for raw in (b"", b"{", b"\xff\xfe", b"{}", b"null", b'[{"id": NaN}]', b'[{"id":1,"id":2}]', b"[" * 100_000, b"<html>"):
            with self.subTest(raw[:20]):
                get = GitHub()
                get.raw[page] = raw
                self.assertRejected(get)

    def test_ambiguous_json_around_valid_records(self):
        good = json.dumps(SEVEN)
        for name, raw in {"repeated key": good.replace('"private": false', '"private": true, "private": false', 1),
                          "not a number": good.replace('"private": false', '"size": NaN, "private": false', 1)}.items():
            with self.subTest(name):
                get = GitHub()
                get.raw[sync.repos_url(1)] = raw.encode()
                self.assertRejected(get, "JSON")

    def test_pagination(self):
        many = SEVEN + [repo(1000 + i, f"r{i}") for i in range(100)]
        api = "https://api.github.com"
        for name, target in {
            "other host": "https://evil.example/users/cagdasinalaof/repos?per_page=100&page=2",
            "look-alike host": "https://api.github.com.evil.example/users/cagdasinalaof/repos?per_page=100&page=2",
            "credentials in host": "https://api.github.com@evil.example/users/cagdasinalaof/repos?per_page=100&page=2",
            "plain http": "http://api.github.com/users/cagdasinalaof/repos?per_page=100&page=2",
            "other account": f"{api}/users/someone/repos?per_page=100&page=2", "other id": f"{api}/user/1/repos?per_page=100&page=2",
            "private listing": f"{api}/user/repos?per_page=100&page=2", "traversal": f"{api}/users/cagdasinalaof/../x/repos?per_page=100&page=2",
            "skipped page": f"{api}/users/cagdasinalaof/repos?per_page=100&page=3", "loop": f"{api}/users/cagdasinalaof/repos?per_page=100&page=1",
            "extra query": f"{api}/users/cagdasinalaof/repos?per_page=100&page=2&visibility=all",
            "page size": f"{api}/users/cagdasinalaof/repos?per_page=30&page=2",
        }.items():
            with self.subTest(name):
                get = GitHub(many)
                get.link = lambda page, t=target: f'<{t}>; rel="next"' if page == 1 else ""
                self.assertRejected(get, "pagination")
        for header in ("garbage", '<x>; rel="next", <y>; rel="next"', '<x>; rel=next'):
            with self.subTest(header):
                get = GitHub(many)
                get.link = lambda page, h=header: h
                self.assertRejected(get, "pagination")

    def test_partial_listings(self):
        many = SEVEN + [repo(1000 + i, f"r{i}") for i in range(100)]
        with self.subTest("next link lost"):
            get = GitHub(many)
            get.link = lambda page: ""
            self.assertRejected(get, "incomplete")
        with self.subTest("short page"):
            get = GitHub()
            get.link = lambda page: f'<{sync.repos_url(page + 1)}>; rel="next"'
            self.assertRejected(get, "short page")
        with self.subTest("too many pages"):
            self.assertRejected(GitHub([repo(i + 1, f"r{i}") for i in range(1001)]), "more than 10 pages")

    def test_api_failure_at_every_call(self):
        for number in range(1, 7):
            with self.subTest(number):
                def fail(gh, n, url, at=number):
                    if n == at:
                        raise Rejected("request failed: 503")
                get = GitHub()
                get.on_call = fail
                self.assertRejected(get, "503")

    def test_damaged_snapshot_is_not_overwritten(self):
        for data in (b"{}", b"", b'{"schema": 2}'):
            with self.subTest(data):
                self.snapshot.write_bytes(data)
                code, _ = self.run_sync(GitHub(), apply=True)
                self.assertEqual((code, self.snapshot.read_bytes()), (2, data))


class Readme(Case):
    def readme(self, text, repos=None, **options):
        return self.run_sync(GitHub(repos, text), apply=True, **options)

    def assertUncertain(self, text, repos=None):
        old = load_json(self.snapshot)["readme"]
        code, report = self.readme(text, repos)
        self.assertEqual((code, report["readme"]["status"]), (3, "uncertain"), report)
        new = load_json(self.snapshot)["readme"]
        self.assertEqual((new["publications"], new["flagship"]), (old["publications"], old["flagship"]))
        self.assertTrue(any("not applied" in note for note in report["editorial_review"]))
        self.assertEqual(self.page().count("SSRN working paper, 2026"), 3)

    def test_fixture_matches_the_shipped_snapshot(self):
        facts, shipped = sync.parse_readme(README, {r["name"] for r in SEVEN}), load_json(Path(__file__).parent / "fixtures/initial_snapshot.json")["readme"]
        self.assertEqual((facts["publications"], facts["flagship"]), (shipped["publications"], shipped["flagship"]))

    def test_new_paper_appears_escaped_with_a_fallback_label(self):
        code, report = self.readme(with_paper())
        self.assertEqual((code, report["readme"]["papers_added"]), (3, [7300001]))
        for path, label in (("index.html", "No curated summary yet"), ("tr/index.html", "Hazırlanmış özeti henüz yok"),
                            ("zh-hans/index.html", "尚无专门编写的摘要"), ("es/index.html", "Aún sin resumen propio"),
                            ("ko/index.html", "따로 작성한 요약은 아직 없습니다")):
            self.assertIn('href="https://doi.org/10.2139/ssrn.7300001">A New Paper &amp; Its Title</a>', self.page(path))
            self.assertIn(label, self.page(path))
        self.assertNotIn("a short description", self.page())

    def test_removed_paper_disappears(self):
        lines = [x for x in README.replace("<strong>Three", "<strong>Two").split("\n") if "ssrn.7200358" not in x]
        code, report = self.readme("\n".join(lines))
        self.assertEqual((code, report["readme"]["papers_removed"]), (3, [7200358]))
        self.assertNotIn("Defending the Well", self.page("ko/index.html"))

    def test_flagship_entry_added_and_removed(self):
        entry = "### [New Tool](https://github.com/cagdasinalaof/new-tool)\n**Prototype · Go** — text.\n\n### [Defensive"
        repos = SEVEN + [repo(9, "new-tool", "Go", "Raw text")]
        code, _ = self.readme(README.replace("### [Defensive", entry, 1), repos)
        self.assertEqual(code, 3)
        self.assertIn("No curated summary yet", self.page())
        self.assertIn(">New Tool<", self.page())
        self.readme(README, repos)
        self.assertNotIn(">New Tool<", self.page())
        self.assertIn("Bibliographic Verification Lab", self.page())

    def test_injected_paper_lines(self):
        def line(title="Title of a paper", url="https://doi.org/10.2139/ssrn.7300001", tail="text. DOI: 10.2139/ssrn.7300001."):
            return f"- **[{title}]({url})** — {tail} *SSRN working paper, 2027.*\n"
        for name, bad in {
            "script": line("<script>alert(1)</script>"), "entity": line("&lt;script&gt;"), "nested link": line("[x](https://evil.example)"),
            "address": line("Write to me@example.org"), "bidi": line("Safe \u202e title"), "link in title": line("See https://evil.example"),
            "other host": line(url="https://evil.example/10.2139/ssrn.7300001"), "look-alike": line(url="https://doi.org.evil.example/10.2139/ssrn.7300001"),
            "javascript": line(url="javascript:alert(1)"), "other DOI": line(url="https://doi.org/10.1000/xyz"),
            "query": line(url="https://ssrn.com/abstract=7300001&x=1"), "mismatch": line(tail="text. DOI: 10.2139/ssrn.7300002."),
            "html in text": line(tail='<img src=x onerror=alert(1)> DOI: 10.2139/ssrn.7300001.'), "raw html": "<img src=x>\n", "prose": "Unexpected text.\n",
        }.items():
            with self.subTest(name):
                self.assertUncertain(with_paper(bad))
                self.assertNotIn("evil.example", self.page())

    def test_malformed_or_partial_readme(self):
        cut = README.index("## Experience")
        for name, text in {
            "count does not match": with_paper(count="Three"), "duplicate paper": with_paper(README[README.index("- **[Defending"):].split("\n")[0] + "\n"),
            "truncated": README[:cut], "unclosed block": README.replace("journal peer review.\n\n</details>", "journal peer review.\n"),
            "unknown section": README + "\n## Private notes\nSecret.\n", "unknown subsection": README + "\n### Extra\n", "new title": "# Hello\n" + README,
            "repeated section": README + "\n## Connect\n", "missing section": README.replace("## Connect", "Connect"),
            "comment": README + "\n<!--\n## Hidden\n", "fence": README + "\n```\n", "underlined heading": README + "\nHidden\n---\n",
            "html heading": README + "\n<h2>Hidden</h2>\n", "flagship elsewhere": README.replace("(https://github.com/cagdasinalaof/depth-of-field)\n", "(https://github.com/other/depth-of-field)\n"),
            "flagship not public": README.replace("### [Depth of Field](https://github.com/cagdasinalaof/depth-of-field)", "### [Depth of Field](https://github.com/cagdasinalaof/secret-repo)"),
            "flagship without status": README.replace("**Photography visualiser", "Photography visualiser"), "empty": "", "overlong line": README + "x" * 20_001,
        }.items():
            with self.subTest(name):
                self.assertUncertain(text)
                if name == "unknown section":
                    with self.assertRaisesRegex(sync.Uncertain, "unknown or repeated heading"):
                        sync.parse_readme(text, {r["name"] for r in SEVEN})
                self.assertNotIn("Secret", self.page())
                self.assertNotIn("Hidden", self.page())

    def test_uncertain_readme_does_not_block_repository_updates(self):
        self.assertUncertain(README + "\n## New heading\n", SEVEN + [repo(9, "new-tool")])
        self.assertIn("/new-tool", self.page())

    def test_other_text_changes_are_flagged_and_never_published(self):
        before = self.page()
        code, report = self.readme(README.replace("## Connect\n", "## Connect\nUnique new sentence.\n"))
        self.assertEqual((code, report["readme"]["sections_changed"]), (3, ["Connect"]))
        self.assertTrue(any("--ack" in note for note in report["editorial_review"]))
        self.assertEqual(self.page(), before)
        _, again = self.readme(README.replace("## Connect\n", "## Connect\nUnique new sentence.\n"), ack=True)
        self.assertEqual(again["editorial_review"], [])

    def test_unauthentic_readme_rejects_the_whole_read(self):
        for change in ({"sha": "0" * 40}, {"size": 3}, {"encoding": "none"}, {"path": "docs/README.md"}, {"type": "symlink"},
                       {"content": "%%%"}, {"content": None}):
            with self.subTest(change):
                get = GitHub()
                get.readme.update(change)
                self.assertRejected(get, "README")
        get = GitHub()
        get.on_call = lambda gh, n, url: gh.__setattr__("readme", readme_answer(README + "x")) if n == 6 else None
        self.assertRejected(get, "disagree")


class Transport(unittest.TestCase):
    """The real urllib code path against a server on this machine."""

    def setUp(self):
        case = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                case.seen.append(dict(self.headers))
                status, headers, body = case.answer
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass
        self.seen, self.answer = [], (200, {"Content-Type": "application/json; charset=utf-8", "Link": "abc"}, b"{}")
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}/profile"
        for patch in (mock.patch.object(sync, "PROFILE_URL", self.url),
                      mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1", "GITHUB_TOKEN": "ghp_secret", "GH_TOKEN": "ghp_secret"})):
            patch.start()
            self.addCleanup(patch.stop)

    def test_success_sends_no_credentials(self):
        self.assertEqual(sync.http_get(self.url, 10), (b"{}", "abc"))
        self.assertNotIn("Authorization", self.seen[0])
        self.assertNotIn("ghp_secret", str(self.seen))

    def test_faults(self):
        js = {"Content-Type": "application/json"}
        for name, answer in {
            "redirect": (302, {**js, "Location": "https://evil.example/"}, b""), "limited": (403, js, b"{}"), "missing": (404, js, b"{}"),
            "server": (500, js, b"{}"), "no content": (204, js, b""), "html": (200, {"Content-Type": "text/html"}, b"{}"),
            "too large": (200, js, b"x" * 11), "cut short": (200, {**js, "Content-Length": "9"}, b"{}"),
        }.items():
            with self.subTest(name):
                self.answer = answer
                with self.assertRaises(Rejected):
                    sync.http_get(self.url, 10)

    def test_redirect_is_not_followed(self):
        self.answer = (302, {"Location": "/elsewhere"}, b"")
        with self.assertRaises(Rejected):
            sync.http_get(self.url, 10)
        self.assertEqual(len(self.seen), 1)

    def test_only_fixed_addresses(self):
        for url in ("https://api.github.com/user", "https://api.github.com/users/someone", "https://evil.example/",
                    "file:///etc/passwd", sync.repos_url(11), sync.repos_url(0)):
            with self.subTest(url), self.assertRaises(Rejected):
                sync.http_get(url, 10)
        self.assertEqual(self.seen, [])


if __name__ == "__main__":
    unittest.main()

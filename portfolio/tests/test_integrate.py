import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.fake_github import FIXTURES, SEVEN, GitHub, repo

import integrate
import run_local
import sync_public
from common import HERE, SNAPSHOT, STAGE, Rejected

ROBOTS = (FIXTURES / "robots.txt").read_bytes()
LINE = b"Sitemap: https://cagdasinalaof.github.io/sitemap.xml\n"


class Checkout(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve() / "root"
        for rel in (*integrate.MUST_EXIST, ".nojekyll", "README.md", ".git/config", "unrelated/page.html"):
            self.write(rel, f"existing {rel}".encode())
        self.write("robots.txt", ROBOTS)

    def write(self, rel, data):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def hashes(self):
        return {p.relative_to(self.repo).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in self.repo.rglob("*") if p.is_file()}

    def test_dry_run_writes_nothing(self):
        before = self.hashes()
        plan = integrate.integrate(self.repo, robots=True)
        self.assertEqual(plan["replace"], ["index.html", "robots.txt"])
        self.assertEqual(self.hashes(), before)

    def test_discovery_files_survive_byte_for_byte(self):
        before = self.hashes()
        integrate.integrate(self.repo, apply=True)
        after = self.hashes()
        self.assertEqual({k for k in before if after[k] != before[k]}, {"index.html"})
        for rel in STAGE.rglob("*"):
            if rel.is_file():
                self.assertEqual((self.repo / rel.relative_to(STAGE)).read_bytes(), rel.read_bytes())
        self.assertFalse(any((self.repo / name).exists() for name in ("local-release-check", "depth-of-field", "bibliographic-verification-lab", ".github")))

    def test_second_run_changes_nothing(self):
        integrate.integrate(self.repo, apply=True, robots=True)
        plan = integrate.integrate(self.repo, apply=True, robots=True)
        self.assertEqual((plan["create"], plan["replace"], plan["keep"]), ([], [], []))

    def test_robots_gains_exactly_one_line(self):
        integrate.integrate(self.repo, apply=True, robots=True)
        self.assertEqual((self.repo / "robots.txt").read_bytes(), ROBOTS + LINE)
        for line in (b"local-release-check/sitemap.xml", b"bibliographic-verification-lab/sitemap.xml", b"Agentmap:"):
            self.assertIn(line, ROBOTS)

    def test_robots_edge_cases(self):
        self.assertEqual(integrate.merge_robots(b"User-agent: *"), b"User-agent: *\n" + LINE)
        self.assertEqual(integrate.merge_robots(b"A: b\r\n"), b"A: b\r\n" + LINE.replace(b"\n", b"\r\n"))
        self.assertEqual(integrate.merge_robots(b""), LINE)
        self.assertEqual(integrate.merge_robots(LINE.upper()), LINE.upper())

    def test_supplied_art_is_kept(self):
        self.write("assets/profile-globe-detail.svg", b"<svg/>")
        plan = integrate.integrate(self.repo, apply=True)
        self.assertEqual(plan["keep"], ["assets/profile-globe-detail.svg"])
        self.assertEqual((self.repo / "assets/profile-globe-detail.svg").read_bytes(), b"<svg/>")

    def test_wrong_folder(self):
        (self.repo / ".well-known/ard.json").unlink()
        with self.assertRaisesRegex(Rejected, "ard.json"):
            integrate.integrate(self.repo, apply=True)

    def test_stage_inside_the_repository(self):
        with self.assertRaisesRegex(Rejected, "outside"):
            integrate.integrate(self.repo, self.repo / "site")

    def test_links_are_not_followed(self):
        outside = self.repo.parent / "outside"
        outside.mkdir()
        try:
            (self.repo / "tr").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("this account may not create links")
        with self.assertRaisesRegex(Rejected, "link"):
            integrate.integrate(self.repo, apply=True)
        self.assertEqual(list(outside.iterdir()), [])

    def test_local_runner(self):
        tmp = self.repo.parent
        snapshot, stage = tmp / "snapshot.json", tmp / "site"
        snapshot.write_bytes((Path(__file__).parent / "fixtures/initial_snapshot.json").read_bytes())
        real = sync_public.run
        for get, code in ((GitHub(SEVEN + [repo(9, "new-tool")]), 3), (GitHub(SEVEN + [repo(9, "new-tool", private=True)]), 2)):
            before = self.hashes()
            with mock.patch.object(sync_public, "run", lambda apply: real(get, apply=apply, pause=0, snapshot=snapshot, stage=stage)), \
                    mock.patch.object(integrate, "STAGE", stage), mock.patch("builtins.print"):
                self.assertEqual(run_local.main(["--repo", str(self.repo)]), code)
                self.assertEqual(self.hashes(), before)
                real_integrate = integrate.integrate
                with mock.patch.object(integrate, "integrate", lambda r, s, **k: real_integrate(r, stage, **k)):
                    self.assertEqual(run_local.main(["--repo", str(self.repo), "--apply"]), code)
            self.assertEqual("/new-tool" in (self.repo / "index.html").read_text(encoding="utf-8"), True)

    def test_package_holds_no_active_or_protected_file(self):
        root = HERE.parent
        names = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
        self.assertFalse([n for n in names if ".github" in n or Path(n).name in ("README.md", "llms.txt", "SKILL.md", "ard.json")])
        self.assertEqual([n for n in names if n.endswith("robots.txt")], ["portfolio/tests/fixtures/robots.txt"])


if __name__ == "__main__":
    unittest.main()

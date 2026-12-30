"""An in-memory stand-in for the public GitHub API. No test uses the network."""
import base64
import copy
import hashlib
import json
from pathlib import Path

import tests  # noqa: F401  (adds the toolkit to sys.path)
import sync_public as sync
from common import ACCOUNT

FIXTURES = Path(__file__).parent / "fixtures"
README = (FIXTURES / "profile_readme.md").read_text(encoding="utf-8")
OWNER = 4242


def repo(i, name, language=None, description=None, **extra):
    return {"id": i, "name": name, "full_name": f"{ACCOUNT}/{name}", "private": False, "visibility": "public",
            "owner": {"login": ACCOUNT, "id": OWNER}, "description": description, "language": language,
            "archived": False, "fork": False, "updated_at": "2026-12-29T10:00:00Z",
            # Real answers carry many more fields. These must never be stored.
            "homepage": "https://evil.example/", "clone_url": "https://evil.example/x.git", **extra}


SEVEN = [
    repo(1511882278, "bibliographic-verification-lab", "Python", "BVL raw description"),
    repo(1513516913, "cagdasinalaof"),
    repo(1517457862, "cagdasinalaof.github.io", "HTML"),
    repo(1513596949, "defensive-source-audit", "Python", "DSA raw description"),
    repo(1474259729, "depth-of-field", "TypeScript", "DoF raw description"),
    repo(1388820795, "first"),
    repo(1517266400, "local-release-check", "Python", "LRC raw description"),
]


def readme_answer(text, **extra):
    data = text.encode("utf-8")
    return {"type": "file", "name": "README.md", "path": "README.md", "encoding": "base64", "size": len(data),
            "sha": hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(),
            "content": base64.encodebytes(data).decode(), **extra}


class GitHub:
    """Callable like sync.http_get. Attributes may be changed to describe a fault."""

    def __init__(self, repos=None, readme=README):
        self.repos = copy.deepcopy(SEVEN if repos is None else repos)
        self.readme = readme_answer(readme)
        self.profile = {"login": ACCOUNT, "type": "User", "id": OWNER, "name": "Çağdaş İNAL",
                        "bio": "Independent researcher", "public_repos": None, "email": "private@example.org",
                        "location": "Hidden", "company": "Hidden", "blog": "https://evil.example/",
                        "avatar_url": "https://evil.example/a.png"}
        self.link = None       # callable(page) -> Link header
        self.raw = {}          # address -> raw bytes that replace the answer
        self.on_call = None    # callable(self, call number, address)
        self.calls = []

    def __call__(self, url, limit):
        self.calls.append(url)
        if self.on_call:
            self.on_call(self, len(self.calls), url)
        if url in self.raw:
            return self.raw[url], ""
        if url == sync.PROFILE_URL:
            answer = dict(self.profile)
            if answer["public_repos"] is None:
                answer["public_repos"] = len(self.repos)
            return json.dumps(answer).encode(), ""
        if url == sync.README_URL:
            return json.dumps(self.readme).encode(), ""
        page = 1 if url == sync.repos_url(1) else int(url.rsplit("=", 1)[1])
        items = self.repos[(page - 1) * 100:page * 100]
        if self.link:
            header = self.link(page)
        elif page * 100 < len(self.repos):
            base = f"https://api.github.com/user/{OWNER}/repos?per_page=100&page="
            header = f'<{base}{page + 1}>; rel="next", <{base}{(len(self.repos) + 99) // 100}>; rel="last"'
        else:
            header = ""
        return json.dumps(items).encode(), header

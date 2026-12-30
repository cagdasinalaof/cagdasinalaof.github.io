#!/usr/bin/env python3
"""Read public GitHub metadata, validate it, and optionally rebuild the staged site.

    python3 sync_public.py                 dry run: fetch, validate, report. Writes nothing.
    python3 sync_public.py --apply         also save the snapshot and swap in a new ../site
    python3 sync_public.py --apply --ack   as above, and mark the current README as reviewed

Exit codes: 0 no public change, 3 valid change found (or applied), 2 rejected and nothing written.

No token is read or sent. The tool never commits, pushes or publishes. Every rejected input
leaves the last-known-good snapshot and the staged site exactly as they were.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import datetime as dt
import hashlib
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from common import (ACCOUNT, SENSITIVE, SNAPSHOT, STAGE, SRC, Rejected, clean_text, dump_json,
                    load_json, parse_json, write_atomic, write_stage)

from edition_gallery.current_profile import read_profile_books, Unsafe as BooksUncertain
from edition_gallery.catalogue import load_books, validate_editions, CatalogueError

API = "https://api.github.com"
PROFILE_URL = f"{API}/users/{ACCOUNT}"
README_URL = f"{API}/repos/{ACCOUNT}/{ACCOUNT}/readme"
PER_PAGE, MAX_PAGES = 100, 10
PROFILE_LIMIT, PAGE_LIMIT, README_LIMIT = 64 * 1024, 2 * 1024 * 1024, 512 * 1024
TIMEOUT = 20

REPO_NAME = re.compile(r"(?!\.{1,2}$)[A-Za-z0-9._-]{1,100}")
LANGUAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 #+.'()*_/-]{0,59}")
TIMESTAMP = re.compile(r"20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])T([01]\d|2[0-3]):[0-5]\d:[0-5]\dZ")
DATE = re.compile(r"20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])")


def repos_url(page: int) -> str:
    return f"{PROFILE_URL}/repos?per_page={PER_PAGE}" if page == 1 else f"{PROFILE_URL}/repos?per_page={PER_PAGE}&page={page}"


# --- transport --------------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # urllib then raises HTTPError for the 3xx answer


def http_get(url: str, limit: int) -> tuple[bytes, str]:
    """GET one fixed public endpoint. Returns (body, Link header)."""
    if url not in (PROFILE_URL, README_URL) and url not in {repos_url(n) for n in range(1, MAX_PAGES + 1)}:
        raise Rejected(f"address is not on the fixed list: {url}")
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": f"{ACCOUNT}-portfolio-sync"})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.status != 200 or response.geturl() != url:
                raise Rejected(f"unexpected answer {response.status} from {url}")
            if response.headers.get_content_type() != "application/json":
                raise Rejected(f"unexpected content type from {url}")
            body = response.read(limit + 1)
            declared = response.headers.get("Content-Length")
            links = response.headers.get("Link") or ""
    except (OSError, http.client.HTTPException) as error:  # URLError and HTTPError are OSError
        raise Rejected(f"request failed for {url}: {error}") from None
    if len(body) > limit:
        raise Rejected(f"answer from {url} is larger than {limit} bytes")
    if declared is not None and declared != str(len(body)):
        raise Rejected(f"answer from {url} is incomplete")
    return body, links


# --- GitHub answers ---------------------------------------------------------------

def _whole(value: object, what: str) -> int:
    if type(value) is not int or value < 0:  # bool is an int subclass, so compare the type
        raise Rejected(f"{what}: expected a whole number")
    return value


def _flag(value: object, what: str) -> bool:
    if type(value) is not bool:
        raise Rejected(f"{what}: expected true or false")
    return value


def _optional_text(value: object, limit: int, what: str, review: list[str]) -> str | None:
    if value is None or value == "":
        return None
    text = clean_text(value, limit, what)
    if SENSITIVE.search(text):
        review.append(f"{what} withheld: it looks like it contains an address or a credential")
        return None
    return text


def parse_profile(raw: bytes, review: list[str]) -> dict:
    d = parse_json(raw)
    if not isinstance(d, dict) or d.get("login") != ACCOUNT or d.get("type") != "User":
        raise Rejected("profile: unexpected owner")
    return {
        "id": _whole(d.get("id"), "profile id"),
        "name": _optional_text(d.get("name"), 120, "profile name", review),
        "bio": _optional_text(d.get("bio"), 400, "profile bio", review),
        "public_repos": _whole(d.get("public_repos"), "profile public_repos"),
    }


def parse_repo(d: object, owner_id: int, review: list[str]) -> dict:
    if not isinstance(d, dict):
        raise Rejected("repository: expected an object")
    name = d.get("name")
    if not isinstance(name, str) or not REPO_NAME.fullmatch(name):
        raise Rejected("repository: invalid name")
    owner = d.get("owner")
    if (not isinstance(owner, dict) or owner.get("login") != ACCOUNT or owner.get("id") != owner_id
            or d.get("full_name") != f"{ACCOUNT}/{name}"):
        raise Rejected(f"{name}: unexpected owner")
    if d.get("private") is not False or d.get("visibility") != "public":
        raise Rejected(f"{name}: not plainly public")
    language, updated = d.get("language"), d.get("updated_at")
    if language is not None and not (isinstance(language, str) and LANGUAGE.fullmatch(language)):
        raise Rejected(f"{name}: invalid language")
    if not isinstance(updated, str) or not TIMESTAMP.fullmatch(updated):
        raise Rejected(f"{name}: invalid updated_at")
    if "description" not in d:
        raise Rejected(f"{name}: description is missing")
    return {
        "id": _whole(d.get("id"), f"{name} id"),
        "name": name,
        "description": _optional_text(d["description"], 1000, f"{name} description", review),
        "language": language,
        "archived": _flag(d.get("archived"), f"{name} archived"),
        "fork": _flag(d.get("fork"), f"{name} fork"),
        "updated_at": updated,
    }


def has_next(header: str, page: int, owner_id: int) -> bool:
    """Validate the Link header. The next address is rebuilt locally and never followed as given."""
    if not header:
        return False
    rels = {}
    for part in header.split(","):
        m = re.fullmatch(r'<([^<>\s]+)>;\s*rel="(first|prev|next|last)"', part.strip())
        if not m or m[2] in rels:
            raise Rejected("pagination: malformed Link header")
        rels[m[2]] = m[1]
    if "next" not in rels:
        return False
    try:
        u = urlsplit(rels["next"])
        query = sorted(parse_qsl(u.query, keep_blank_values=True, strict_parsing=True))
    except ValueError:
        raise Rejected("pagination: malformed next address") from None
    if (u.scheme, u.netloc) != ("https", "api.github.com") or u.fragment \
            or u.path not in (f"/users/{ACCOUNT}/repos", f"/user/{owner_id}/repos") \
            or query != [("page", str(page + 1)), ("per_page", str(PER_PAGE))]:
        raise Rejected(f"pagination: next address is outside the expected listing: {rels['next']}")
    return True


def parse_readme_file(raw: bytes) -> tuple[str, str]:
    """Return (blob sha, text) after recomputing the Git object id."""
    d = parse_json(raw)
    if not isinstance(d, dict) or (d.get("type"), d.get("path"), d.get("encoding")) != ("file", "README.md", "base64"):
        raise Rejected("README: unexpected answer")
    try:
        data = base64.b64decode(str(d.get("content")).replace("\n", ""), validate=True)
        text = data.decode("utf-8", "strict")
    except (binascii.Error, UnicodeDecodeError):
        raise Rejected("README: unreadable content") from None
    sha = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
    if d.get("size") != len(data) or d.get("sha") != sha:
        raise Rejected("README: size or object id does not match the content")
    return sha, text


def read_once(get, review: list[str]) -> dict:
    """One complete read of the profile, every repository page and the profile README."""
    profile = parse_profile(get(PROFILE_URL, PROFILE_LIMIT)[0], review)
    repos: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        raw, links = get(repos_url(page), PAGE_LIMIT)
        items = parse_json(raw)
        if not isinstance(items, list) or len(items) > PER_PAGE:
            raise Rejected(f"repositories page {page}: expected a list of at most {PER_PAGE}")
        repos += [parse_repo(item, profile["id"], review) for item in items]
        if not has_next(links, page, profile["id"]):
            break
        if len(items) != PER_PAGE:
            raise Rejected(f"repositories page {page}: short page with more to follow")
    else:
        raise Rejected(f"more than {MAX_PAGES} pages")
    if not repos or len(repos) != profile["public_repos"]:
        raise Rejected(f"incomplete listing: {len(repos)} received, profile states {profile['public_repos']}")
    if len({r["id"] for r in repos}) != len(repos) or len({r["name"].lower() for r in repos}) != len(repos):
        raise Rejected("duplicate repository id or name")
    sha, text = parse_readme_file(get(README_URL, README_LIMIT)[0])
    repos.sort(key=lambda r: r["name"].lower())
    return {"profile": {k: profile[k] for k in ("id", "name", "bio")}, "repos": repos, "sha": sha, "text": text}


def fetch_stable(get, pause: float = 5.0) -> tuple[dict, list[str]]:
    """Two complete, consecutive reads must agree before anything counts as added or removed."""
    review: list[str] = []
    first = read_once(get, review)
    if pause:
        time.sleep(pause)
    second = read_once(get, [])
    if first != second:
        raise Rejected("two consecutive reads disagree; try again later")
    return second, review


# --- profile README grammar -----------------------------------------------------------

class Uncertain(Exception):
    """The README is authentic but does not match the fixed grammar. Keep the previous facts."""


SECTIONS = ("Flagship projects", "Research & publications", "Experience & technical practice",
            "Books & publishing", "Connect")
COUNTS = "Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve".split()
FLAGSHIP_LINE = re.compile(rf"### \[([^\[\]]+)\]\(https://github\.com/{ACCOUNT}/([A-Za-z0-9._-]+)\)")
STATUS_LINE = re.compile(r"\*\*[^*<>\[\]]+\*\* — \S.*")
PAPERS_OPEN = re.compile(r"<summary><strong>(\w+) SSRN working papers?</strong></summary>")
PAPERS_NOTE = "Working papers are identified as such; their availability is not a claim of journal peer review."
PAPER_LINE = re.compile(
    r"- \*\*\[(?P<title>[^\[\]<>*`]+)\]\((?P<url>https://doi\.org/10\.2139/ssrn\.(?P<doi>[1-9]\d{5,8})"
    r"|https://ssrn\.com/abstract=(?P<abstract>[1-9]\d{5,8}))\)\*\* — [^<>\[\]`*]+?"
    r"(?: DOI: 10\.2139/ssrn\.(?P<again>\d+)\.)? \*SSRN working paper, (?P<year>20\d\d)\.\*")


def _title(text: str, what: str) -> str:
    try:
        text = clean_text(text, 300, what)
    except Rejected as error:
        raise Uncertain(str(error)) from None
    if SENSITIVE.search(text) or "://" in text or re.search(r"&#?\w+;", text):
        raise Uncertain(f"{what}: contains an address, a link or an encoded character")
    return text


def split_sections(text: str) -> dict[str, list[str]]:
    lines = re.sub(r"<!--[^\n]*?-->", "", text.replace("\r\n", "\n")).split("\n")
    sections: dict[str, list[str]] = {"": []}
    current = ""
    for line in lines:
        if len(line) > 20_000:
            raise Uncertain("overlong line")
        if "<!--" in line or "-->" in line or re.match(r"\s*(```|~~~)", line) \
                or re.fullmatch(r"\s*(=+|-{2,})\s*", line):
            raise Uncertain("comment, code fence or underlined heading: section limits are ambiguous")
        if current and re.search(r"<h[1-6]\b", line, re.I):
            raise Uncertain("HTML heading inside a section")
        m = re.match(r"\s{0,3}(#{1,6})(?:\s+(.*?))?\s*#*\s*$", line)
        if not m:
            sections[current].append(line)
            continue
        level, name = len(m[1]), m[2] or ""
        if level == 2:
            if name not in SECTIONS or name in sections:
                raise Uncertain(f"unknown or repeated heading: {name[:80]!r}")
            sections[name] = []
            current = name
        elif level == 3 and (current == SECTIONS[0] or (current, name) == (SECTIONS[1], "Current research programme")):
            sections[current].append(line)
        else:
            raise Uncertain(f"unknown heading: {name[:80]!r}")
    if set(sections) - {""} != set(SECTIONS):
        raise Uncertain("an expected heading is missing")
    return sections


def parse_flagship(lines: list[str], repo_names: set[str]) -> list[dict]:
    out, text = [], [line for line in lines if line.strip()]
    for i, line in enumerate(text):
        if not line.lstrip().startswith("#"):
            continue
        m = FLAGSHIP_LINE.fullmatch(line)
        if not m or m[2] not in repo_names:
            raise Uncertain("flagship heading is not a link to a listed public repository")
        if i + 1 == len(text) or not STATUS_LINE.fullmatch(text[i + 1]):
            raise Uncertain(f"flagship entry {m[2]} has no status line")
        out.append({"repo": m[2], "title": _title(m[1], "flagship title")})
    if not out or len({e["repo"] for e in out}) != len(out):
        raise Uncertain("no flagship entry, or a repeated one")
    return out


def parse_papers(lines: list[str]) -> list[dict]:
    openings = [(i, m) for i, line in enumerate(lines) if (m := PAPERS_OPEN.search(line))]
    if len(openings) != 1:
        raise Uncertain("expected exactly one SSRN working-paper block")
    start, opening = openings[0]
    if opening[0] != lines[start].strip():
        raise Uncertain("extra content beside the working-paper heading")
    out, closed = [], False
    for line in (raw.strip() for raw in lines[start + 1:]):
        if line == "</details>":
            closed = True
            break
        if not line or line == PAPERS_NOTE:
            continue
        m = PAPER_LINE.fullmatch(line)
        if not m or (m["again"] and m["again"] != m["doi"]):
            raise Uncertain("a line in the working-paper block does not match the grammar")
        out.append({"ssrn": int(m["doi"] or m["abstract"]), "year": int(m["year"]),
                    "title": _title(m["title"], "paper title"), "url": m["url"]})
    stated = COUNTS.index(opening[1]) if opening[1] in COUNTS else -1
    if not closed or stated != len(out) or len({p["ssrn"] for p in out}) != len(out):
        raise Uncertain(f"working-paper block states {opening[1]} and holds {len(out)} valid entries")
    return out


def parse_readme(text: str, repo_names: set[str]) -> dict:
    """Extract titles and allowlisted links only. All other README text stays out of the site."""
    sections = split_sections(text)
    return {
        "flagship": parse_flagship(sections[SECTIONS[0]], repo_names),
        "publications": parse_papers(sections[SECTIONS[1]]),
        "sections": {name: hashlib.sha256("\n".join(sections[name]).encode()).hexdigest()[:16]
                     for name in ("", *SECTIONS)},
    }


# --- snapshot -------------------------------------------------------------------------

def validate_snapshot(s: object) -> None:
    """Check a stored snapshot again before it is rendered, in case it was edited by hand."""
    try:
        if s["schema"] != 1 or not (DATE.fullmatch(s["taken_at"]) or TIMESTAMP.fullmatch(s["taken_at"])):
            raise Rejected("snapshot: unknown schema or date")
        texts = [(s["profile"]["name"], 120), (s["profile"]["bio"], 400)]
        ids, names = set(), set()
        for r in s["repos"]:
            if not REPO_NAME.fullmatch(r["name"]) or type(r["id"]) is not int:
                raise Rejected("snapshot: invalid repository")
            if r["language"] is not None and not LANGUAGE.fullmatch(r["language"]):
                raise Rejected(f"snapshot: invalid language for {r['name']}")
            if r["updated_at"] is not None and not TIMESTAMP.fullmatch(r["updated_at"]):
                raise Rejected(f"snapshot: invalid date for {r['name']}")
            for key in ("archived", "fork"):  # null means "not verified yet", as in the hand-made first snapshot
                if r[key] is not None:
                    _flag(r[key], r["name"])
            texts.append((r["description"], 1000))
            ids.add(r["id"]), names.add(r["name"].lower())
        if not s["repos"] or len(ids) != len(s["repos"]) or len(names) != len(s["repos"]):
            raise Rejected("snapshot: no repositories, or duplicates")
        for p in s["readme"]["publications"]:
            if p["url"] not in (f"https://doi.org/10.2139/ssrn.{p['ssrn']}", f"https://ssrn.com/abstract={p['ssrn']}") \
                    or type(p["ssrn"]) is not int or type(p["year"]) is not int:
                raise Rejected("snapshot: publication link is not on the allowlist")
            texts.append((p["title"], 300))
        for f in s["readme"]["flagship"]:
            if not REPO_NAME.fullmatch(f["repo"]):
                raise Rejected("snapshot: invalid flagship repository")
            texts.append((f["title"], 300))
        if "books" in s:
            try:
                validate_editions(s["books"])
                identities = {b["id"]: (b["title"], b["isbn"]) for b in load_books()["editions"]}
                if any((b["title"], b["isbn"]) != identities[b["id"]] for b in s["books"]):
                    raise Rejected("snapshot: unverified book identity")
            except (CatalogueError, TypeError, KeyError) as e:
                raise Rejected(f"snapshot: invalid books ({e})") from None
        for value, limit in texts:
            if value is not None and SENSITIVE.search(clean_text(value, limit, "snapshot text")):
                raise Rejected("snapshot: text looks like an address or a credential")
    except (KeyError, TypeError, AttributeError) as error:
        raise Rejected(f"snapshot: missing or malformed field ({error})") from None


def merge(old: dict, seen: dict, now: str, ack: bool = False) -> tuple[dict, dict]:
    """Return (candidate snapshot, report). README facts change only when the grammar matches."""
    names = {r["name"] for r in seen["repos"]}
    prev = old["readme"]
    readme = {k: prev[k] for k in ("publications", "flagship", "sections")}
    status, reason, changed_sections = "unchanged", None, []
    try:
        facts = parse_readme(seen["text"], names)
        changed_sections = [k or "(opening)" for k, v in facts["sections"].items() if v != prev["sections"].get(k)]
        if facts != readme:
            readme, status = facts, "parsed"
    except Uncertain as error:
        status, reason = "uncertain", str(error)
    readme["flagship"] = [f for f in readme["flagship"] if f["repo"] in names]
    readme["sha"] = seen["sha"]
    readme["uncertain"] = status == "uncertain"
    readme["reviewed_sha"] = seen["sha"] if ack and status != "uncertain" else prev["reviewed_sha"]
    new = {"schema": 1, "taken_at": now, "profile": seen["profile"], "repos": seen["repos"], "readme": readme}

    book_before = old.get("books", load_books()["editions"])
    book_status, book_reason = "unchanged", None
    try:
        book_after = read_profile_books(seen["text"], {f.name for f in (SRC / "assets/books").glob("*.webp")})
        if book_after != book_before:
            book_status = "updated"
        new["books"] = book_after
    except (BooksUncertain, CatalogueError, TypeError, KeyError) as error:
        book_status, book_reason = "review_required", str(error)
        book_after = book_before
        if "books" in old:
            new["books"] = book_before

    before, after = {r["id"]: r for r in old["repos"]}, {r["id"]: r for r in new["repos"]}
    papers = [{p["ssrn"] for p in s["readme"]["publications"]} for s in (old, new)]
    report = {
        "repositories": {
            "added": [after[i]["name"] for i in after if i not in before],
            "removed": [before[i]["name"] for i in before if i not in after],
            "modified": {after[i]["name"]: [k for k in after[i] if after[i][k] != before[i][k]]
                         for i in after if i in before and after[i] != before[i]},
        },
        "profile": [k for k in new["profile"] if new["profile"][k] != old["profile"].get(k)],
        "readme": {"status": status, "reason": reason, "sections_changed": changed_sections,
                   "papers_added": sorted(papers[1] - papers[0]), "papers_removed": sorted(papers[0] - papers[1])},
    }
    review = [f"new repository {n}: shown with its English GitHub text until a translation is written"
              for n in report["repositories"]["added"]]
    review += [f"repository {n} is no longer public: its entries leave the site" for n in report["repositories"]["removed"]]
    review += [f"repository {before[i]['name']} was renamed to {after[i]['name']}: its curated text is withheld"
               for i in after if i in before and before[i]["name"] != after[i]["name"]]
    review += [f"new paper SSRN {n}: shown without a localised summary" for n in report["readme"]["papers_added"]]
    if status == "uncertain":
        review.append(f"README not applied: {reason}. The previous README facts stay in place")
    if readme["sha"] != readme["reviewed_sha"]:
        review.append("README has changed since the last editorial review; compare it with the curated text, then use --ack")
    report["books"] = {"status": book_status, "reason": book_reason,
                       "added": sorted({b["id"] for b in book_after} - {b["id"] for b in book_before}),
                       "removed": sorted({b["id"] for b in book_before} - {b["id"] for b in book_after})}
    if book_status == "review_required" and seen["sha"] != prev["sha"]:
        review.append(f"Books table not applied: {book_reason}. Last-known-good editions remain.")
    report["editorial_review"] = review
    report["changed"] = {**new, "taken_at": 0} != {**old, "taken_at": 0}
    return new, report


def run(get=http_get, *, apply: bool = False, ack: bool = False, pause: float = 5.0,
        snapshot: Path = SNAPSHOT, stage: Path = STAGE, now: str | None = None) -> tuple[int, dict]:
    from build import render_site  # build imports this module for validate_snapshot
    try:
        old = load_json(snapshot)
        validate_snapshot(old)
        seen, withheld = fetch_stable(get, pause)
        now = now or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        new, report = merge(old, seen, now, ack)
        report["editorial_review"] += withheld
        report["status"], report["applied"] = "valid", False
        if not report["changed"]:
            return 0, report
        files = render_site(new)  # a candidate that does not build is never saved
        if apply:
            write_stage(files, stage)
            write_atomic(snapshot, dump_json(new))
            report["applied"] = True
        return 3, report
    except (Rejected, OSError) as error:
        return 2, {"status": "rejected", "reason": str(error), "applied": False,
                   "kept": "last-known-good snapshot and staged site"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="save the validated snapshot and rebuild ../site")
    ap.add_argument("--ack", action="store_true", help="with --apply: mark the current README as reviewed")
    args = ap.parse_args(argv)
    if args.ack and not args.apply:
        ap.error("--ack needs --apply")
    code, report = run(apply=args.apply, ack=args.ack)
    print(json.dumps(report, indent=2))  # ASCII, so any console can show it
    return code


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Copy the staged site into a local checkout of the root repository.

    python3 integrate.py --repo PATH                    dry run: list what would change
    python3 integrate.py --repo PATH --apply            write the site files
    python3 integrate.py --repo PATH --apply --robots   also add the root sitemap line to robots.txt

The tool runs no Git command. It stops if the folder does not look like the root repository.
Every file outside the generated set is hashed before and after, and must stay identical.
With --robots, the one permitted change to robots.txt is a single added line.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from common import ORIGIN, STAGE, Rejected, is_protected, load_json, write_atomic, CONTENT
from build import check_site

SITEMAP_LINE = f"Sitemap: {ORIGIN}/sitemap.xml"
MUST_EXIST = ("index.html", "llms.txt", "robots.txt", ".well-known/ard.json", ".well-known/ai-catalog.json",
              "skills/local-release-check/SKILL.md", "skills/bibliographic-verification-lab/SKILL.md")


def keep_existing(rel: str) -> bool:
    """Art supplied by the integrator wins over the copies in this package."""
    return rel.startswith(("assets/profile-globe-", "assets/og-"))


def merge_robots(current: bytes) -> bytes:
    """Append the root sitemap line once. Every existing byte stays in place."""
    lines = [line.strip().lower() for line in current.decode("utf-8").splitlines()]
    if SITEMAP_LINE.lower() in lines:
        return current
    newline = b"\r\n" if b"\r\n" in current else b"\n"
    joint = b"" if not current or current.endswith(b"\n") else newline
    return current + joint + SITEMAP_LINE.encode() + newline


def fingerprint(repo: Path, skip: set[str]) -> dict[str, str]:
    out = {}
    for p in sorted(repo.rglob("*")):
        rel = p.relative_to(repo).as_posix()
        if rel.split("/")[0] != ".git" and rel not in skip and p.is_file():
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def integrate(repo: Path, stage: Path = STAGE, *, apply: bool = False, robots: bool = False) -> dict[str, list[str]]:
    repo, stage = repo.resolve(), stage.resolve()
    missing = [rel for rel in MUST_EXIST if not (repo / rel).is_file()]
    if missing:
        raise Rejected(f"{repo} does not look like the root repository; missing {', '.join(missing)}")
    if stage == repo or repo in stage.parents:
        raise Rejected("keep the staged site outside the repository, or it would be published twice")
    files = {p.relative_to(stage).as_posix(): p.read_bytes() for p in stage.rglob("*") if p.is_file()}
    if "index.html" not in files:
        raise Rejected("the staged site is empty; run build.py first")
    check_site(files, load_json(CONTENT / "facts.json"))

    plan: dict[str, list[str]] = {"create": [], "replace": [], "keep": [], "unchanged": []}
    for rel, data in sorted(files.items()):
        target = repo / rel
        if is_protected(rel):
            raise Rejected(f"protected path in the stage: {rel}")
        if target.is_symlink() or target.resolve().parent != target.parent or target.is_dir():
            raise Rejected(f"{rel} is a link or a folder in the repository")
        if not target.exists():
            plan["create"].append(rel)
        elif target.read_bytes() == data:
            plan["unchanged"].append(rel)
        else:
            plan["keep" if keep_existing(rel) else "replace"].append(rel)
    robots_path = repo / "robots.txt"
    merged = merge_robots(robots_path.read_bytes())
    robots_change = robots and merged != robots_path.read_bytes()
    if robots_change:
        plan["replace"].append("robots.txt")

    if apply:
        skip = set(plan["create"]) | set(plan["replace"])
        before = fingerprint(repo, skip)
        for rel in plan["create"] + plan["replace"]:
            write_atomic(repo / rel, merged if rel == "robots.txt" else files[rel])
        if fingerprint(repo, skip) != before:
            raise Rejected("a file outside the plan changed while writing; inspect the checkout before committing")
    return plan


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--stage", type=Path, default=STAGE)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--robots", action="store_true", help="add the root sitemap line to robots.txt")
    args = ap.parse_args(argv)
    try:
        plan = integrate(args.repo, args.stage, apply=args.apply, robots=args.robots)
    except (Rejected, OSError) as error:
        print(f"integration rejected: {error}", file=sys.stderr)
        return 2
    print("applied" if args.apply else "dry run, nothing written")
    for action, paths in plan.items():
        for rel in paths:
            print(f"  {action:9} {rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

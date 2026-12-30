"""Shared constants, text rules and atomic writes. Standard library only."""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path

ACCOUNT = "cagdasinalaof"
ORIGIN = "https://cagdasinalaof.github.io"
HERE = Path(__file__).resolve().parent
CONTENT = HERE / "content"
SRC = HERE / "src"
SNAPSHOT = CONTENT / "snapshot.json"
STAGE = HERE.parent / "site"

# Files that belong to the root repository or to other project sites.
# Nothing in this toolkit may create, replace or delete them.
PROTECTED_FILES = {"llms.txt", "robots.txt", "README.md", "CNAME", ".nojekyll"}
PROTECTED_DIRS = {
    ".git", ".github", ".well-known", "skills",
    "bibliographic-verification-lab", "local-release-check",
    "defensive-source-audit", "depth-of-field", "first", ACCOUNT,
}


class Rejected(Exception):
    """Input failed validation. The caller must keep the last-known-good state."""


def is_protected(rel: str) -> bool:
    parts = rel.replace("\\", "/").split("/")
    return (
        rel.startswith("/") or ".." in parts or "" in parts
        or parts[0] in PROTECTED_DIRS
        or parts[-1] in PROTECTED_FILES
    )


# E-mail addresses, access tokens and key material never reach the site.
SENSITIVE = re.compile(
    r"[\w.+-]+\s*(?:@|\[at\]|\(at\))\s*[\w-]+(?:\.|\s*\[dot\]\s*)\w+"
    r"|gh[pousr]_\w{16,}|github_pat_\w{16,}|\bsk-[\w-]{16,}|\bAKIA[0-9A-Z]{12,}|\bhf_\w{16,}"
    r"|-----BEGIN|(?i:\b(?:password|passwd|api[_ -]?key|secret)\s*[:=])",
)
JOINERS = {"\u200c", "\u200d"}  # legitimate inside some scripts and emoji


def clean_text(value: object, limit: int, what: str) -> str:
    """Return NFC text, or raise when it could disguise or corrupt what is shown."""
    if not isinstance(value, str):
        raise Rejected(f"{what}: expected text")
    text = unicodedata.normalize("NFC", value).strip()
    if not text or len(text) > limit:
        raise Rejected(f"{what}: empty or longer than {limit} characters")
    for ch in text:
        category = unicodedata.category(ch)
        # Cc control, Cf format (bidi overrides, zero-width, tags), Cs surrogate, Co private, Cn unassigned
        if category[0] == "C" and ch not in JOINERS or category in ("Zl", "Zp"):
            raise Rejected(f"{what}: disallowed character U+{ord(ch):04X}")
    return text


def _no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Rejected(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _no_constant(name):
    raise Rejected(f"non-standard JSON number {name}")


def parse_json(raw: bytes) -> object:
    try:
        return json.loads(raw.decode("utf-8", "strict"),
                          object_pairs_hook=_no_duplicates, parse_constant=_no_constant)
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise Rejected(f"invalid JSON: {error}") from None


def load_json(path: Path) -> dict:
    return parse_json(path.read_bytes())


def dump_json(data: object) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write_stage(files: dict[str, bytes], stage: Path) -> None:
    """Write a complete tree beside the stage, then swap it in. A failure leaves the old stage."""
    for rel in files:
        if is_protected(rel):
            raise Rejected(f"refusing to generate protected path {rel}")
    stage.parent.mkdir(parents=True, exist_ok=True)
    new = Path(tempfile.mkdtemp(dir=stage.parent, prefix=f".{stage.name}.new."))
    old = new.with_name(new.name.replace(".new.", ".old."))
    try:
        for rel, data in files.items():
            write_atomic(new / rel, data)
        os.chmod(new, 0o755)
        if stage.exists():
            os.replace(stage, old)
        try:
            os.replace(new, stage)
        except OSError:
            if old.exists():
                os.replace(old, stage)
            raise
    finally:
        shutil.rmtree(new, ignore_errors=True)
        if stage.exists():
            shutil.rmtree(old, ignore_errors=True)

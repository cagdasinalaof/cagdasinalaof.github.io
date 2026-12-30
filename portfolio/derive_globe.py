#!/usr/bin/env python3
"""Cut the square globe assets out of the original public profile SVG.

No path, coordinate, colour or key frame is edited. The script copies the nested
globe drawing and the original style block, and changes only the outer frame:
  profile-globe-detail.svg         original geometry + original CSS animation
  profile-globe-detail-static.svg  same geometry, animation removed; the rest pose is
                                   the original file's own reduced-motion rule

    python3 derive_globe.py path/to/profile-globe-gold.svg
"""
from __future__ import annotations

import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from common import SRC, write_atomic

SOURCE_SHA256 = "8db0954eb6b8a0e3ceb32d78211678a046149085cba9e5012434ea16bd211a4f"
# Square window centred on the globe (430, 260), wide enough for every satellite.
VIEWBOX = "94 -76 672 672"
REDUCED = re.compile(r"@media\(prefers-reduced-motion:reduce\)\{((?:[^{}]*\{[^{}]*\})+)\}")


def derive(original: str) -> tuple[str, str]:
    style = re.search(r"<style><!\[CDATA\[(.*?)\]\]></style>", original, re.S)[1]
    start = original.index('<svg x="700"')
    body_start = original.index(">", start) + 1
    body = original[body_start:original.index("</svg>", start)]

    def wrap(css: str) -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" class="bvn-svg" width="672" height="672" '
            f'viewBox="{VIEWBOX}"><style><![CDATA[{css}]]></style>{body}</svg>\n'
        )

    still = REDUCED.sub(lambda m: m[1], style)
    still = re.sub(r"@keyframes [\w-]+\{(?:[^{}]*\{[^{}]*\})+\}\s*", "", still)
    still = re.sub(r";?animation(?:-delay)?:[^;}]*", "", still)
    return wrap(style), wrap(still)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    raw = Path(argv[1]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        print("Source differs from the reviewed original. Review it, then update SOURCE_SHA256.")
        return 2
    moving, still = derive(raw.decode("utf-8"))
    for name, text in (("profile-globe-detail.svg", moving), ("profile-globe-detail-static.svg", still)):
        ET.fromstring(text)
        write_atomic(SRC / "assets" / name, text.encode("utf-8"))
        print("wrote", name, len(text.encode("utf-8")), "bytes")
    write_atomic(SRC / "assets" / "profile-globe-gold.svg", raw)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""python3 -m edition_gallery render|build|review-profile"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import LOCALES, render_book_gallery, review_profile


def main() -> int:
    parser = argparse.ArgumentParser(prog="edition_gallery")
    commands = parser.add_subparsers(dest="command", required=True)
    render = commands.add_parser("render", help="print one locale's fragment")
    render.add_argument("locale", choices=LOCALES)
    build = commands.add_parser("build", help="write books.<locale>.html for every locale")
    build.add_argument("folder", type=Path)
    for command in (render, build):
        command.add_argument("--asset-prefix", default="/assets/books")
        command.add_argument("--embed", action="store_true")
    review = commands.add_parser("review-profile", help="check a saved, rendered profile README")
    review.add_argument("html", type=Path)
    review.add_argument("--covers", type=Path, required=True, help="folder holding book-*.webp")
    options = parser.parse_args()

    if options.command == "render":
        sys.stdout.write(render_book_gallery(options.locale, options.asset_prefix, embed=options.embed))
    elif options.command == "build":
        options.folder.mkdir(parents=True, exist_ok=True)
        for locale in LOCALES:
            html = render_book_gallery(locale, options.asset_prefix, embed=options.embed)
            (options.folder / f"books.{locale}.html").write_text(html, encoding="utf-8", newline="\n")
    else:
        covers = {path.name for path in options.covers.glob("book-*.webp")}
        result = review_profile(options.html.read_text(encoding="utf-8"), covers)
        print("\n".join([result.status, *result.notes]))
        return 2 if result.status == "review_required" else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())

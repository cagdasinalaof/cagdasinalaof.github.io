"""Edition data and the allowlist every edition must pass before it is rendered."""
from __future__ import annotations

import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
EDITION_IDS = ("tr", "en", "es")

# Retailer name -> the only URL shape accepted for it. Whole-string match, https
# only, so extra query strings, fragments, ports and user-info are all refused.
RETAILERS = {
    "kobo": ("Kobo", r"https://www\.kobo\.com/[a-z]{2}/[a-z]{2}/ebook/[a-z0-9-]+"),
    "booktopia": ("Booktopia", r"https://www\.booktopia\.com\.au/[a-z0-9-]+/ebook/(?P<isbn>\d{13})\.html"),
    "apple": ("Apple Books", r"https://books\.apple\.com/[a-z]{2}/book/(?:[a-z0-9-]|%[0-9A-F]{2})+/id\d{6,12}"),
    "google": ("Google Play Books", r"https://play\.google\.com/store/books/details\?id=[A-Za-z0-9_-]{12}"),
    "amazon": ("Amazon Kindle", r"https://www\.amazon\.com/dp/(?P<asin>B0[A-Z0-9]{8})"),
}


class CatalogueError(ValueError):
    """Edition data that must not be rendered."""


def isbn13_ok(value: str) -> bool:
    return bool(re.fullmatch(r"97[89][0-9]{10}", value)) and (
        sum(int(digit) * (3 if index % 2 else 1) for index, digit in enumerate(value)) % 10 == 0
    )


def retailer_for(url: str) -> str | None:
    return next((key for key, (_, shape) in RETAILERS.items() if re.fullmatch(shape, url)), None)


def validate_edition(edition: dict) -> None:
    """Raise CatalogueError unless the edition is complete and self-consistent."""
    if set(edition) != {"id", "title", "isbn", "asin", "links"}:
        raise CatalogueError(f"unexpected edition fields: {sorted(edition)}")
    name = edition["id"]
    if name not in EDITION_IDS:
        raise CatalogueError(f"unknown edition id: {name!r}")
    title = edition["title"]
    if not isinstance(title, str) or not re.fullmatch(r"[\w ,.:'’&()-]{3,120}", title):
        raise CatalogueError(f"{name}: title missing or contains unexpected characters")
    if not isinstance(edition["isbn"], str) or not isbn13_ok(edition["isbn"]):
        raise CatalogueError(f"{name}: ISBN-13 checksum failed")
    if edition["asin"] is not None and not re.fullmatch(r"B0[A-Z0-9]{8}", edition["asin"]):
        raise CatalogueError(f"{name}: malformed ASIN")
    if "kobo" not in edition["links"]:
        raise CatalogueError(f"{name}: the Kobo link is required, the cover opens it")
    for key, url in edition["links"].items():
        if retailer_for(url) != key:
            raise CatalogueError(f"{name}: {key} link is not on the allowlist: {url}")
        found = re.fullmatch(RETAILERS[key][1], url).groupdict()
        if found.get("isbn", edition["isbn"]) != edition["isbn"]:
            raise CatalogueError(f"{name}: {key} link carries a different ISBN")
        if "asin" in found and found["asin"] != edition["asin"]:
            raise CatalogueError(f"{name}: {key} link carries a different ASIN")


def validate_editions(editions: list[dict]) -> None:
    if not editions:
        raise CatalogueError("no editions")
    for edition in editions:
        validate_edition(edition)
    for field in ("id", "isbn"):
        if len({edition[field] for edition in editions}) != len(editions):
            raise CatalogueError(f"duplicate {field}")


def load_books() -> dict:
    books = json.loads((DATA / "books.json").read_text(encoding="utf-8"))
    validate_editions(books["editions"])
    return books

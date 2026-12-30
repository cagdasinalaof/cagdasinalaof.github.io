"""Optional check of the public profile's Books table. Reads a saved file, never the network.

Input is the rendered HTML of the profile README. Only plain text and allowlisted
retailer URLs are ever taken from it, and anything unfamiliar keeps the
last-known-good editions and says why, so a person can look.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

from .catalogue import EDITION_IDS, CatalogueError, load_books, retailer_for, validate_editions

SECTION = "books--publishing"  # GitHub's anchor for the heading "Books & Publishing"
MAX_INPUT = 2_000_000
HEADERS = {
    "cover": "cover",
    "title": "title", "book": "title",
    "language": "language", "edition": "language",
    "isbn": "isbn", "isbn-13": "isbn",
    "asin": "asin",
    "links": "links", "stores": "links", "retailers": "links", "store links": "links",
}
REQUIRED = {"title", "language", "isbn", "links"}
LANGUAGES = {
    "tr": "tr", "turkish": "tr", "türkçe": "tr",
    "en": "en", "english": "en",
    "es": "es", "spanish": "es", "español": "es",
}
TABLE_TAGS = {
    "table", "thead", "tbody", "tr", "th", "td", "a", "img", "br", "strong", "b", "em", "i",
    "code", "sub", "sup", "span", "p", "div",
}
NO_VALUE = {"", "-", "–", "—"}


@dataclass
class Review:
    status: str  # "unchanged", "updated" or "review_required"
    editions: list[dict]  # always safe to pass to render_book_gallery
    notes: list[str] = field(default_factory=list)


class _Unrecognised(ValueError):
    pass


@dataclass
class _Cell:
    header: bool
    text: str = ""
    links: list[str] = field(default_factory=list)


class _BooksTable(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections = self.tables = 0
        self.rows: list[list[_Cell]] = []
        self._heading: list | None = None  # [level, text]
        self._level = 0  # level of the open Books section, 0 when outside it
        self._in_table = False
        self._cell: _Cell | None = None

    def handle_starttag(self, tag, attrs):
        if re.fullmatch(r"h[1-6]", tag):
            if self._in_table:
                raise _Unrecognised("heading inside the table")
            self._heading = [int(tag[1]), ""]
            return
        if tag == "table" and self._level:
            if self._in_table:
                raise _Unrecognised("nested table")
            self.tables += 1
            self._in_table = True
        if not self._in_table:
            return
        if tag not in TABLE_TAGS:
            raise _Unrecognised(f"unexpected <{tag}> in the table")
        names = [name for name, _ in attrs]
        if any(name.startswith("on") or name in {"style", "rowspan", "colspan"} for name in names):
            raise _Unrecognised(f"unexpected attribute on <{tag}>")
        if tag == "tr":
            self.rows.append([])
        elif tag in {"td", "th"}:
            if not self.rows:
                raise _Unrecognised("cell outside a row")
            self._cell = _Cell(header=tag == "th")
            self.rows[-1].append(self._cell)
        elif tag == "a" and self._cell is not None:
            self._cell.links.append(dict(attrs).get("href") or "")

    def handle_endtag(self, tag):
        if self._heading and tag == f"h{self._heading[0]}":
            level, text = self._heading
            self._heading = None
            slug = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")
            if slug == SECTION:
                self.sections += 1
                self._level = level
            elif self._level and level <= self._level:
                self._level = 0
        elif tag == "table":
            self._in_table = False
            self._cell = None
        elif tag in {"td", "th"}:
            self._cell = None

    def handle_data(self, data):
        if self._heading:
            self._heading[1] += data
        elif self._cell is not None:
            self._cell.text += data


def _read_editions(page: str, known_urls: set[str]) -> list[dict]:
    if len(page) > MAX_INPUT:
        raise _Unrecognised("input is larger than expected")
    table = _BooksTable()
    table.feed(page)
    table.close()
    if table.sections != 1 or table.tables != 1 or len(table.rows) < 2:
        raise _Unrecognised(f"found {table.sections} Books sections and {table.tables} tables, expected one of each")

    header, *body = table.rows
    columns = [HEADERS.get(" ".join(cell.text.split()).lower()) for cell in header]
    if not all(cell.header for cell in header) or None in columns:
        raise _Unrecognised("unknown column heading")
    if len(set(columns)) != len(columns) or not REQUIRED <= set(columns):
        raise _Unrecognised("missing or repeated column")

    editions = []
    for number, row in enumerate(body, 1):
        if len(row) != len(columns):
            raise _Unrecognised(f"row {number}: wrong number of cells")
        cells = dict(zip(columns, row))
        value = {name: " ".join(cell.text.split()) for name, cell in cells.items()}
        links = {}
        for url in cells["links"].links:
            retailer = retailer_for(url)
            if retailer is None or retailer in links:
                raise _Unrecognised(f"row {number}: link is repeated or not on the allowlist: {url}")
            links[retailer] = url
        for name, cell in cells.items():
            if name != "links" and not set(cell.links) <= known_urls:
                raise _Unrecognised(f"row {number}: unexpected link in the {name} column")
        language = LANGUAGES.get(value["language"].lower())
        if language is None:
            raise _Unrecognised(f"row {number}: unknown language {value['language']!r}")
        asin = value.get("asin", "")
        editions.append({
            "id": language,
            "title": value["title"],
            "isbn": re.sub(r"[ -]", "", value["isbn"]),
            "asin": None if asin in NO_VALUE else asin,
            "links": links,
        })
    validate_editions(editions)
    return sorted(editions, key=lambda edition: EDITION_IDS.index(edition["id"]))


def review_profile(page: str, available_covers: set[str], last_known_good: list[dict] | None = None) -> Review:
    """Compare the profile table with the current editions.

    available_covers  file names present in the site's cover folder, e.g. {"book-tr.webp"}
    """
    books = load_books()
    current = last_known_good or books["editions"]
    validate_editions(current)
    before = {edition["id"]: edition for edition in current}
    known_urls = {books["official_site"], books["author_catalogue"]}
    known_urls.update(url for edition in current for url in edition["links"].values())

    try:
        found = _read_editions(page, known_urls)
    except (_Unrecognised, CatalogueError) as problem:
        return Review("review_required", current, [str(problem)])

    problems, changes = [], []
    for edition in found:
        name, old = edition["id"], before.get(edition["id"])
        if f"book-{name}.webp" not in available_covers:
            problems.append(f"{name}: book-{name}.webp is missing")
        if old is None:
            changes.append(f"{name}: added")
            continue
        if (old["title"], old["isbn"]) != (edition["title"], edition["isbn"]):
            problems.append(f"{name}: title or ISBN changed, confirm the cover still matches")
        if old["asin"] not in (None, edition["asin"]):
            problems.append(f"{name}: ASIN changed or removed")
        if lost := sorted(set(old["links"]) - set(edition["links"])):
            problems.append(f"{name}: link missing for {', '.join(lost)}")
        if old != edition:
            changes.append(f"{name}: details updated")
    changes += [f"{name}: removed" for name in before if name not in {edition["id"] for edition in found}]

    if problems:
        return Review("review_required", current, problems)
    return Review("updated" if changes else "unchanged", found, changes)

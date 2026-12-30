"""Put the gallery into a finished page without ever leaving two id="books"."""
from __future__ import annotations

from html.parser import HTMLParser


class AdapterError(ValueError):
    """The page does not have the one, well-formed #books section we expect."""


class _Finder(HTMLParser):
    def __init__(self, page: str) -> None:
        super().__init__(convert_charrefs=True)
        self.page = page
        self.lines = [0]
        for line in page.split("\n"):
            self.lines.append(self.lines[-1] + len(line) + 1)
        self.starts = 0
        self.galleries = 0
        self.span = None  # (outer start, inner end, outer end)
        self._tag, self._depth, self._start = "", 0, 0
        self.feed(page)
        self.close()

    def _here(self) -> int:
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "edition-gallery" in (attributes.get("class") or "").split():
            self.galleries += 1
        if attributes.get("id") == "books":
            self.starts += 1
            if self.starts == 1:
                self._tag, self._depth, self._start = tag, 1, self._here()
                return
        if self._depth and tag == self._tag:
            self._depth += 1

    def handle_endtag(self, tag):
        if self._depth and tag == self._tag:
            self._depth -= 1
            if self._depth == 0:
                end = self._here()
                self.span = (self._start, end, self.page.index(">", end) + 1)


def _find(page: str) -> _Finder:
    found = _Finder(page)
    if found.starts != 1 or found.span is None:
        raise AdapterError(f'expected exactly one closed element with id="books", found {found.starts}')
    return found


def replace_books_section(page: str, fragment: str) -> str:
    """Swap the whole existing #books element for a normal (embed=False) fragment. Safe to re-run."""
    start, _, end = _find(page).span
    result = page[:start] + fragment.strip() + page[end:]
    _find(result)
    return result


def embed_in_books_section(page: str, fragment: str) -> str:
    """Append an embed=True fragment inside the existing #books element, keeping its own content."""
    found = _find(page)
    if found.galleries:
        raise AdapterError("this page already contains an edition gallery")
    inner_end = found.span[1]
    result = page[:inner_end] + fragment.strip() + "\n" + page[inner_end:]
    _find(result)  # a non-embed fragment would add a second id="books" and fail here
    return result

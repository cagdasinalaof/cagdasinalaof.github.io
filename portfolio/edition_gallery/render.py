"""Deterministic HTML for the gallery. Same arguments, same bytes."""
from __future__ import annotations

import json
import re
from html import escape

from .catalogue import DATA, RETAILERS, load_books, validate_editions

LOCALES = ("en-GB", "tr", "zh-Hans", "es", "ko")
DEFAULT_EDITION = {"tr": "tr", "es": "es"}  # every other locale opens on English


def _attributes(**values: str) -> str:
    return "".join(f' {name.replace("_", "-")}="{escape(value, quote=True)}"' for name, value in values.items())


def _check_prefix(asset_prefix: str) -> str:
    prefix = asset_prefix.rstrip("/")
    if not re.fullmatch(r"(?:/|\.{1,2}/)?[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*", prefix):
        raise ValueError(f"asset_prefix must be a same-site path such as '/assets/books': {asset_prefix!r}")
    return prefix


def _ordered(editions: list[dict], locale: str) -> list[dict]:
    """Rotate TR > EN > ES so the locale's own edition leads and neighbours stay put."""
    wanted = DEFAULT_EDITION.get(locale, "en")
    start = next((i for i, edition in enumerate(editions) if edition["id"] == wanted), 0)
    return editions[start:] + editions[:start]


def _card(edition: dict, author: str, text: dict, prefix: str, position: int, total: int, lazy: bool) -> str:
    key, title = edition["id"], edition["title"]
    language = text["languages"][key]
    words = {"title": title, "language": language, "current": position + 1, "total": total}
    offset = "current" if position == 0 else "next" if position == 1 else "prev" if position == total - 1 else "far"

    facts = [(text["language"], language), ("ISBN", edition["isbn"])]
    if edition["asin"]:
        facts.append(("ASIN", edition["asin"]))
    rows = "\n".join(
        f'          <div class="eg-fact"><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>' for label, value in facts
    )
    suffix = escape(text["store_suffix"].format(**words))
    stores = "\n".join(
        f'            <li><a class="eg-store"{_attributes(href=edition["links"][store], rel="external noopener")}>'
        f'{escape(name)}<span class="eg-sr"> ({suffix})</span></a></li>'
        for store, (name, _) in RETAILERS.items()
        if store in edition["links"]
    )
    image = _attributes(
        src=f"{prefix}/book-{key}.webp",
        width="353",
        height="529",
        alt=text["cover_alt"].format(**words),
        **({"loading": "lazy"} if lazy else {}),
        decoding="async",
        draggable="false",
    )
    link = _attributes(
        href=edition["links"]["kobo"],
        rel="external noopener",
        aria_label=text["cover_link"].format(**words),
        draggable="false",
    )
    item = _attributes(
        data_edition=key,
        data_eg_pos=offset,
        data_eg_pick=text["pick"].format(**words),
        data_eg_status=text["status"].format(**words),
    )
    return f"""    <li class="eg-item"{item}>
      <div class="eg-visual"><div class="eg-cover"><a class="eg-cover-link"{link}><img class="eg-image"{image}></a></div></div>
      <div class="eg-caption">
        <h3 class="eg-title" lang="{key}">{escape(title)}</h3>
        <p class="eg-author"><span class="eg-sr">{escape(text["author"])}: </span><span lang="tr">{escape(author)}</span></p>
      </div>
      <div class="eg-band">
        <dl class="eg-facts">
{rows}
        </dl>
        <div class="eg-shops">
          <p class="eg-shops-label">{escape(text["stores"])}</p>
          <ul class="eg-stores" role="list">
{stores}
          </ul>
        </div>
      </div>
    </li>"""


def render_book_gallery(
    locale: str,
    asset_prefix: str = "/assets/books",
    *,
    embed: bool = False,
    lazy: bool = True,
    editions: list[dict] | None = None,
) -> str:
    """Return the gallery fragment for one locale.

    asset_prefix  same-site folder holding book-tr.webp, book-en.webp and book-es.webp
    embed         True: no id and no heading, for use inside an existing <section id="books">
    lazy          False when the gallery is above the fold
    editions      editions accepted by profile_table.review_profile; default is books.json
    """
    if locale not in LOCALES:
        raise ValueError(f"unsupported locale {locale!r}; use one of {', '.join(LOCALES)}")
    prefix = _check_prefix(asset_prefix)
    books = load_books()
    if editions is not None:
        validate_editions(editions)
    text = json.loads((DATA / "locales" / f"{locale}.json").read_text(encoding="utf-8"))

    ordered = _ordered(editions or books["editions"], locale)
    cards = "\n".join(
        _card(edition, books["author"], text, prefix, position, len(ordered), lazy)
        for position, edition in enumerate(ordered)
    )
    labels = _attributes(
        lang=locale,
        data_eg_current=ordered[0]["id"],
        data_eg_controls=text["controls"],
        data_eg_previous=text["previous"],
        data_eg_next=text["next"],
    )
    if embed:
        opening = f'<div class="edition-gallery" role="group"{_attributes(aria_label=text["heading"])}{labels}>'
        heading, closing = "", "</div>"
    else:
        opening = f'<section class="edition-gallery" id="books" aria-labelledby="edition-gallery-heading"{labels}>'
        heading = f'  <h2 class="eg-heading" id="edition-gallery-heading">{escape(text["heading"])}</h2>\n'
        closing = "</section>"

    return f"""{opening}
{heading}  <p class="eg-intro">{escape(text["intro"])}</p>
  <div class="eg-body">
    <ul class="eg-list" role="list">
{cards}
    </ul>
  </div>
  <p class="eg-more"><a{_attributes(href=books["official_site"], rel="external noopener")}>{escape(text["official_site"])}</a> <a{_attributes(href=books["author_catalogue"], rel="external noopener")}>{escape(text["author_catalogue"])}</a></p>
{closing}
"""

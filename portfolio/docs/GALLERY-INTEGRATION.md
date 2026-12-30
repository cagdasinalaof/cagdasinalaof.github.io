# Edition gallery

A book gallery for the `#books` section of the portfolio: three real covers on one dark, full-width stage, with
the selected edition's title, author, language, ISBN, ASIN and shop links beneath them. Plain HTML, CSS and
JavaScript, rendered by a small Python function that uses only the standard library.

Open `demo.html` in a browser to try it. It needs no server.

| Path | What it is |
| --- | --- |
| `assets/edition-gallery.css`, `assets/edition-gallery.js` | The component |
| `assets/books/book-{tr,en,es}.webp` | The three supplied covers, 353×529 |
| `edition_gallery/` | `render_book_gallery()`, page adapter, profile check, edition data and five locale files |
| `fragments/books.<locale>.html` | Ready-made output for `en-GB`, `tr`, `zh-Hans`, `es`, `ko` |
| `docs/PROFILE-README.md` | Static picture link for the GitHub profile README |
| `tests/`, `TEST-RESULTS.md` | The tests, and the output of the last run |

## Put it on the site

1. Copy `assets/` into the site root, so the files are served as `/assets/edition-gallery.css`,
   `/assets/edition-gallery.js` and `/assets/books/book-*.webp`.
2. In the `<head>` of each page that shows the gallery:

   ```html
   <link rel="stylesheet" href="/assets/edition-gallery.css">
   <script defer src="/assets/edition-gallery.js"></script>
   ```

3. Put the fragment into the page. Either paste `fragments/books.<locale>.html`, or call the generator:

   ```python
   from edition_gallery import render_book_gallery, replace_books_section

   page = replace_books_section(page, render_book_gallery("tr"))
   ```

`python3 -m edition_gallery render tr` prints one fragment and `python3 -m edition_gallery build out/` writes all five.
Both accept `--asset-prefix` for another cover folder, for example `../assets/books`. Only same-site paths are accepted.

### Full width

The stage fills its parent. For the edge-to-edge look, place the section **outside** the page's `max-width` container.
The heading and band keep their own side margins; set `--eg-gutter` on `.edition-gallery` to line them up with the site.

### Only one `#books`

The fragment's root is `<section id="books">`, so it must replace the existing section, not sit beside it.

- `replace_books_section(page, fragment)` swaps the whole existing `#books` element. It can be run again safely.
- `embed_in_books_section(page, render_book_gallery(locale, embed=True))` keeps the existing section and its heading,
  and adds the gallery inside it without a second `id` or heading.

Both stop with `AdapterError` if the page does not have exactly one closed `#books` element.

### Theme

The stage is dark in both themes. The heading and the links around it follow the system setting, or
`data-theme="light"` / `data-theme="dark"` on any ancestor. If the site switches theme another way, set that attribute too.

## How it behaves

- **First edition:** Turkish on `tr`, Spanish on `es`, English everywhere else.
- **Selecting:** arrows, side covers, drag or swipe, and Left, Right, Home, End while focus is on the stage. It goes round, so no button is ever disabled.
- **Opening a shop:** the front cover opens that edition's Kobo page. A drag never opens a link.
- **Without JavaScript**, or if the script fails, all three editions and all twelve shop links are shown as a list. If the script file never loads, the list appears after 2.5 seconds. Print also shows all three.
- **Reduced motion:** changes are instant. Otherwise every transition is 220 ms. Nothing moves by itself.
- **No layout shift:** the finished height is reserved in CSS before the script runs.
- **Network:** the component loads only its own CSS, script and covers.

Browsers without `inert`, `subgrid` or container queries keep the list.

## The covers

All three files are the supplied covers, saved as WebP. Two needed small repairs, and nothing was redrawn:

- **Spanish:** the supplied 353×529 file held a shorter picture, with 78 transparent rows below it, mounting strips at both sides and the spine on the left. The front cover was cut out (301×451) and scaled to 353×529. If the site already has its own `book-es.webp`, use this one instead.
- **Turkish and English:** a one or two pixel light line at the outer edge was replaced with the neighbouring pixels.

The front cover is shown at up to 268 px wide. On high-density screens that needs about 536 px, so larger originals would look sharper.
Replace the files under the same names, keep the 353:529 ratio, and update the checksums in `tests/test_assets.py`.

## Editing the books

`edition_gallery/data/books.json` holds the editions. Every render checks the ISBN-13 checksum and matches each link
against the exact URL shape allowed for that shop; anything else raises `CatalogueError`. The Turkish edition has no
known ASIN, so that line is left out.

## Optional: compare with the GitHub profile

```
python3 -m edition_gallery review-profile saved-profile.html --covers assets/books
```

This reads a **saved, rendered** HTML copy of the profile README. It never fetches anything. It takes only plain text and
allowlisted links from the table under "Books & Publishing", and answers `unchanged`, `updated` or `review_required`.
A changed title or ISBN, a missing cover, a lost link or an unfamiliar table always gives `review_required` and keeps the
current editions.

The real table's column names were not available while this was written. It expects `Book` or `Title`, `Language` or
`Edition`, `ISBN`, `ASIN` and `Links`, `Stores` or `Retailers`. If yours differ, add them to `HEADERS` in `profile_table.py`.

## Tests

```
python3 -m unittest discover tests
```

The browser tests need `pip install playwright` and Chromium (`playwright install chromium`, or set `CHROMIUM=/path/to/chrome`).
Without them those tests are skipped and the rest still run.

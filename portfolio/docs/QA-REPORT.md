# QA record, 2026-12-30

Observed results on Linux. Nothing here is a certification.

## Tests that ran

| Check | Result |
| --- | --- |
| Unit tests (`unittest`, mocked GitHub, no network) | 71 passed on each of Python 3.10, 3.11, 3.12 and 3.13 |
| Deliberate faults: 38 safety checks removed one at a time | The tests caught all 38 |
| Rebuild in separate processes with different hash seeds and time zones | Identical bytes |
| Browser views: 5 locales × 320, 390, 768, 1280, 1920 px × light, dark | 50 views, no failure |
| Browser assertions in total | 825 passed |
| axe-core 4.14.1 (WCAG A and AA rules, best practice) | No violation in the 50 views |
| html-validate, standard rules | No error in the 5 pages |
| Integration into a local clone of the live root repository (commit `11effda`) | 7 protected files identical, `robots.txt` plus one line. Not pushed |
| Real public profile README through the grammar | 3 papers and 3 flagship entries read |

The browser was Chrome for Testing 159. Each view checked overflow, words split across lines, heading sizes, target size, layout shift, console messages, browser storage and requests to other hosts. Separate runs covered play and pause by keyboard, reduced motion, a live switch to reduced motion, the menu, Escape, and the page without JavaScript. The globe in these views is the real drawing, not a placeholder.

## Compressed sizes (gzip -9)

| File | Observed | Target |
| --- | --- | --- |
| HTML, largest page (Korean) | 6.9 KB | 25 KB |
| CSS | 3.2 KB | 12 KB |
| JS | 0.6 KB | 3 KB |
| Both globe files | 14.7 KB | 150 KB |

## Not tested

- A successful live sync. This environment blocks the GitHub user API, so the real run ended in a clean rejection (HTTP 403, exit code 2, snapshot unchanged). Run `python3 sync_public.py` once on your machine before scheduling it.
- Exact GitHub descriptions, update dates, and archived and fork flags. They are `null` in the snapshot.
- Safari, Firefox, real phones and screen readers.
- Windows and macOS for the Python tools.
- Core Web Vitals or load time on the live host.
- External links to Kobo, DOI, ORCID, LinkedIn, Hugging Face and the project websites. They match the supplied addresses, but were not opened.
- Translations by native-speaking reviewers.

## Choices worth knowing

- The original drawing switches off its own animation under reduced motion. The play button is hidden there, because it would do nothing.
- Pause returns the globe to its rest pose. An image cannot be frozen mid-turn without placing the whole drawing inside the page.
- The README links the third paper through `ssrn.com`. The site uses the supplied DOI.
- Local Release Check is a flagship card although the README does not list it there, as the brief asks.

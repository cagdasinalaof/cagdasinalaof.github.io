# Test results

Run on 30 December 2026 with `python3 -m unittest discover -v tests`.

- **54 tests, 54 passed**, none skipped
- Python 3.13.18, Chromium 159.0.8154.112 (headless), Linux
- Browser tests used the real covers in `assets/books` at 320, 390, 768, 1280 and 1920 px; overflow and wrapping were checked in all five languages

## Not tested

- Safari, Firefox and physical phones. Touch was simulated in Chromium.
- The retailer pages. Links were compared with the brief character by character, and a click was checked to request the exact address, but the test answered that request itself. No external page was opened.
- A real screen reader. Names, roles and the status text were read from Chromium's accessibility tree.
- The live site and the real profile README. Neither was accessed.
- The Chinese and Korean wording has not been read by a native speaker.

## Tests

**test_assets.py: Covers**

- only the three real covers are shipped

**test_assets.py: Script**

- no network storage timer loop or injection

**test_assets.py: Stylesheet**

- brief tokens
- contrast
- every selector is scoped
- forced themes equal system themes
- motion budget
- no url import or font

**test_browser.py: Browser**

- accessibility tree
- buttons move and wrap with synchronised details
- composition
- double click on a side cover opens nothing
- each locale opens on its edition
- embedded in an existing section
- every retailer link opens its exact page
- failed start leaves the plain list
- focus follows the selected cover
- keyboard
- missing script releases the list
- motion is short and reduced motion is instant
- mouse drag never opens a shop
- no horizontal overflow and nothing clipped
- no javascript shows three full cards
- no layout shift while starting or selecting
- no third party request and no error
- nothing moves by itself
- print shows every edition
- reserved height matches at every width
- side cover selects and front cover opens kobo
- stage tone follows the edition
- tab reaches all twelve links with a visible focus ring
- targets are at least 44 pixels
- theme follows system and page override
- touch swipe selects and vertical swipe scrolls

**test_profile_table.py: ProfileTable**

- addition needs its cover
- changed identity never keeps the old cover silently
- escaped markup in a title stays out
- injected markup and untrusted links
- new valid link is an update that renders
- removal needs a complete known table
- same table is unchanged
- unknown structure

**test_render.py: Adapter**

- embed keeps existing content and one id
- replace keeps one id and can run twice
- unexpected pages are refused

**test_render.py: EditionData**

- every locale has every exact fact and link
- isbn checksums
- no link beyond the brief
- tampered editions are refused

**test_render.py: Rendering**

- asset prefix
- covers reserve space and load lazily
- locale decides first edition and heading
- no script style or control in the markup
- output is deterministic and matches shipped fragments

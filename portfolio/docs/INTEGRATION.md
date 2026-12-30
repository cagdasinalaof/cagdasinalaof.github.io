# Integration into the root repository

Run every command from `portfolio/`. `ROOT` is a local checkout of `cagdasinalaof/cagdasinalaof.github.io`.

```sh
python3 integrate.py --repo ROOT                     # 1. list the changes, write nothing
python3 integrate.py --repo ROOT --apply --robots    # 2. copy the site, add one robots.txt line
git -C ROOT status --short                           # 3. review
git -C ROOT diff
```

Commit and push are left to you. No tool in this package runs a Git command.

## What changes

- `index.html` is replaced.
- `tr/`, `zh-hans/`, `es/`, `ko/`, `assets/` and `sitemap.xml` are created.
- `robots.txt` gains one line, and only when `--robots` is given.

These stay byte for byte as they are: `llms.txt`, `.well-known/*`, `skills/*`, `README.md`, `.nojekyll`, and everything else outside the generated set. The tool hashes them before and after writing, and reports an error if one differs. It also stops when:

- the folder is missing `llms.txt`, `robots.txt`, the two `.well-known` catalogues or the two skills, because that means it is the wrong folder;
- a target is a symbolic link;
- the staged site is inside the repository.

No folder is created with the name of a project repository, so `/bibliographic-verification-lab/`, `/local-release-check/` and `/depth-of-field/` keep resolving to their own Pages sites. For the same reason, avoid naming a future Pages repository `tr`, `zh-hans`, `es`, `ko` or `assets`.

## robots.txt

The live file already lists the two project sitemaps and the `Agentmap` line. The tool keeps every existing byte and appends:

```
Sitemap: https://cagdasinalaof.github.io/sitemap.xml
```

A second run adds nothing. The new root sitemap lists only the five portfolio pages. The project sitemaps stay separate and stay listed in `robots.txt`.

## Original INAL Interactive Globe

The user-selected city-labelled globe from the existing Luna portal component is the active globe. Its original four JavaScript, CSS, atlas and vendor files are byte-identical; the portfolio adds layout and five-language controls without modifying the drawing. The initial İzmir projection is a static SVG fallback from the same geometry. The location labels are illustrative, not claims of affiliation. Reduced-motion handling is retained. All files are self-hosted. The old gold profile SVG derivatives remain as legacy assets and are not loaded in the portfolio HTML.

The vendor bundle includes the original D3 and TopoJSON licence notices; the World Atlas 2.0.2 countries-110m data derive from Natural Earth, public-domain map data. The licence and attribution are included in `assets/LICENSE-world-atlas.txt`. Sources: https://github.com/topojson/world-atlas and https://www.naturalearthdata.com/about/terms-of-use/.

The five `og-*.png` share images are plain typography, drawn by `dev/render_og.py`.

## Undo

Before committing: `git -C ROOT checkout -- index.html robots.txt`, then delete the new folders. After committing: `git revert`.

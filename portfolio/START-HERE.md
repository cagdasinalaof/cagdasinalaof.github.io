# cagdasinalaof.github.io portfolio package

| Folder | Contents |
| --- | --- |
| `site/` | The finished website: 5 HTML pages, CSS, JS, images and `sitemap.xml`. Its contents belong in the root of the Pages repository. |
| `portfolio/` | Source: content JSON, generator, sync tool, integration tool and tests. Python 3.10 or later, standard library only. |
| `docs/` | Integration, sync, the disabled workflow template and the QA record. |

Keep this package beside the repository checkout, not inside it. Otherwise `site/` would be published twice.

```sh
cd portfolio
python3 -m unittest discover -t . -s tests                   # unit tests, no network
python3 build.py --check                                     # site/ matches the source
python3 integrate.py --repo ../../cagdasinalaof.github.io    # dry run, writes nothing
```

On Windows, use `py -3` in place of `python3`.

Next: `docs/INTEGRATION.md`, then `docs/SYNC.md`.

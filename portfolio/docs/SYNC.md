# Public profile sync

`sync_public.py` reads public GitHub metadata and rebuilds the staged site. It never commits, pushes or publishes, and it neither reads nor sends a token.

```sh
python3 sync_public.py                               # dry run: fetch, validate, report
python3 sync_public.py --apply                       # save the snapshot and rebuild ../site
python3 sync_public.py --apply --ack                 # also mark the current README as reviewed
python3 run_local.py --repo ROOT --apply             # sync, rebuild and copy into the checkout
```

| Exit code | Meaning |
| --- | --- |
| 0 | Valid read, nothing public has changed |
| 3 | Valid change found, or applied with `--apply` |
| 2 | Rejected. The snapshot and the staged site are untouched |

The report is JSON. Read `editorial_review` first: it lists what a person should look at.

## First run

The shipped snapshot is dated 2026-12-30 and holds only the fields that were supplied: repository ids, names, five languages and the profile text. Descriptions, update dates and the archived and fork flags are `null`, because they could not be verified. The first live run will therefore report all seven repositories as modified and fill those fields in. That is expected.

## What is read

Three fixed addresses on `api.github.com`: the profile, the repository list and the profile README. Redirects are refused. Stored repository fields are id, name, description, language, archived, fork and updated date. Homepage, e-mail, location, company and avatar are ignored. Every link on the site is built from the account and a validated repository name.

## When a read is rejected

- Any request fails, is redirected, is cut short or exceeds its size limit.
- An owner, account id or full name differs, `private` is not exactly `false`, or `visibility` is not `public`.
- The number of repositories differs from the count in the profile, a page is short, a page link points anywhere unexpected, or there are more than ten pages.
- An id or a name appears twice, or JSON holds repeated keys.
- Text holds control, bidirectional, zero-width or other hidden characters.
- The README content does not match its Git object id.
- Two complete, consecutive reads differ. A repository is therefore removed only after two complete listings agree that it has gone.

A description that looks like it contains an e-mail address or a credential is withheld and reported. The rest of the update goes ahead.

## What reaches the site

| Change on GitHub | Result |
| --- | --- |
| New public repository | Row in "All public repositories" with its English text, escaped and labelled as untranslated |
| Repository deleted or made private | Its row, card and structured data disappear |
| Repository renamed | Treated as new. The curated card is withheld until `facts.json` is updated |
| New SSRN line in the README | Listed with title and link, labelled as having no curated summary |
| SSRN line removed | The paper disappears |
| New flagship heading in the README | Short card, if the repository is public |
| Any other README text | Never published. Reported for editorial review |

Curated project text, translations and version numbers live in `content/` and require review. The Books & publishing table is parsed separately: known edition identity (title/ISBN and genuine local cover), ASIN and approved retailer link grammar are validated. Safe known-edition changes and removal/readdition can update the gallery and Book JSON-LD; unknown, incomplete, conflicting or unsafe table data retain the last-known-good editions and are reported for review. New editions with new cover assets require explicit editorial input. A new software release such as v0.4.2 requires a curated content edit.

## README grammar

Five level-two headings are expected, with these exact names: `Flagship projects`, `Research & publications`, `Experience & technical practice`, `Books & publishing`, `Connect`. Two kinds of line are read:

```
### [Title](https://github.com/cagdasinalaof/repository)
**Status · Language** — text

- **[Title](https://doi.org/10.2139/ssrn.1234567)** — text. DOI: 10.2139/ssrn.1234567. *SSRN working paper, 2026.*
```

`https://ssrn.com/abstract=1234567` is accepted too. The number word in the summary line must match the entries: three papers under "Three SSRN working papers", four under "Four SSRN working papers". On an unknown heading, a wrong count or any line that does not match, the previous README facts stay in place, repository updates still apply, and the report says why.

The public README of 2026-12-30 (Git object `cfa939c54dec1a55bbe43ae41ef6e2ad1b1f620d`) passes this grammar.

## Adding curated text for a new repository

1. Add its name and id to `other_repos` in `content/facts.json`.
2. Add its line under `repos.notes` in all five locale files.
3. Run `python3 build.py`, then the tests.

## Scheduling without cost

Linux or macOS, daily at 06:17:

```
17 6 * * * cd /path/to/package/portfolio && python3 run_local.py --repo /path/to/ROOT --apply >> ../sync.log 2>&1
```

Windows:

```
schtasks /Create /SC DAILY /ST 06:17 /TN "Portfolio sync" /TR "py -3 C:\path\package\portfolio\run_local.py --repo C:\path\ROOT --apply"
```

Changes then wait in the checkout for your review and push. Unauthenticated GitHub access allows 60 requests an hour per address; one run uses six.

`sync-workflow.template.yml` is a disabled GitHub Actions example. It only checks and reports.

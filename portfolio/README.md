# Portfolio source

Generated Pages files are committed at the repository root. To update, copy this source directory into an isolated working package beside the repository, as `portfolio/` (not inside the live checkout), then use `python3 build.py` and the standard-library unit tests. The generated output is `site/` beside that package's source directory. Compare it against the existing repository root; preserve the root discovery files, skill catalogue and other project URLs. See `docs/INTEGRATION.md` and `docs/SYNC.md`.

The city-labelled INAL Interactive Globe and book Coverflow are self-hosted. The source uses public GitHub profile data only, a validated snapshot and five curated localisations. No API token or paid service is needed for the read-only synchronisation.

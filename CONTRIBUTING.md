# Contributing

Issues and pull requests are welcome: bug reports, legend corrections (a landform term in the wrong group), new
regions, or improvements to the documentation.

- **Legend changes**: edit `scripts/legend.py`, regenerate `docs/legend.md` with `python tools/make_docs_tables.py`,
  and add a test case to `tests/test_legend.py` showing the term and its expected group.
- **Code changes**: run `make test` (unit tests and the synthetic end-to-end pipeline) before opening a pull request.
  The scripts in `scripts/` reproduce the paper; changes that alter results should say so in `CHANGELOG.md`.
- **Questions about the map**: open an issue with the coordinates (EPSG:5070 or longitude/latitude) and what you
  expected to see.

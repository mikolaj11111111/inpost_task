# Agent Notes

- Project goal: CLI-first geographic what-if simulator for InPost pickup point accessibility.
- Main workflow: run `inpost-what-if scan` to rank candidate locations, then inspect `output/krakow_dashboard.html`.
- Default analysis: Krakow city preset, OSM/Nominatim city-boundary clipping, 500 m grid, balanced candidate score.
- Core limitation: this is not a business site-selection model; it excludes population, demand, cost, traffic and real walking routes.
- Keep code simple and module-oriented; do not add a web server unless there is a clear time budget and reason.
- Tests should stay deterministic and avoid live API calls.
- Commit `examples/sample_output/` as visual sample artifacts; do not commit `.venv/`, `.cache/`, `.ruff_cache/` or generated `output/` files except `.gitkeep`.

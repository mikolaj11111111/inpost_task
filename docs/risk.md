# Risks

- src/inpost_what_if/candidates.py:222 - Urban proxy weighting uses existing InPost network density as a weak substitute for real population and demand data.
- src/inpost_what_if/candidates.py:37 - Default `max_existing_distance_m=2000` is a pragmatic filter, not an InPost business rule.
- src/inpost_what_if/boundary.py:17 - City boundary depends on Nominatim availability and OSM geometry quality.
- src/inpost_what_if/simulation.py:124 - Haversine distance ignores walkability, roads, rivers and barriers.
- src/inpost_what_if/presets.py:3 - Krakow bbox preset is a maintained constant, not an authoritative administrative boundary.

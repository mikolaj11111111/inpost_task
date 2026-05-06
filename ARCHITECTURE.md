# Architecture

## Flow

1. `cli.py` parses Typer commands and orchestrates API, geocoding, simulation and reporting.
2. `api.py` fetches paginated InPost points from the public Points API and filters usable operating points.
3. `cache.py` stores API, geocoding and boundary responses as JSON with TTL.
4. `boundary.py` optionally fetches a city polygon from Nominatim/OpenStreetMap and filters grid cells to that geometry.
5. `grid.py` builds regular WGS84 sampling grids and point dataframes.
6. `simulation.py` computes before/after nearest-neighbor distances for one hypothetical point.
7. `candidates.py` scans candidate grid cells and ranks them with balanced geographic accessibility scoring.
8. `report.py` writes CSV, JSON and Plotly HTML maps, including the combined dashboard.

## Candidate Scoring

Default ranking uses `score_mode=balanced`.

- `mean_reduction_m`: raw average reduction across grid cells.
- `weighted_mean_reduction_m`: reduction weighted by proximity to the existing InPost network.
- `score_m`: selected ranking score, currently weighted mean for `balanced`.
- `distance_cap_m`: caps extreme distance gains in scoring.
- `min_existing_distance_m` and `max_existing_distance_m`: keep candidates away from duplicates and away from empty edge areas.

## External Integrations

- InPost Points API: real pickup point data.
- Nominatim/OpenStreetMap: address geocoding and optional city boundary polygon.

## Outputs

- `output/*`: generated local run artifacts, ignored by git.
- `examples/sample_output/*`: committed sample CSV/JSON/HTML reports for review without running the API.

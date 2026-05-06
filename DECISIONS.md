# Decisions

- Use CLI plus static Plotly HTML instead of a web app: fastest path to a working, reviewable project without running a server.
- Use real InPost API data as the primary source: satisfies the task and keeps the analysis tied to actual point locations.
- Cache API/geocoding/boundary responses as JSON: avoids repeated external calls while keeping data transparent.
- Use a 500 m regular grid: interpretable local-accessibility sampling with acceptable runtime for Krakow.
- Clip the grid to the OpenStreetMap city polygon when available: avoids scoring cells outside the city while keeping bbox generation simple.
- Rank candidates with balanced score by default: reduces the "largest empty area wins" failure mode of raw distance improvement.
- Keep raw metrics in CSV/JSON: makes the balanced score auditable and easier to explain.
- Use haversine distance, not walking-network distance: adequate for a focused MVP and explicitly documented as a limitation.
- Commit sample Plotly HTML reports: provides the visual artifact requested by the task without requiring deployment.

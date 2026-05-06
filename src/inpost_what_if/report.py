from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import plotly.graph_objects as go

from .candidates import CandidateScanResult
from .simulation import SimulationResult


def write_report(
    result: SimulationResult,
    *,
    output_dir: Path | str,
    prefix: str = "krakow_what_if",
) -> dict[str, Path]:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    grid_csv = output_path / f"{prefix}_grid.csv"
    summary_json = output_path / f"{prefix}_summary.json"
    map_html = output_path / f"{prefix}_map.html"

    result.grid.to_csv(grid_csv, index=False)
    summary_payload = build_summary_payload(result)
    with summary_json.open("w", encoding="utf-8") as file:
        json.dump(summary_payload, file, ensure_ascii=False, indent=2)

    figure = build_plotly_map(result)
    figure.write_html(map_html, include_plotlyjs=True, full_html=True)

    return {
        "grid_csv": grid_csv,
        "summary_json": summary_json,
        "map_html": map_html,
    }


def write_candidate_report(
    result: CandidateScanResult,
    *,
    output_dir: Path | str,
    prefix: str = "krakow_candidate_scan",
) -> dict[str, Path]:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    candidates_csv = output_path / f"{prefix}_candidates.csv"
    summary_json = output_path / f"{prefix}_summary.json"
    map_html = output_path / f"{prefix}_map.html"

    result.candidates.to_csv(candidates_csv, index=False)
    with summary_json.open("w", encoding="utf-8") as file:
        json.dump(build_candidate_summary_payload(result), file, ensure_ascii=False, indent=2)

    figure = build_candidate_map(result)
    figure.write_html(map_html, include_plotlyjs=True, full_html=True)

    return {
        "candidates_csv": candidates_csv,
        "summary_json": summary_json,
        "map_html": map_html,
    }


def write_dashboard_index(
    *,
    output_dir: Path | str,
    candidate_map: Path,
    before_after_map: Path,
    candidate_summary: Path,
    before_after_summary: Path,
    prefix: str = "krakow_dashboard",
) -> Path:
    output_path = Path(output_dir)
    dashboard_path = output_path / f"{prefix}.html"

    dashboard_path.write_text(
        f"""<!doctype html>
<html lang="pl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>InPost What-If Dashboard</title>
  <style>
    body {{ margin: 0; font-family: Arial, sans-serif; color: #111827; background: #f8fafc; }}
    header {{ padding: 16px 20px; background: #fff; border-bottom: 1px solid #e5e7eb; }}
    h1 {{ margin: 0 0 8px; font-size: 22px; }}
    p {{ margin: 0; color: #4b5563; }}
    nav {{ display: flex; gap: 12px; padding: 12px 20px; background: #fff; border-bottom: 1px solid #e5e7eb; flex-wrap: wrap; }}
    a {{ color: #1d4ed8; text-decoration: none; font-weight: 600; }}
    section {{ padding: 16px 20px 24px; }}
    h2 {{ margin: 0 0 10px; font-size: 18px; }}
    iframe {{ width: 100%; height: 760px; border: 1px solid #d1d5db; background: #fff; }}
  </style>
</head>
<body>
  <header>
    <h1>InPost New Point What-If Dashboard</h1>
    <p>Najpierw ranking kandydatów, potem before/after dla najlepszego punktu.</p>
  </header>
  <nav>
    <a href="{candidate_map.name}" target="_blank">Mapa kandydatów</a>
    <a href="{before_after_map.name}" target="_blank">Mapa before/after</a>
    <a href="{candidate_summary.name}" target="_blank">JSON kandydatów</a>
    <a href="{before_after_summary.name}" target="_blank">JSON before/after</a>
  </nav>
  <section>
    <h2>1. Ranking kandydatów</h2>
    <iframe src="{candidate_map.name}" title="Ranking kandydatów"></iframe>
  </section>
  <section>
    <h2>2. Before/After dla najlepszego kandydata</h2>
    <iframe src="{before_after_map.name}" title="Before after"></iframe>
  </section>
</body>
</html>
""",
        encoding="utf-8",
    )
    return dashboard_path


def build_summary_payload(result: SimulationResult) -> dict[str, Any]:
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": _round_floats(asdict(result.summary)),
        "new_point": asdict(result.new_point),
        "bbox": asdict(result.bbox),
        "top_areas": [_format_area(area) for area in result.top_areas],
        "note": (
            "Wyniki opisują wyłącznie geograficzną odległość do najbliższego punktu. "
            "Nie uwzględniają populacji, popytu, kosztów ani ograniczeń biznesowych."
        ),
    }


def build_candidate_summary_payload(result: CandidateScanResult) -> dict[str, Any]:
    best = result.top_candidates[0] if result.top_candidates else None
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "bbox": asdict(result.bbox),
        "grid_cells": len(result.grid),
        "candidate_cells": len(result.candidates),
        "existing_points": len(result.points),
        "distance_cap_m": result.distance_cap_m,
        "max_existing_distance_m": result.max_existing_distance_m,
        "score_mode": result.score_mode,
        "urban_proxy_decay_m": result.urban_proxy_decay_m,
        "best_candidate": _format_area(best) if best else None,
        "top_candidates": [_format_area(candidate) for candidate in result.top_candidates],
        "note": (
            "Ranking kandydatów nadal opisuje tylko geograficzną poprawę dystansu do "
            "najbliższego punktu. Nie uwzględnia popytu, kosztów ani ograniczeń biznesowych."
        ),
    }


def build_plotly_map(result: SimulationResult) -> go.Figure:
    grid = result.grid
    points = result.points
    center_lat = (result.bbox.south + result.bbox.north) / 2
    center_lon = (result.bbox.west + result.bbox.east) / 2

    hover_grid = [
        (
            f"Komórka: {row.grid_id}<br>"
            f"Przed: {row.before_distance_m:.0f} m<br>"
            f"Po: {row.after_distance_m:.0f} m<br>"
            f"Poprawa: {row.improvement_m:.0f} m"
        )
        for row in grid.itertuples()
    ]
    hover_points = [
        (
            f"{row.name}<br>"
            f"{row.address or ''}<br>"
            f"{row.location_description or ''}"
        )
        for row in points.itertuples()
    ]

    traces = [
        go.Scattermapbox(
            lat=points["latitude"],
            lon=points["longitude"],
            mode="markers",
            marker={"size": 7, "color": "#2563eb", "opacity": 0.75},
            name="Istniejące punkty InPost",
            text=hover_points,
            hoverinfo="text",
        ),
        go.Scattermapbox(
            lat=[result.new_point.latitude],
            lon=[result.new_point.longitude],
            mode="markers",
            marker={"size": 16, "color": "#dc2626", "symbol": "star"},
            name=result.new_point.label,
            text=[result.new_point.label],
            hoverinfo="text",
        ),
        go.Scattermapbox(
            lat=grid["latitude"],
            lon=grid["longitude"],
            mode="markers",
            marker={
                "size": 8,
                "color": grid["improvement_m"],
                "colorscale": "YlOrRd",
                "colorbar": {"title": "Poprawa [m]"},
                "opacity": 0.72,
            },
            name="Siatka: poprawa",
            text=hover_grid,
            hoverinfo="text",
            visible=True,
        ),
        go.Scattermapbox(
            lat=grid["latitude"],
            lon=grid["longitude"],
            mode="markers",
            marker={
                "size": 8,
                "color": grid["before_distance_m"],
                "colorscale": "Viridis",
                "colorbar": {"title": "Przed [m]"},
                "opacity": 0.72,
            },
            name="Siatka: przed",
            text=hover_grid,
            hoverinfo="text",
            visible=False,
        ),
        go.Scattermapbox(
            lat=grid["latitude"],
            lon=grid["longitude"],
            mode="markers",
            marker={
                "size": 8,
                "color": grid["after_distance_m"],
                "colorscale": "Viridis",
                "colorbar": {"title": "Po [m]"},
                "opacity": 0.72,
            },
            name="Siatka: po",
            text=hover_grid,
            hoverinfo="text",
            visible=False,
        ),
    ]

    top_grid_ids = {area["grid_id"] for area in result.top_areas}
    top_grid = grid[grid["grid_id"].isin(top_grid_ids)]
    traces.append(
        go.Scattermapbox(
            lat=top_grid["latitude"],
            lon=top_grid["longitude"],
            mode="markers",
            marker={"size": 12, "color": "#111827", "symbol": "diamond"},
            name="Największa poprawa",
            text=[
                f"Top obszar<br>Poprawa: {row.improvement_m:.0f} m"
                for row in top_grid.itertuples()
            ],
            hoverinfo="text",
            visible=True,
        )
    )

    fig = go.Figure(data=traces)
    fig.update_layout(
        title="New Point What-If Simulator - dostępność InPost przed/po",
        mapbox={
            "style": "open-street-map",
            "center": {"lat": center_lat, "lon": center_lon},
            "zoom": 11,
        },
        margin={"l": 0, "r": 0, "t": 48, "b": 0},
        legend={"orientation": "h", "y": 0.01, "x": 0.01},
        updatemenus=[
            {
                "type": "buttons",
                "direction": "right",
                "x": 0.01,
                "y": 0.98,
                "xanchor": "left",
                "yanchor": "top",
                "bgcolor": "rgba(255,255,255,0.92)",
                "bordercolor": "#9ca3af",
                "borderwidth": 1,
                "buttons": [
                    {
                        "label": "Poprawa",
                        "method": "update",
                        "args": [{"visible": [True, True, True, False, False, True]}],
                    },
                    {
                        "label": "Przed",
                        "method": "update",
                        "args": [{"visible": [True, True, False, True, False, True]}],
                    },
                    {
                        "label": "Po",
                        "method": "update",
                        "args": [{"visible": [True, True, False, False, True, True]}],
                    },
                ],
            }
        ],
    )
    return fig


def build_candidate_map(result: CandidateScanResult) -> go.Figure:
    candidates = result.candidates
    points = result.points
    top_candidates = candidates.head(min(10, len(candidates)))
    center_lat = (result.bbox.south + result.bbox.north) / 2
    center_lon = (result.bbox.west + result.bbox.east) / 2

    candidate_hover = [
        (
            f"Rank: {row.rank}<br>"
            f"Score: {row.score_m:.0f} m<br>"
            f"Ważona poprawa: {row.weighted_mean_reduction_m:.0f} m<br>"
            f"Surowa średnia poprawa: {row.mean_reduction_m:.0f} m<br>"
            f"Maks. poprawa: {row.max_reduction_m:.0f} m<br>"
            f"Komórki poprawione: {row.improved_cells} ({row.improved_cells_pct:.1f}%)<br>"
            f"Do najbliższego istniejącego: {row.nearest_existing_distance_m:.0f} m<br>"
            f"GPS: {row.latitude:.6f}, {row.longitude:.6f}"
        )
        for row in candidates.itertuples()
    ]
    point_hover = [
        (
            f"{row.name}<br>"
            f"{row.address or ''}<br>"
            f"{row.location_description or ''}"
        )
        for row in points.itertuples()
    ]
    top_hover = [
        (
            f"TOP {row.rank}<br>"
            f"Score: {row.score_m:.0f} m<br>"
            f"Ważona poprawa: {row.weighted_mean_reduction_m:.0f} m<br>"
            f"GPS: {row.latitude:.6f}, {row.longitude:.6f}"
        )
        for row in top_candidates.itertuples()
    ]

    fig = go.Figure(
        data=[
            go.Scattermapbox(
                lat=points["latitude"],
                lon=points["longitude"],
                mode="markers",
                marker={"size": 6, "color": "#2563eb", "opacity": 0.55},
                name="Istniejące punkty InPost",
                text=point_hover,
                hoverinfo="text",
            ),
            go.Scattermapbox(
                lat=candidates["latitude"],
                lon=candidates["longitude"],
                mode="markers",
                marker={
                    "size": 9,
                    "color": candidates["score_m"],
                    "colorscale": "YlOrRd",
                    "colorbar": {"title": "Score [m]"},
                    "opacity": 0.78,
                },
                name="Kandydaci",
                text=candidate_hover,
                hoverinfo="text",
            ),
            go.Scattermapbox(
                lat=top_candidates["latitude"],
                lon=top_candidates["longitude"],
                mode="markers+text",
                marker={"size": 15, "color": "#111827", "symbol": "star"},
                text=[str(int(rank)) for rank in top_candidates["rank"]],
                textposition="top center",
                name="Top kandydaci",
                hovertext=top_hover,
                hoverinfo="text",
            ),
        ]
    )
    fig.update_layout(
        title="Ranking kandydatów na nowy punkt InPost - geograficzna poprawa dostępności",
        mapbox={
            "style": "open-street-map",
            "center": {"lat": center_lat, "lon": center_lon},
            "zoom": 11,
        },
        margin={"l": 0, "r": 0, "t": 48, "b": 0},
        legend={"orientation": "h", "y": 0.01, "x": 0.01},
    )
    return fig


def _round_floats(payload: dict[str, Any]) -> dict[str, Any]:
    rounded = {}
    for key, value in payload.items():
        if isinstance(value, float):
            rounded[key] = round(value, 2)
        else:
            rounded[key] = value
    return rounded


def _format_area(payload: dict[str, Any]) -> dict[str, Any]:
    formatted = {}
    for key, value in payload.items():
        if isinstance(value, float) and key in {"latitude", "longitude"}:
            formatted[key] = round(value, 6)
        elif isinstance(value, float):
            formatted[key] = round(value, 2)
        else:
            formatted[key] = value
    return formatted

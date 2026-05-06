from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from .api import DEFAULT_POINTS_API_URL, InPostApiError, fetch_points, normalize_city_name
from .boundary import BoundaryError, fetch_city_boundary
from .cache import JsonCache
from .candidates import scan_candidate_locations
from .geo import parse_bbox, validate_coordinates
from .geocoding import GeocodingError, geocode_address
from .models import NewPoint
from .presets import bbox_for_city
from .report import write_candidate_report, write_dashboard_index, write_report
from .simulation import run_simulation

app = typer.Typer(
    help="Symulator geograficznego wpływu hipotetycznego nowego punktu InPost.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """New Point What-If Simulator."""


@app.command()
def simulate(
    city: Annotated[
        str,
        typer.Option("--city", help="Miasto pobierane z API InPost."),
    ] = "Kraków",
    new_lat: Annotated[
        float | None,
        typer.Option("--new-lat", help="Szerokość geograficzna hipotetycznego punktu."),
    ] = None,
    new_lon: Annotated[
        float | None,
        typer.Option("--new-lon", help="Długość geograficzna hipotetycznego punktu."),
    ] = None,
    new_address: Annotated[
        str | None,
        typer.Option("--new-address", help="Adres geokodowany przez Nominatim/OpenStreetMap."),
    ] = None,
    bbox: Annotated[
        str | None,
        typer.Option("--bbox", help="Opcjonalny bbox analizy: south,west,north,east."),
    ] = None,
    grid_step_m: Annotated[
        float,
        typer.Option("--grid-step-m", help="Rozmiar oczka siatki w metrach."),
    ] = 500,
    bbox_margin_m: Annotated[
        float,
        typer.Option("--bbox-margin-m", help="Margines dodawany do bbox/obszaru miasta."),
    ] = 0,
    output_dir: Annotated[
        Path,
        typer.Option("--output-dir", help="Katalog na CSV, JSON i mapę HTML."),
    ] = Path("output"),
    cache_dir: Annotated[
        Path,
        typer.Option("--cache-dir", help="Katalog cache odpowiedzi API i geokodowania."),
    ] = Path(".cache"),
    cache_ttl_hours: Annotated[
        int,
        typer.Option("--cache-ttl-hours", help="Czas ważności cache w godzinach."),
    ] = 24,
    force_refresh: Annotated[
        bool,
        typer.Option("--force-refresh", help="Ignoruj cache i pobierz dane ponownie."),
    ] = False,
    city_boundary: Annotated[
        bool,
        typer.Option(
            "--city-boundary/--no-city-boundary",
            help="Przytnij siatkę do poligonu miasta z OpenStreetMap, jeśli jest dostępny.",
        ),
    ] = True,
    api_url: Annotated[
        str,
        typer.Option("--api-url", help="Adres endpointu InPost points API."),
    ] = DEFAULT_POINTS_API_URL,
    top_n: Annotated[
        int,
        typer.Option("--top-n", help="Liczba obszarów z największą poprawą w JSON."),
    ] = 10,
    max_pages: Annotated[
        int | None,
        typer.Option("--max-pages", help="Limit stron API, przydatny tylko do debugowania."),
    ] = None,
) -> None:
    """Uruchom symulację i zapisz raport before/after."""

    cache = JsonCache(cache_dir, ttl_hours=cache_ttl_hours)

    try:
        new_point = _resolve_new_point(
            new_lat=new_lat,
            new_lon=new_lon,
            new_address=new_address,
            cache=cache,
            force_refresh=force_refresh,
        )
        normalized_city = normalize_city_name(city)
        analysis_bbox = parse_bbox(bbox) if bbox else bbox_for_city(normalized_city)
        if analysis_bbox and bbox is None:
            typer.echo(f"Używam preset bbox dla miasta: {normalized_city}")
        boundary_geometry = _load_boundary_geometry(
            city=normalized_city,
            cache=cache,
            force_refresh=force_refresh,
            enabled=city_boundary,
        )

        typer.echo(f"Pobieram punkty InPost dla miasta: {normalized_city}")
        points = fetch_points(
            cache=cache,
            city=normalized_city,
            api_url=api_url,
            force_refresh=force_refresh,
            max_pages=max_pages,
        )

        typer.echo(f"Pobrano użytecznych punktów: {len(points)}")
        result = run_simulation(
            points=points,
            new_point=new_point,
            bbox=analysis_bbox,
            grid_step_m=grid_step_m,
            bbox_margin_m=bbox_margin_m,
            boundary_geometry=boundary_geometry,
            top_n=top_n,
        )
        files = write_report(result, output_dir=output_dir)
    except (ValueError, InPostApiError, GeocodingError) as exc:
        raise typer.Exit(_print_error(exc)) from exc

    summary = result.summary
    typer.echo("")
    typer.echo("Wynik symulacji")
    typer.echo(f"- Komórki siatki: {summary.grid_cells}")
    typer.echo(f"- Istniejące punkty: {summary.existing_points}")
    typer.echo(f"- Średni dystans przed: {summary.mean_before_m:.0f} m")
    typer.echo(f"- Średni dystans po: {summary.mean_after_m:.0f} m")
    typer.echo(f"- Średnia redukcja: {summary.mean_reduction_m:.0f} m")
    typer.echo(f"- Mediana redukcji: {summary.median_reduction_m:.0f} m")
    typer.echo(f"- Maksymalna redukcja: {summary.max_reduction_m:.0f} m")
    typer.echo(
        f"- Nowy punkt najbliższy dla: {summary.new_point_nearest_cells} "
        f"komórek ({summary.new_point_nearest_pct:.1f}%)"
    )
    typer.echo("")
    typer.echo("Zapisano pliki:")
    for label, path in files.items():
        typer.echo(f"- {label}: {path}")


@app.command("scan")
def scan(
    city: Annotated[
        str,
        typer.Option("--city", help="Miasto pobierane z API InPost."),
    ] = "Kraków",
    bbox: Annotated[
        str | None,
        typer.Option("--bbox", help="Opcjonalny bbox analizy: south,west,north,east."),
    ] = None,
    grid_step_m: Annotated[
        float,
        typer.Option("--grid-step-m", help="Rozmiar siatki popytu/testu w metrach."),
    ] = 500,
    candidate_step_m: Annotated[
        float,
        typer.Option("--candidate-step-m", help="Rozmiar siatki kandydatów w metrach."),
    ] = 500,
    min_existing_distance_m: Annotated[
        float,
        typer.Option(
            "--min-existing-distance-m",
            help="Odrzuć kandydatów bliżej niż ten dystans od istniejącego punktu.",
        ),
    ] = 200,
    max_existing_distance_m: Annotated[
        float | None,
        typer.Option(
            "--max-existing-distance-m",
            help=(
                "Odrzuć kandydatów dalej niż ten dystans od istniejącego punktu. "
                "Chroni ranking przed pustymi obrzeżami."
            ),
        ),
    ] = 2_000,
    distance_cap_m: Annotated[
        float | None,
        typer.Option(
            "--distance-cap-m",
            help=(
                "Limit dystansu używany w rankingu kandydatów. "
                "Chroni wynik przed dominacją skrajnych obrzeży."
            ),
        ),
    ] = 2_000,
    score_mode: Annotated[
        str,
        typer.Option(
            "--score-mode",
            help="Sposób rankingu kandydatów: balanced albo raw.",
        ),
    ] = "balanced",
    urban_proxy_decay_m: Annotated[
        float,
        typer.Option(
            "--urban-proxy-decay-m",
            help="Skala spadku wagi komórki wraz z dystansem od istniejącej sieci.",
        ),
    ] = 1_500,
    bbox_margin_m: Annotated[
        float,
        typer.Option("--bbox-margin-m", help="Margines dodawany do bbox/obszaru miasta."),
    ] = 0,
    output_dir: Annotated[
        Path,
        typer.Option("--output-dir", help="Katalog na CSV, JSON i mapę HTML."),
    ] = Path("output"),
    cache_dir: Annotated[
        Path,
        typer.Option("--cache-dir", help="Katalog cache odpowiedzi API."),
    ] = Path(".cache"),
    cache_ttl_hours: Annotated[
        int,
        typer.Option("--cache-ttl-hours", help="Czas ważności cache w godzinach."),
    ] = 24,
    force_refresh: Annotated[
        bool,
        typer.Option("--force-refresh", help="Ignoruj cache i pobierz dane ponownie."),
    ] = False,
    city_boundary: Annotated[
        bool,
        typer.Option(
            "--city-boundary/--no-city-boundary",
            help="Przytnij siatkę do poligonu miasta z OpenStreetMap, jeśli jest dostępny.",
        ),
    ] = True,
    api_url: Annotated[
        str,
        typer.Option("--api-url", help="Adres endpointu InPost points API."),
    ] = DEFAULT_POINTS_API_URL,
    top_n: Annotated[
        int,
        typer.Option("--top-n", help="Liczba kandydatów w podsumowaniu."),
    ] = 10,
    max_pages: Annotated[
        int | None,
        typer.Option("--max-pages", help="Limit stron API, przydatny tylko do debugowania."),
    ] = None,
) -> None:
    """Przeskanuj obszar i znajdź najlepsze kandydatury na nowy punkt."""

    cache = JsonCache(cache_dir, ttl_hours=cache_ttl_hours)

    try:
        normalized_city = normalize_city_name(city)
        analysis_bbox = parse_bbox(bbox) if bbox else bbox_for_city(normalized_city)
        if analysis_bbox and bbox is None:
            typer.echo(f"Używam preset bbox dla miasta: {normalized_city}")
        boundary_geometry = _load_boundary_geometry(
            city=normalized_city,
            cache=cache,
            force_refresh=force_refresh,
            enabled=city_boundary,
        )

        typer.echo(f"Pobieram punkty InPost dla miasta: {normalized_city}")
        points = fetch_points(
            cache=cache,
            city=normalized_city,
            api_url=api_url,
            force_refresh=force_refresh,
            max_pages=max_pages,
        )
        typer.echo(f"Pobrano użytecznych punktów: {len(points)}")

        result = scan_candidate_locations(
            points=points,
            bbox=analysis_bbox,
            grid_step_m=grid_step_m,
            candidate_step_m=candidate_step_m,
            bbox_margin_m=bbox_margin_m,
            min_existing_distance_m=min_existing_distance_m,
            max_existing_distance_m=max_existing_distance_m,
            distance_cap_m=distance_cap_m,
            score_mode=score_mode,
            urban_proxy_decay_m=urban_proxy_decay_m,
            boundary_geometry=boundary_geometry,
            top_n=top_n,
        )
        candidate_files = write_candidate_report(result, output_dir=output_dir)
        files = {f"scan_{label}": path for label, path in candidate_files.items()}

        if result.top_candidates:
            best = result.top_candidates[0]
            best_result = run_simulation(
                points=points,
                new_point=NewPoint(
                    latitude=float(best["latitude"]),
                    longitude=float(best["longitude"]),
                    label=f"Najlepszy kandydat #{best['rank']}",
                ),
                bbox=analysis_bbox,
                grid_step_m=grid_step_m,
                bbox_margin_m=bbox_margin_m,
                boundary_geometry=boundary_geometry,
                top_n=top_n,
            )
            best_files = write_report(
                best_result,
                output_dir=output_dir,
                prefix="krakow_best_candidate_what_if",
            )
            dashboard_path = write_dashboard_index(
                output_dir=output_dir,
                candidate_map=candidate_files["map_html"],
                before_after_map=best_files["map_html"],
                candidate_summary=candidate_files["summary_json"],
                before_after_summary=best_files["summary_json"],
            )
            files.update({f"best_{label}": path for label, path in best_files.items()})
            files["dashboard_html"] = dashboard_path
    except (ValueError, InPostApiError) as exc:
        raise typer.Exit(_print_error(exc)) from exc

    typer.echo("")
    typer.echo("Top kandydaci")
    for candidate in result.top_candidates[: min(top_n, 5)]:
        typer.echo(
            "- "
            f"#{candidate['rank']}: "
            f"{candidate['latitude']:.6f}, {candidate['longitude']:.6f} | "
            f"score {candidate['score_m']:.0f} m | "
            f"ważona poprawa {candidate['weighted_mean_reduction_m']:.0f} m | "
            f"surowa {candidate['mean_reduction_m']:.0f} m | "
            f"max {candidate['max_reduction_m']:.0f} m | "
            f"komórki {candidate['improved_cells']} ({candidate['improved_cells_pct']:.1f}%)"
        )

    if result.top_candidates:
        best = result.top_candidates[0]
        typer.echo("")
        typer.echo("Before/after dla najlepszego kandydata został wygenerowany automatycznie.")
        typer.echo("Ta komenda pozwala ręcznie powtórzyć symulację:")
        typer.echo(
            "inpost-what-if simulate "
            f"--city \"{normalize_city_name(city)}\" "
            f"--new-lat {best['latitude']:.6f} "
            f"--new-lon {best['longitude']:.6f} "
            f"--grid-step-m {grid_step_m}"
            + (f" --bbox \"{bbox}\"" if bbox else "")
        )

    typer.echo("")
    typer.echo("Zapisano pliki:")
    for label, path in files.items():
        typer.echo(f"- {label}: {path}")


def _resolve_new_point(
    *,
    new_lat: float | None,
    new_lon: float | None,
    new_address: str | None,
    cache: JsonCache,
    force_refresh: bool,
) -> NewPoint:
    if new_lat is not None or new_lon is not None:
        if new_lat is None or new_lon is None:
            raise ValueError("Provide both --new-lat and --new-lon, or use --new-address")
        latitude, longitude = validate_coordinates(new_lat, new_lon)
        return NewPoint(latitude=latitude, longitude=longitude, label="Hipotetyczny punkt GPS")

    if new_address:
        latitude, longitude = geocode_address(
            new_address,
            cache=cache,
            force_refresh=force_refresh,
        )
        return NewPoint(latitude=latitude, longitude=longitude, label=new_address)

    raise ValueError("Provide a hypothetical point using GPS (--new-lat/--new-lon) or --new-address")


def _print_error(exc: Exception) -> int:
    typer.secho(f"Błąd: {exc}", fg=typer.colors.RED, err=True)
    return 1


def _load_boundary_geometry(
    *,
    city: str | None,
    cache: JsonCache,
    force_refresh: bool,
    enabled: bool,
) -> dict | None:
    if not enabled or city is None:
        return None
    try:
        geometry = fetch_city_boundary(city, cache=cache, force_refresh=force_refresh)
    except BoundaryError as exc:
        typer.secho(f"Ostrzeżenie: {exc}. Używam prostokątnego bbox.", fg=typer.colors.YELLOW)
        return None

    if geometry is None:
        typer.secho(
            f"Ostrzeżenie: brak poligonu miasta dla {city}. Używam prostokątnego bbox.",
            fg=typer.colors.YELLOW,
        )
        return None

    typer.echo("Przycinam siatkę do poligonu miasta z OpenStreetMap")
    return geometry


if __name__ == "__main__":
    app()

"""CLI interface for Corn-Grand-Model."""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from sem_osc.config import settings
from sem_osc.utils.logging import setup_logging, get_logger
from sem_osc.utils.time import parse_date

app = typer.Typer(
    name="corn-grand-model",
    help="Corn-Grand-Model - Pattern analysis with Sun/Moon cycles",
    add_completion=False,
)

console = Console()
logger = get_logger(__name__)


@app.callback()
def callback() -> None:
    """Initialize the application."""
    setup_logging()
    settings.ensure_dirs()


@app.command()
def init_db(
    db: Optional[Path] = typer.Option(
        None,
        "--db",
        help="Database path (default: from config)",
    ),
) -> None:
    """Initialize the DuckDB database with schema."""
    from sem_osc.storage.duckdb_store import DuckDBStore

    db_path = db or settings.db_path
    console.print(f"[cyan]Initializing database at:[/cyan] {db_path}")

    store = DuckDBStore(db_path)
    store.init_schema()

    console.print("[green]Database initialized successfully![/green]")


@app.command()
def locations(
    search: Optional[str] = typer.Option(None, help="Search locations by name or country"),
) -> None:
    """List available location presets."""
    from sem_osc.utils.locations import location_manager

    if search:
        results = location_manager.search_locations(search)
        console.print(f"[cyan]Search results for '{search}':[/cyan]")
    else:
        results = location_manager._locations
        console.print("[cyan]Available location presets:[/cyan]")

    if not results:
        console.print("[yellow]No locations found[/yellow]")
        return

    table = Table(title="Global Locations")
    table.add_column("Key", style="cyan")
    table.add_column("Name", style="green")
    table.add_column("Country", style="yellow")
    table.add_column("Coordinates", style="blue")

    for key, loc in sorted(results.items()):
        table.add_row(
            key,
            loc.get("name", ""),
            loc.get("country", ""),
            f"({loc.get('lat', 0):.4f}, {loc.get('lon', 0):.4f})",
        )

    console.print(table)


@app.command()
def ingest(
    source: str = typer.Argument(..., help="Data source (nasa-power, nws, noaa-cdo, nasa-eonet, noaa-ncei-ads)"),
    lat: Optional[float] = typer.Option(None, help="Latitude (or use --location)"),
    lon: Optional[float] = typer.Option(None, help="Longitude (or use --location)"),
    location: Optional[str] = typer.Option(None, "--location", "-l", help="Location preset name (e.g., 'washington_dc')"),
    start: str = typer.Option(..., help="Start date (YYYY-MM-DD)"),
    end: str = typer.Option(..., help="End date (YYYY-MM-DD)"),
) -> None:
    """Ingest data from a source.

    You can specify coordinates with --lat and --lon, or use a location preset with --location.

    Examples:
        corn-grand-model ingest nasa-power --location washington_dc --start 2024-01-01 --end 2024-12-31
        corn-grand-model ingest nws --lat 38.9072 --lon -77.0369 --start 2024-01-01 --end 2024-12-31
    """
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.connectors import get_connector
    from sem_osc.utils.locations import location_manager

    # Resolve location
    if location:
        coords = location_manager.get_coordinates(location)
        if not coords:
            console.print(f"[red]Unknown location: {location}[/red]")
            console.print("Use 'corn-grand-model locations' to see available presets")
            raise typer.Exit(1)
        lat, lon = coords
        loc_data = location_manager.get_location(location)
        console.print(f"[cyan]Using location preset: {loc_data.get('name', location)}[/cyan]")
    elif lat is not None and lon is not None:
        pass  # Use provided coordinates
    else:
        console.print("[red]Either --location or both --lat and --lon must be provided[/red]")
        raise typer.Exit(1)

    start_date = parse_date(start)
    end_date = parse_date(end)

    console.print(f"[cyan]Ingesting {source} data[/cyan]")
    console.print(f"Location: ({lat}, {lon})")
    console.print(f"Date range: {start_date} to {end_date}")

    store = DuckDBStore(settings.db_path)
    connector = get_connector(source)

    try:
        records = connector.fetch(lat, lon, start_date, end_date)
        store.insert_observations(source, records)
        console.print(f"[green]Ingested {len(records)} records from {source}[/green]")
    except Exception as e:
        console.print(f"[red]Error ingesting data: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def features(
    action: str = typer.Argument(..., help="Action (build)"),
    lat: float = typer.Option(..., help="Latitude"),
    lon: float = typer.Option(..., help="Longitude"),
    start: Optional[str] = typer.Option(None, help="Start date (YYYY-MM-DD)"),
    end: Optional[str] = typer.Option(None, help="End date (YYYY-MM-DD)"),
) -> None:
    """Build Sun/Moon features from observations."""
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.features.sun_features import compute_sun_features
    from sem_osc.features.moon_features import compute_moon_features
    from sem_osc.features.interactions import compute_interactions
    from sem_osc.features.shock_features import compute_shock_features
    import pandas as pd

    if action != "build":
        console.print(f"[red]Unknown action: {action}[/red]")
        raise typer.Exit(1)

    console.print("[cyan]Building features...[/cyan]")

    store = DuckDBStore(settings.db_path)

    # Get date range from data if not specified
    start_date = parse_date(start) if start else None
    end_date = parse_date(end) if end else None

    try:
        # Compute features
        sun_features = compute_sun_features(start_date, end_date)
        moon_features = compute_moon_features(start_date, end_date)
        interaction_features = compute_interactions(sun_features, moon_features)

        # Compute shock features (initialize with zeros if no observations available)
        try:
            observations = store.get_observations(lat=lat, lon=lon, start_date=start_date, end_date=end_date)
            if len(observations) > 0:
                shock_features = compute_shock_features(store, lat, lon, start_date, end_date)
            else:
                # Create empty shock features dataframe matching the date range
                shock_features = pd.DataFrame({
                    'date': sun_features['date'],
                    'anomaly_temp': 0.0,
                    'precip_spike': 0.0,
                    'shock_index': 0.0
                })
        except Exception as ex:
            console.print(f"[yellow]Warning: Could not compute shock features, using zeros: {ex}[/yellow]")
            # Fallback to zeros if shock computation fails
            shock_features = pd.DataFrame({
                'date': sun_features['date'],
                'anomaly_temp': 0.0,
                'precip_spike': 0.0,
                'shock_index': 0.0
            })

        # Store features
        store.insert_features(lat, lon, sun_features, moon_features, interaction_features, shock_features)

        console.print("[green]Features built successfully![/green]")
    except Exception as e:
        console.print(f"[red]Error building features: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def state(
    action: str = typer.Argument(..., help="Action (run)"),
    a: float = typer.Option(0.92, help="Memory coefficient"),
    b: float = typer.Option(0.30, help="Sun weight"),
    c: float = typer.Option(0.10, help="Moon weight"),
    d: float = typer.Option(0.25, help="Interaction weight"),
    e: float = typer.Option(0.15, help="Shock weight"),
    bias: float = typer.Option(0.0, help="Bias term"),
) -> None:
    """Compute S(t) state with given weights."""
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.model.s_state import compute_state

    if action != "run":
        console.print(f"[red]Unknown action: {action}[/red]")
        raise typer.Exit(1)

    console.print("[cyan]Computing S(t) state...[/cyan]")
    console.print(f"Weights: a={a}, b={b}, c={c}, d={d}, e={e}, bias={bias}")

    store = DuckDBStore(settings.db_path)

    try:
        weights = {"a": a, "b": b, "c": c, "d": d, "e": e, "bias": bias}
        state_series = compute_state(store, weights)

        store.insert_state_series(state_series, weights)

        console.print(f"[green]Computed {len(state_series)} state values![/green]")
    except Exception as e:
        console.print(f"[red]Error computing state: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def fit(
    target: Path = typer.Option(..., help="Path to target CSV file"),
    split: float = typer.Option(0.8, help="Train/test split ratio"),
    ridge: float = typer.Option(1.0, help="Ridge regularization alpha"),
) -> None:
    """Fit weights to an observed state series."""
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.model.fit_weights import fit_weights

    console.print("[cyan]Fitting weights to target series...[/cyan]")
    console.print(f"Target: {target}")
    console.print(f"Split: {split}, Ridge alpha: {ridge}")

    store = DuckDBStore(settings.db_path)

    try:
        weights, metrics = fit_weights(store, target, split, ridge)

        console.print("[green]Weights fitted![/green]")
        table = Table(title="Fitted Weights")
        table.add_column("Parameter", style="cyan")
        table.add_column("Value", style="green")

        for param, value in weights.items():
            table.add_row(param, f"{value:.4f}")

        console.print(table)

        console.print(f"Train R²: {metrics['train_r2']:.4f}")
        console.print(f"Test R²: {metrics['test_r2']:.4f}")

    except Exception as e:
        console.print(f"[red]Error fitting weights: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def forecast(
    horizon: int = typer.Option(90, help="Forecast horizon in days"),
    method: str = typer.Option("prophet", help="Forecast method (prophet, arima)"),
) -> None:
    """Generate forecasts."""
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.model.forecast import generate_forecast

    console.print(f"[cyan]Generating {horizon}-day forecast using {method}...[/cyan]")

    store = DuckDBStore(settings.db_path)

    try:
        forecast_data = generate_forecast(store, horizon, method)

        console.print(f"[green]Forecast generated for {len(forecast_data)} days![/green]")
    except Exception as e:
        console.print(f"[red]Error generating forecast: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def ui() -> None:
    """Launch the Streamlit UI."""
    import subprocess
    import sys

    console.print("[cyan]Launching UI...[/cyan]")

    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "ui/streamlit_app.py",
                "--server.headless",
                "true",
                "--browser.gatherUsageStats",
                "false",
            ],
            check=True,
        )
    except Exception as e:
        console.print(f"[red]Error launching UI: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def export(
    output_dir: Path = typer.Option("./exports", help="Output directory"),
    format: str = typer.Option("csv", help="Export format (csv, parquet, markdown)"),
) -> None:
    """Export data and reports."""
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.viz.report import generate_report

    console.print(f"[cyan]Exporting data to {output_dir}...[/cyan]")

    output_dir.mkdir(parents=True, exist_ok=True)
    store = DuckDBStore(settings.db_path)

    try:
        if format in ["csv", "parquet"]:
            store.export_all(output_dir, format)
            console.print(f"[green]Data exported to {output_dir} as {format}![/green]")

        if format == "markdown":
            report_path = output_dir / "report.md"
            generate_report(store, report_path)
            console.print(f"[green]Report generated at {report_path}![/green]")

    except Exception as e:
        console.print(f"[red]Error exporting: {e}[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# Prediction Registry subcommands
# ---------------------------------------------------------------------------
predictions_app = typer.Typer(
    name="predictions",
    help="Manage advance predictions",
)
app.add_typer(predictions_app)


@predictions_app.command("status")
def predictions_status() -> None:
    """Show current prediction scorecard."""
    from sem_osc.model.predictions import summary_text

    console.print(summary_text())


@predictions_app.command("list")
def predictions_list(
    pending_only: bool = typer.Option(False, "--pending", help="Show only PENDING predictions"),
) -> None:
    """List all predictions."""
    from sem_osc.model.predictions import load_predictions

    preds = load_predictions()
    if pending_only:
        preds = [p for p in preds if p.status == "PENDING"]

    if not preds:
        console.print("[yellow]No predictions found.[/yellow]")
        return

    table = Table(title="Prediction Registry")
    table.add_column("Status", style="bold")
    table.add_column("ID", style="cyan")
    table.add_column("Window", style="green")
    table.add_column("Region", style="yellow")
    table.add_column("Confidence", style="blue")

    status_styles = {
        "PENDING": "[yellow]PENDING[/yellow]",
        "CONFIRMED": "[green]CONFIRMED[/green]",
        "FALSIFIED": "[red]FALSIFIED[/red]",
        "PARTIAL": "[magenta]PARTIAL[/magenta]",
    }

    for p in preds:
        table.add_row(
            status_styles.get(p.status, p.status),
            p.id,
            f"{p.window_start}-{p.window_end}",
            p.region[:50] + ("..." if len(p.region) > 50 else ""),
            p.confidence,
        )

    console.print(table)


@predictions_app.command("add")
def predictions_add(
    pred_id: str = typer.Argument(..., help="Prediction ID (e.g. PRED-003)"),
    model_version: str = typer.Option("v0.3.1", help="Model version"),
    window_start: int = typer.Option(..., help="Start year of prediction window"),
    window_end: int = typer.Option(..., help="End year of prediction window"),
    region: str = typer.Option(..., help="Target region"),
    outcome_variable: str = typer.Option(..., help="Outcome variable to track"),
    threshold: str = typer.Option(..., help="Specific threshold for confirmation"),
    falsification: str = typer.Option(..., help="What would prove this wrong"),
    mechanism: str = typer.Option(..., help="Physical mechanism description"),
    confidence: str = typer.Option("MEDIUM", help="LOW / LOW-MEDIUM / MEDIUM / HIGH"),
    filed_by: str = typer.Option("Sekacorn", help="Filed by"),
) -> None:
    """Add a new advance prediction to the registry."""
    from sem_osc.model.predictions import Prediction, add_prediction

    prediction = Prediction(
        id=pred_id,
        filed_date="",  # set automatically
        model_version=model_version,
        window_start=window_start,
        window_end=window_end,
        region=region,
        outcome_variable=outcome_variable,
        threshold=threshold,
        falsification=falsification,
        mechanism=mechanism,
        confidence=confidence.upper(),
        filed_by=filed_by,
    )

    try:
        add_prediction(prediction)
        console.print(f"[green]Prediction {pred_id} added to registry.[/green]")
    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@predictions_app.command("close")
def predictions_close(
    pred_id: str = typer.Argument(..., help="Prediction ID e.g. PRED-001"),
    status: str = typer.Option(..., help="CONFIRMED / FALSIFIED / PARTIAL"),
    notes: str = typer.Option("", help="Outcome explanation"),
) -> None:
    """Close a prediction with its real-world outcome."""
    from sem_osc.model.predictions import close_prediction

    try:
        close_prediction(pred_id, status.upper(), notes)
        console.print(f"[green]Prediction {pred_id} closed as {status.upper()}.[/green]")
    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# Precursor Detection (Critical Slowing Down)
# ---------------------------------------------------------------------------


@app.command("precursor")
def precursor_detect(
    window: int = typer.Option(20, help="Rolling window size in years"),
    variance_pct: float = typer.Option(
        30.0, "--variance-pct", help="Variance percentile threshold"
    ),
    ac1_pct: float = typer.Option(
        70.0, "--ac1-pct", help="AC1 percentile threshold"
    ),
) -> None:
    """Detect critical slowing down precursor signals in S(t).

    Flags periods of low variance + high persistence that historically
    precede major system transitions.
    """
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.model.precursor import (
        detect_precursor_windows,
        current_csd_status,
    )

    store = DuckDBStore(settings.db_path)
    store.init_schema()

    df = store.get_state_series()
    if len(df) == 0:
        console.print("[yellow]No S(t) data found. Run 'state run' first.[/yellow]")
        raise typer.Exit(1)

    # Extract dates and values
    dates = df["date"].tolist()
    value_col = "s_value" if "s_value" in df.columns else "s"
    s_values = df[value_col].tolist()

    flags = detect_precursor_windows(
        s_values, dates, window, variance_pct, ac1_pct
    )

    if not flags:
        console.print(
            "[yellow]No precursor windows detected with current thresholds.[/yellow]"
        )
        return

    console.print(f"\n[cyan]Precursor windows detected: {len(flags)}[/cyan]\n")

    # Show most recent 10
    table = Table(title="Recent Precursor Flags")
    table.add_column("Date", style="cyan")
    table.add_column("Variance", style="yellow")
    table.add_column("AC1", style="green")
    table.add_column("S(t)", style="blue")

    for f in flags[-10:]:
        table.add_row(
            str(f["date"]),
            f"{f['variance']:.4f}",
            f"{f['ac1']:.4f}",
            f"{f['s_value']:.4f}",
        )
    console.print(table)

    # Show current status
    status = current_csd_status(s_values, dates, window)
    console.print(f"\n[bold]Current status:[/bold] {status['message']}")
    if status.get("warning"):
        console.print(f"[red]{status['warning']}[/red]")


# ---------------------------------------------------------------------------
# Outcome Variable Analysis
# ---------------------------------------------------------------------------
outcomes_app = typer.Typer(
    name="outcomes",
    help="Outcome variable analysis (FAO/ACLED correlation)",
)
app.add_typer(outcomes_app)


@outcomes_app.command("fetch")
def outcomes_fetch(
    source: str = typer.Argument(..., help="Data source: fao | acled"),
    start: int = typer.Option(1990, help="Start year"),
    end: int = typer.Option(2025, help="End year"),
) -> None:
    """Fetch real-world outcome data (FAO food prices or ACLED conflict counts)."""
    if source == "fao":
        from sem_osc.connectors.fao import fetch_fao_fpi, annual_fpi

        monthly = fetch_fao_fpi(start, end)
        annual = annual_fpi(monthly)
        console.print(f"[green]Fetched {len(annual)} years of FAO FPI data.[/green]")

        table = Table(title="FAO FPI (last 5 years)")
        table.add_column("Year", style="cyan")
        table.add_column("FPI", style="green")
        for row in annual[-5:]:
            table.add_row(str(row["year"]), f"{row['fpi']:.1f}")
        console.print(table)

    elif source == "acled":
        from sem_osc.connectors.acled import fetch_acled_annual_counts

        data = fetch_acled_annual_counts(start, end)
        console.print(f"[green]Fetched {len(data)} years of ACLED data.[/green]")

        table = Table(title="ACLED Counts (last 5 years)")
        table.add_column("Year", style="cyan")
        table.add_column("Events", style="green")
        for row in data[-5:]:
            table.add_row(str(row["year"]), str(row["event_count"]))
        console.print(table)

    else:
        console.print(f"[red]Unknown source: {source}. Use 'fao' or 'acled'.[/red]")
        raise typer.Exit(1)


@outcomes_app.command("correlate")
def outcomes_correlate(
    outcome: str = typer.Argument(..., help="Outcome variable: fao | acled"),
    max_lag: int = typer.Option(24, "--max-lag", help="Maximum lag to test"),
) -> None:
    """Run lagged correlation between S(t) and an outcome variable."""
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.outcomes.correlation import lagged_correlation, align_series

    store = DuckDBStore(settings.db_path)
    store.init_schema()

    df = store.get_state_series()
    if len(df) == 0:
        console.print("[yellow]No S(t) data. Run 'state run' first.[/yellow]")
        raise typer.Exit(1)

    # Extract annual S(t) values
    import pandas as pd

    df["date"] = pd.to_datetime(df["date"])
    df["year"] = df["date"].dt.year
    value_col = "s_value" if "s_value" in df.columns else "s"
    annual_s = df.groupby("year")[value_col].mean()
    s_values = annual_s.tolist()
    s_years = annual_s.index.tolist()

    # Load outcome data
    if outcome == "fao":
        from sem_osc.connectors.fao import fetch_fao_fpi, annual_fpi

        monthly = fetch_fao_fpi()
        outcome_data = annual_fpi(monthly)
        outcome_values = [r["fpi"] for r in outcome_data]
        outcome_years = [r["year"] for r in outcome_data]
    elif outcome == "acled":
        from sem_osc.connectors.acled import fetch_acled_annual_counts

        acled_data = fetch_acled_annual_counts()
        outcome_values = [r["event_count"] for r in acled_data]
        outcome_years = [r["year"] for r in acled_data]
    else:
        console.print(f"[red]Unknown outcome: {outcome}[/red]")
        raise typer.Exit(1)

    # Align on common years
    s_aligned, o_aligned = align_series(
        s_values, s_years, outcome_values, outcome_years
    )

    if len(s_aligned) < 5:
        console.print("[yellow]Not enough overlapping data for correlation analysis.[/yellow]")
        raise typer.Exit(1)

    result = lagged_correlation(s_aligned, o_aligned, max_lag)

    console.print(f"\n[bold]S(t) vs {outcome.upper()} correlation analysis:[/bold]")
    console.print(f"  Best lag: {result['best_lag']} periods")
    console.print(f"  Best r:   {result['best_correlation']:.3f}")
    console.print(f"  p-value:  {result['best_p_value']:.4f}")
    console.print(f"  {result['interpretation']}")
    if result.get("warning"):
        console.print(f"\n  [yellow]{result['warning']}[/yellow]")


# ---------------------------------------------------------------------------
# Lag Calibration
# ---------------------------------------------------------------------------
lag_app = typer.Typer(
    name="lag",
    help="Lag calibration and forecasting",
)
app.add_typer(lag_app)


@lag_app.command("calibrate")
def lag_calibrate() -> None:
    """Build lag library from historical confirmed hits."""
    from sem_osc.model.lag_library import build_lag_library, save_lag_library, full_summary

    records = build_lag_library()
    save_lag_library(records)
    console.print(full_summary())


@lag_app.command("forecast")
def lag_forecast(
    s_value: float = typer.Option(..., "--s-value", help="Current S(t) value"),
    threshold: float = typer.Option(1.1, help="Stress threshold"),
) -> None:
    """Generate lag-adjusted forecasts for current S(t) level."""
    from sem_osc.model.lag_library import load_lag_library, lag_adjusted_forecast

    library = load_lag_library()
    forecasts = lag_adjusted_forecast(s_value, threshold, library)
    console.print(f"\n[bold]Lag-adjusted forecasts for S(t)={s_value:.3f}:[/bold]\n")

    for f in forecasts:
        if "message" in f and "outcome_type" not in f:
            console.print(f"  [yellow]{f['message']}[/yellow]")
        else:
            console.print(
                f"  [cyan]{f['outcome_type']:<20}[/cyan] "
                f"median {f['median_lag_years']:.0f}yr "
                f"(range {f['lag_range_years']}yr) "
                f"from {f['n_historical_instances']} instances"
            )

    console.print(
        "\n[dim]Lag estimates from historical climate-stress pathway only. "
        "Politically-driven events not predicted by this model.[/dim]"
    )


@lag_app.command("summary")
def lag_summary() -> None:
    """Show lag library summary statistics."""
    from sem_osc.model.lag_library import full_summary

    console.print(full_summary())


# ---------------------------------------------------------------------------
# Geography Differentiation
# ---------------------------------------------------------------------------
zones_app = typer.Typer(
    name="zones",
    help="Regional climate zone analysis",
)
app.add_typer(zones_app)


@zones_app.command("list")
def zones_list() -> None:
    """List available climate zones and their cities."""
    from sem_osc.config import CLIMATE_ZONES

    table = Table(title="Climate Zones")
    table.add_column("Zone", style="cyan")
    table.add_column("Description", style="green")
    table.add_column("Solar", style="yellow")
    table.add_column("Lunar", style="blue")
    table.add_column("Cities", style="dim")

    for zone_name, config in CLIMATE_ZONES.items():
        table.add_row(
            zone_name,
            config["description"],
            config["solar_sensitivity"],
            config["lunar_sensitivity"],
            ", ".join(config["cities"][:4]) + "...",
        )
    console.print(table)


@zones_app.command("compare")
def zones_compare() -> None:
    """Compare current S(t) across all climate zones."""
    from sem_osc.model.zones import load_zone_results, compare_zones

    results = load_zone_results()
    if not results:
        console.print("[yellow]No zone results found. Compute zone state data first.[/yellow]")
        raise typer.Exit(1)

    comparison = compare_zones(results)
    console.print(f"\n{comparison['interpretation']}\n")

    table = Table(title="Zone Ranking")
    table.add_column("Zone", style="cyan")
    table.add_column("S(t)", style="green")
    table.add_column("Status", style="bold")

    for zone_info in comparison.get("ranked_zones", []):
        table.add_row(
            zone_info["zone"],
            f"{zone_info['current_s']:+.3f}",
            zone_info["status"],
        )
    console.print(table)


@zones_app.command("detect")
def zones_detect(
    lat: float = typer.Option(..., help="Latitude"),
    lon: float = typer.Option(..., help="Longitude"),
) -> None:
    """Detect climate zone for given coordinates."""
    from sem_osc.config import get_zone_for_location, CLIMATE_ZONES

    zone = get_zone_for_location(lat, lon)
    config = CLIMATE_ZONES.get(zone, {})
    console.print(f"[cyan]Detected zone:[/cyan] {zone}")
    console.print(f"  {config.get('description', 'N/A')}")
    console.print(f"  Solar sensitivity: {config.get('solar_sensitivity', 'N/A')}")
    console.print(f"  Lunar sensitivity: {config.get('lunar_sensitivity', 'N/A')}")


# ---------------------------------------------------------------------------
# Synthesis / World State Report subcommands
# ---------------------------------------------------------------------------
report_app = typer.Typer(
    name="report",
    help="Generate World State synthesis reports",
)
app.add_typer(report_app)


@report_app.command("generate")
def report_generate() -> None:
    """Generate a World State Report aggregating all analysis outputs."""
    import math
    from sem_osc.storage.duckdb_store import DuckDBStore
    from sem_osc.model.synthesis import generate_world_state_report, save_report
    from sem_osc.model.zones import load_zone_results, compare_zones
    from sem_osc.model.precursor import current_csd_status
    from sem_osc.model.lag_library import load_lag_library, lag_adjusted_forecast
    from sem_osc.model.predictions import get_scorecard

    setup_logging()
    store = DuckDBStore(settings.db_path)

    state_data = store.get_state_series()
    if len(state_data) == 0:
        console.print(
            "[red]No S(t) data available. Run state computation first.[/red]"
        )
        raise typer.Exit(1)

    value_col = "s_value" if "s_value" in state_data.columns else "state_value"
    s_values = state_data[value_col].tolist()
    dates = state_data["date"].astype(str).tolist()
    current_s = s_values[-1]
    s_mean = sum(s_values) / len(s_values)
    s_std = math.sqrt(
        sum((s - s_mean) ** 2 for s in s_values) / len(s_values)
    )

    # Gather module outputs
    zone_comparison = None
    try:
        zone_results = load_zone_results()
        if zone_results:
            zone_comparison = compare_zones(zone_results)
    except Exception:
        pass

    precursor_status_data = None
    try:
        precursor_status_data = current_csd_status(s_values, dates)
    except Exception:
        pass

    lag_forecasts = None
    try:
        library = load_lag_library()
        threshold = s_mean + 1.5 * s_std if s_std > 0 else 1.1
        lag_forecasts = lag_adjusted_forecast(current_s, threshold, library)
    except Exception:
        pass

    prediction_sc = None
    try:
        prediction_sc = get_scorecard()
    except Exception:
        pass

    report = generate_world_state_report(
        current_s=current_s,
        s_mean=s_mean,
        s_std=s_std,
        zone_comparison=zone_comparison,
        precursor_status=precursor_status_data,
        lag_forecasts=lag_forecasts,
        outcome_correlations=None,
        prediction_scorecard=prediction_sc,
    )

    json_path = save_report(report)
    console.print(f"[green]World State Report generated![/green]")
    console.print(f"  JSON: {json_path}")
    console.print(f"  Status: {report['global_state']['status']}")
    console.print(f"  S(t) = {current_s:+.4f} ({report['global_state']['sigma']:+.2f} sigma)")


@report_app.command("view")
def report_view() -> None:
    """Display the latest World State Report."""
    from sem_osc.model.synthesis import load_latest_report

    setup_logging()
    report = load_latest_report()
    if not report:
        console.print("[yellow]No report found. Run 'report generate' first.[/yellow]")
        raise typer.Exit(1)

    gs = report["global_state"]
    table = Table(title="World State Report", show_header=True)
    table.add_column("Field", style="cyan")
    table.add_column("Value", style="bold")
    table.add_row("Date", report["metadata"]["report_date"])
    table.add_row("Model", report["metadata"]["model_version"])
    table.add_row("S(t)", f"{gs['current_s']:+.4f}")
    table.add_row("Sigma", f"{gs['sigma']:+.2f}")
    table.add_row("Status", gs["status"])
    console.print(table)

    console.print(f"\n[bold]Executive Summary:[/bold]")
    console.print(report["executive_summary"])

    if report.get("zone_breakdown") and report["zone_breakdown"].get("ranked_zones"):
        console.print(f"\n[bold]Zone Breakdown:[/bold]")
        for z in report["zone_breakdown"]["ranked_zones"]:
            console.print(
                f"  {z['zone'].replace('_', ' ').title():<28} "
                f"S={z['current_s']:+.3f}  [{z['status']}]"
            )

    console.print(f"\n[dim]{report['scope_warning']}[/dim]")



if __name__ == "__main__":
    app()

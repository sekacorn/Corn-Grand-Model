"""Report generation utilities."""

from pathlib import Path
from datetime import date

from sem_osc.storage.duckdb_store import DuckDBStore
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def generate_report(store: DuckDBStore, output_path: Path) -> None:
    """Generate a markdown report summarizing the analysis.

    Args:
        store: DuckDB store instance
        output_path: Path to output markdown file
    """
    logger.info(f"Generating report at {output_path}")

    # Get data summaries
    observations = store.get_observations()
    features = store.get_features()
    state_series = store.get_state_series()

    # Build report
    report_lines = [
        "# Corn-Grand-Model Analysis Report",
        "",
        f"Generated: {date.today().isoformat()}",
        "",
        "## Data Summary",
        "",
        f"- **Observations**: {len(observations)} records",
        f"- **Features**: {len(features)} records",
        f"- **State Series**: {len(state_series)} records",
        "",
    ]

    if len(observations) > 0:
        obs_sorted = observations.sort_values("date")
        obs_start = obs_sorted["date"].iloc[0]
        obs_end = obs_sorted["date"].iloc[-1]
        report_lines.extend([
            f"- **Observation Period**: {obs_start} to {obs_end}",
            "",
        ])

    if len(state_series) > 0:
        s_min = state_series["s_value"].min()
        s_max = state_series["s_value"].max()
        s_mean = state_series["s_value"].mean()
        s_std = state_series["s_value"].std()

        report_lines.extend([
            "## State Series Statistics",
            "",
            f"- **Min S(t)**: {s_min:.4f}",
            f"- **Max S(t)**: {s_max:.4f}",
            f"- **Mean S(t)**: {s_mean:.4f}",
            f"- **Std S(t)**: {s_std:.4f}",
            "",
        ])

        # Get weights from latest record
        latest_weights_json = state_series.sort_values("date")["weights_json"].iloc[-1]
        if latest_weights_json:
            import json
            weights = json.loads(latest_weights_json)

            report_lines.extend([
                "## Model Weights",
                "",
                "| Parameter | Value |",
                "|-----------|-------|",
            ])

            for param, value in weights.items():
                report_lines.append(f"| {param} | {value:.4f} |")

            report_lines.append("")

    report_lines.extend([
        "## Features",
        "",
        "### Sun Features",
        "- Seasonal cycle (sin/cos)",
        "- Solar flux proxy (future)",
        "",
        "### Moon Features",
        "- Lunar phase (0-1)",
        "- Lunar cycle (sin/cos)",
        "",
        "### Interactions",
        "- Sun-Moon resonance terms",
        "- Anomaly detection",
        "",
        "## Next Steps",
        "",
        "- [ ] Refine model weights",
        "- [ ] Add more data sources",
        "- [ ] Improve anomaly detection",
        "- [ ] Extend forecast horizon",
        "",
    ])

    # Write report
    with open(output_path, "w") as f:
        f.write("\n".join(report_lines))

    logger.info(f"Report generated at {output_path}")

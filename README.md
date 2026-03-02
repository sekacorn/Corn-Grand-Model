# Corn's Grand Model

**Cascading celestial influence analysis through Sun/Moon cycles, real meteorological data, and 2500 years of historical backtesting.**

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-green.svg)](LICENSE)
[![Tests: 199](https://img.shields.io/badge/tests-199%20passing-brightgreen.svg)]()
[![508 Compliant](https://img.shields.io/badge/508-WCAG%202.1-purple.svg)]()

---

## Overview

Corn's Grand Model is a computational framework that analyzes how solar and lunar cycles cascade through Earth's atmospheric, ecological, and social systems to produce measurable patterns in weather, resource availability, and collective human behavior.

The software ingests real data from NASA and NOAA, computes astronomical features (solar cycles, lunar nodes, Sun-Moon resonance), and produces a composite system state **S(t)** that quantifies periods of systemic stress and ease. A 2500-year backtest (500 BCE -- 2026 CE) achieved an **86% conservative** and **93% generous** hit rate against independently documented historical events.

<p align="center">
  <img src="screenshot-1.jpg" alt="Oscillator Dashboard" width="700"/>
</p>

## Key Features

- **State Equation Engine** -- Computes S(t) from weighted Sun, Moon, interaction, and shock terms with configurable memory coefficient
- **9 Data Connectors** -- NASA POWER, NASA EONET, NOAA NWS/CDO/NCEI, FAO Food Price Index, ACLED conflict data
- **2500-Year Backtest** -- Historical validation from 500 BCE to 2026 CE with scored stress/ease clusters
- **Precursor Detection** -- Critical slowing down signals for early warning of system transitions
- **Climate Zone Analysis** -- Zone-specific S(t) sensitivity across 5 climate regions
- **Outcome Correlation** -- Granger causality testing against food prices and conflict events
- **Lag-Adjusted Forecasting** -- Calibrated outcome delay modeling from S(t) stress spikes
- **Prediction Registry** -- Timestamped advance predictions with falsification criteria
- **World State Reports** -- Integrated synthesis from all analysis modules
- **Interactive Dashboard** -- Multi-page Streamlit UI with maps, charts, and prediction scorecards
- **REST API** -- FastAPI with Swagger docs, rate limiting, and security hardening
- **CLI** -- Full-featured Typer command-line interface
- **508/WCAG 2.1 Compliant** -- High contrast mode, keyboard navigation, screen reader support

## Quick Start

### Local Installation

**Linux / Mac / Git Bash:**

```bash
git clone https://github.com/sekacorn/Corn-Grand-Model.git
cd Corn-Grand-Model
cp .env.example .env        # Edit with your API tokens
./build.sh
./run_local.sh
```

**Windows:**

```batch
git clone https://github.com/sekacorn/Corn-Grand-Model.git
cd Corn-Grand-Model
copy .env.example .env
build.bat
run_local.bat
```

### Docker (Recommended for Production)

```bash
cp .env.example .env        # Edit with your API tokens
./run_docker.sh             # or run_docker.bat on Windows
```

Once running:

| Service       | URL                          |
| ------------- | ---------------------------- |
| Dashboard UI  | http://localhost:8501         |
| API / Swagger | http://localhost:8000/docs    |

## Usage

### CLI Workflow

```bash
# 1. Initialize the database
corn-grand-model init-db

# 2. Ingest meteorological data
corn-grand-model ingest nasa-power --location washington_dc --start 2020-01-01 --end 2024-12-31

# 3. Build astronomical features
corn-grand-model features build --lat 38.9072 --lon -77.0369

# 4. Compute system state S(t)
corn-grand-model state run --a 0.92 --b 0.30 --c 0.10 --d 0.25 --e 0.15 --bias 0
```

### Analysis Modules

```bash
corn-grand-model precursor                           # Critical slowing down detection
corn-grand-model lag calibrate                       # Calibrate outcome delays
corn-grand-model zones compare                       # Compare climate zone sensitivity
corn-grand-model outcomes correlate fao --max-lag 24 # Test against food prices
corn-grand-model predictions evaluate                # Score registered predictions
corn-grand-model report generate                     # Generate World State Report
```

### Dashboard Pages

- **Oscillator** -- S(t) time-series visualization with component breakdown
- **Map** -- Location markers colored by stress level, zone overlays
- **World State** -- Integrated synthesis report
- **Predictions** -- Advance prediction registry and scorecard
- **Validation** -- Outcome correlation analysis with statistical tests

### 100+ Preset Locations

```bash
corn-grand-model locations                   # List all presets
corn-grand-model locations --search "africa" # Search by region
```

## Architecture

```
src/sem_osc/
  api.py              FastAPI server with security middleware
  cli.py              Typer CLI interface
  config.py           Pydantic settings and zone definitions
  connectors/         9 data source integrations (NASA, NOAA, FAO, ACLED)
  features/           Sun/Moon/interaction/shock feature engineering
  model/              S(t) engine, backtest, forecast, precursor, zones, synthesis
  outcomes/           Outcome correlation analysis (Pearson, Granger)
  storage/            DuckDB persistence layer
  viz/                Visualization utilities
ui/
  streamlit_app.py    Multi-page dashboard (508 compliant)
tests/
  14 test files       199 tests covering all modules
```

### The S(t) State Equation

```
S[t] = a * S[t-1] + b * Sun[t] + c * Moon[t] + d * (Sun[t] * Moon[t]) + e * Shock[t] + bias
```

| Parameter | Role                                               |
| --------- | -------------------------------------------------- |
| `a`       | Memory coefficient -- system inertia (0 < a < 1)   |
| `b`       | Solar cycle weight (seasonal, Schwabe, Gleissberg)  |
| `c`       | Lunar cycle weight (nodal 18.6yr, apsidal 8.85yr)  |
| `d`       | Sun-Moon resonance interaction weight               |
| `e`       | Shock injection weight (volcanic, anomalies)        |
| `bias`    | Constant offset                                     |

## Configuration

Copy `.env.example` to `.env` and configure:

| Variable             | Required | Description                          |
| -------------------- | -------- | ------------------------------------ |
| `NOAA_CDO_TOKEN`     | Optional | NOAA Climate Data Online API token   |
| `USER_AGENT`         | Optional | Required by NOAA NWS requests        |
| `ACLED_API_KEY`      | Optional | Armed conflict data access           |
| `ACLED_EMAIL`        | Optional | ACLED account email                  |
| `DB_PATH`            | No       | DuckDB file path (default: `./data/patterns.duckdb`) |
| `API_HOST`           | No       | API bind address (default: `127.0.0.1`) |
| `API_PORT`           | No       | API port (default: `8000`)           |
| `CACHE_TTL_HOURS`    | No       | API response cache lifetime (default: `24`) |
| `LOG_LEVEL`          | No       | Logging level (default: `INFO`)      |

NASA POWER, NASA EONET, and NOAA NCEI do not require API tokens.

## Data Sources

| Source       | Data                              | Auth Required     |
| ------------ | --------------------------------- | ----------------- |
| NASA POWER   | Temperature, humidity, wind, precipitation | None       |
| NASA EONET   | Volcanoes, floods, fires, storms  | None              |
| NOAA NWS     | Current weather observations      | User-Agent header |
| NOAA CDO     | Historical climate records        | API token         |
| NOAA NCEI    | Temperature, precipitation, pressure | Optional       |
| FAO          | Food Price Index                  | None              |
| ACLED        | Armed conflict events             | API key + email   |

## Testing

```bash
# Run all 199 tests
pytest

# With coverage report
pytest --cov=src/sem_osc --cov-report=html

# Skip slow integration tests
pytest -m "not slow"

# Run specific module
pytest tests/test_predictions.py
```

## Docker

```bash
docker-compose up -d          # Start API + UI services
docker-compose logs -f        # Stream logs
docker-compose ps             # Check status
docker-compose down           # Stop services
```

Services: `corn-grand-model-api` (port 8000) and `corn-grand-model-ui` (port 8501) on a shared bridge network. The UI waits for the API health check before starting.

## Tech Stack

| Layer           | Technology                                       |
| --------------- | ------------------------------------------------ |
| Language        | Python 3.12+                                     |
| API             | FastAPI, Uvicorn                                 |
| CLI             | Typer, Rich                                      |
| Dashboard       | Streamlit, Plotly, PyDeck                        |
| Database        | DuckDB                                           |
| Data Processing | Pandas, Polars, PyArrow                          |
| Forecasting     | Prophet, scikit-learn, statsmodels               |
| HTTP Client     | httpx (async)                                    |
| Config          | Pydantic Settings, python-dotenv                 |
| Containerization| Docker, Docker Compose                           |
| Testing         | Pytest, pytest-cov, pytest-mock                  |
| Code Quality    | Black, Ruff, MyPy                                |

## Documentation

| Document                          | Description                                      |
| --------------------------------- | ------------------------------------------------ |
| [Whitepaper.md](Whitepaper.md)    | Full theoretical framework and backtest results   |
| [QUICKSTART.md](QUICKSTART.md)    | Step-by-step getting started guide               |
| [PREDICTIONS.md](PREDICTIONS.md)  | Active prediction registry with scoring rules    |
| [.env.example](.env.example)      | Configuration template with inline docs          |
| `/docs` endpoint                  | Interactive Swagger API documentation             |

## Screenshots

<p align="center">
  <img src="screenshot-2.jpg" alt="Map View" width="700"/>
</p>

<p align="center">
  <img src="screenshot-3.jpg" alt="Analysis View" width="700"/>
</p>

## License

[Apache License 2.0](LICENSE)

## Author

**Sekacorn** -- [github.com/sekacorn](https://github.com/sekacorn)

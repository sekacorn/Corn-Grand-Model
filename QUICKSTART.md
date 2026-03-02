# Quick Start Guide

This guide will help you get started with Corn-Grand-Model quickly.

Primary CLI command: `corn-grand-model`
Legacy alias still supported: `sem-osc`

## Installation Options

### Option 1: Local Installation (Recommended for Development)

**Linux / Mac / Git Bash:**
```bash
./build.sh
./run_local.sh
```

**Windows:**
```batch
build.bat
run_local.bat
```

### Option 2: Docker (Recommended for Production)

**Linux / Mac / Git Bash:**
```bash
./run_docker.sh
```

**Windows:**
```batch
run_docker.bat
```

## Basic Workflow

Once the application is running, follow these steps:

### 1. Initialize Database

The run scripts automatically initialize the database, but you can do it manually:

```bash
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate.bat  # Windows

corn-grand-model init-db
```

### 2. Ingest Data

Fetch meteorological data for a location:

```bash
# Using a preset location
corn-grand-model ingest nasa-power --location washington_dc --start 2020-01-01 --end 2024-12-31

# Or using coordinates
corn-grand-model ingest nasa-power --lat 38.9072 --lon -77.0369 --start 2020-01-01 --end 2024-12-31
```

### 3. Build Features

Compute Sun/Moon features:

```bash
corn-grand-model features build --lat 38.9072 --lon -77.0369
```

### 4. Compute State

Run the state model:

```bash
corn-grand-model state run --a 0.92 --b 0.30 --c 0.10 --d 0.25 --e 0.15 --bias 0
```

### 5. View Results

The Streamlit UI should already be running. Access it at http://localhost:8501
The API should be available at http://localhost:8000/docs

Use the sidebar page selector:

- `Oscillator`: ingest -> build features -> run state -> load oscillation chart
- `Map`: view location markers colored by latest S(t), climate zone analysis
- `World State`: integrated synthesis report from all modules
- `Predictions`: advance prediction registry with scorecard
- `Validation`: outcome variable correlation analysis

UI title:

- `Corn's Grand Model:`
- `Oscillator`

## Analysis Commands

After computing S(t) with the core workflow above, the six analysis modules provide deeper capabilities:

### Precursor Detection

Check for Critical Slowing Down signals that precede system transitions:

```bash
corn-grand-model precursor
```

### Lag-Adjusted Forecasts

View how long after an S(t) stress spike historical outcomes typically manifest:

```bash
corn-grand-model lag calibrate
corn-grand-model lag forecast --s-value 1.5
corn-grand-model lag summary
```

### Climate Zones

Analyze regional differences in S(t) sensitivity:

```bash
corn-grand-model zones list
corn-grand-model zones compare
corn-grand-model zones detect --lat 25.0 --lon 30.0
```

### Outcome Correlation

Test S(t) against real-world outcome variables:

```bash
corn-grand-model outcomes fetch fao
corn-grand-model outcomes correlate fao --max-lag 24
```

### Prediction Registry

Manage and evaluate advance predictions:

```bash
corn-grand-model predictions status
corn-grand-model predictions list
corn-grand-model predictions evaluate
```

### World State Report

Generate the integrated synthesis report:

```bash
corn-grand-model report generate
corn-grand-model report view
```

## Available Locations

List all preset locations:

```bash
corn-grand-model locations
```

Search for specific locations:

```bash
corn-grand-model locations --search "united states"
corn-grand-model locations --search "africa"
```

## Running Tests

```bash
# Activate virtual environment
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate.bat  # Windows

# Run all tests (199 tests)
pytest

# Run with coverage
pytest --cov=src/sem_osc --cov-report=html

# Run only module tests
pytest tests/test_predictions.py tests/test_evaluation.py tests/test_precursor.py tests/test_outcomes.py tests/test_lag_library.py tests/test_zones.py tests/test_synthesis.py
```

## Docker Commands

```bash
# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Restart services
docker-compose restart

# Check status
docker-compose ps
```

## Troubleshooting

**"No features found"**
- Run `corn-grand-model features build` first

**"No state series found"**
- Run `corn-grand-model state run` after building features

**"State run failed: 404 ... /state/run"**
- Run `corn-grand-model features build` for the selected location/date range, then run state again

**"Latitude/Longitude missing. Choose a valid location first."**
- In preset mode, pick a valid preset location (for example `washington_dc`)
- In coordinates mode, provide both latitude and longitude

**"No zone results found"**
- Compute zone state data first by running the oscillator workflow for locations in the desired zone

**"No report generated yet"**
- Run `corn-grand-model report generate` after computing S(t)

**Database locked**
- Close any other connections and try again

**Port already in use**
- Stop other services using ports 8501 or 8000
- Or modify the ports in docker-compose.yml

## Next Steps

- Explore different locations and time periods
- Experiment with weight combinations
- Check precursor status for early warning signals (`corn-grand-model precursor`)
- Compare regional stress across climate zones (`corn-grand-model zones compare`)
- Generate a World State Report (`corn-grand-model report generate`)
- Review the prediction registry (`corn-grand-model predictions status`)
- Run correlation analysis against FAO food prices (`corn-grand-model outcomes correlate fao`)
- Export data for further analysis

## Resources

- Full documentation: README.md
- White paper: Whitepaper.md
- Prediction registry: PREDICTIONS.md
- Version history: CHANGELOG.md
- API documentation: http://localhost:8000/docs (when running)

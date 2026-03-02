-- Corn-Grand-Model Database Schema

-- Raw API request log
CREATE TABLE IF NOT EXISTS raw_requests (
    id INTEGER PRIMARY KEY,
    source VARCHAR NOT NULL,
    url VARCHAR NOT NULL,
    params_json VARCHAR,
    fetched_at TIMESTAMP NOT NULL,
    status INTEGER NOT NULL,
    body_json VARCHAR,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Daily observations from various sources
CREATE TABLE IF NOT EXISTS observations_daily (
    date DATE NOT NULL,
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL,
    temp_c DOUBLE,
    precip_mm DOUBLE,
    wind_mps DOUBLE,
    humidity DOUBLE,
    pressure_hpa DOUBLE,
    source VARCHAR NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (date, lat, lon, source)
);

-- NASA POWER daily meteorological data
CREATE TABLE IF NOT EXISTS nasa_power_daily (
    date DATE NOT NULL,
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL,
    t2m DOUBLE,           -- Temperature at 2 meters
    rh2m DOUBLE,          -- Relative humidity at 2 meters
    ws10m DOUBLE,         -- Wind speed at 10 meters
    allsky_sfc_sw_dwn DOUBLE,  -- All-sky surface shortwave downward irradiance
    prectotcorr DOUBLE,   -- Precipitation corrected
    ps DOUBLE,            -- Surface pressure
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (date, lat, lon)
);

-- Derived Sun/Moon features
CREATE TABLE IF NOT EXISTS derived_features (
    date DATE NOT NULL,
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL,

    -- Sun features
    day_of_year INTEGER,
    sun_season_sin DOUBLE,
    sun_season_cos DOUBLE,
    sun_solar_proxy DOUBLE,

    -- Moon features
    moon_age_days DOUBLE,
    moon_phase DOUBLE,       -- 0..1 (0=new, 0.5=full)
    moon_cycle_sin DOUBLE,
    moon_cycle_cos DOUBLE,

    -- Interactions
    interaction_1 DOUBLE,    -- sun_season_sin * moon_cycle_sin
    interaction_2 DOUBLE,    -- sun_season_sin * moon_phase
    interaction_3 DOUBLE,    -- sun_season_cos * moon_cycle_cos

    -- Anomalies and shocks
    anomaly_temp DOUBLE,     -- z-score of temperature
    precip_spike DOUBLE,     -- precipitation anomaly
    shock_index DOUBLE,      -- combined shock measure

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (date, lat, lon)
);

-- Computed state series S(t)
CREATE TABLE IF NOT EXISTS state_series (
    date DATE NOT NULL,
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL,
    s_value DOUBLE NOT NULL,
    s_components_json VARCHAR,  -- JSON with component contributions
    model_version VARCHAR,
    weights_json VARCHAR,        -- JSON with a,b,c,d,e,bias
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (date, lat, lon, model_version)
);

-- Forecasts
CREATE TABLE IF NOT EXISTS forecasts (
    date DATE NOT NULL,
    lat DOUBLE NOT NULL,
    lon DOUBLE NOT NULL,
    forecast_date DATE NOT NULL,  -- Date the forecast was made
    s_forecast DOUBLE NOT NULL,
    s_lower DOUBLE,
    s_upper DOUBLE,
    method VARCHAR NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (date, lat, lon, forecast_date, method)
);

-- Create indices for common queries
CREATE INDEX IF NOT EXISTS idx_obs_date ON observations_daily(date);
CREATE INDEX IF NOT EXISTS idx_obs_location ON observations_daily(lat, lon);
CREATE INDEX IF NOT EXISTS idx_nasa_date ON nasa_power_daily(date);
CREATE INDEX IF NOT EXISTS idx_features_date ON derived_features(date);
CREATE INDEX IF NOT EXISTS idx_state_date ON state_series(date);

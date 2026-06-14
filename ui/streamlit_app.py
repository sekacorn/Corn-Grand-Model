
"""Streamlit UI for Corn-Grand-Model."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import pydeck as pdk

from sem_osc.config import settings
from sem_osc.utils.locations import location_manager


st.set_page_config(
    page_title="Corn's Grand Model | Observatory",
    page_icon="◉",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _apply_accessibility_styles(high_contrast: bool, font_scale: int) -> None:
    """Apply global visual accessibility styles for keyboard and contrast."""
    bg = "#050506" if high_contrast else "#0a0a0b"
    surface = "#0e0e0f" if high_contrast else "#131314"
    surface_high = "#18181a" if high_contrast else "#1c1b1c"
    fg = "#ffffff" if high_contrast else "#e5e2e3"
    muted = "#d4ddd7" if high_contrast else "#9eaaa2"
    accent = "#6ffbbe" if high_contrast else "#4edea3"
    accent_strong = "#10b981"
    border = "#647168" if high_contrast else "#2d3932"
    input_bg = "#030304"

    st.markdown(
        f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {{
  --void: {bg};
  --surface: {surface};
  --surface-high: {surface_high};
  --ink: {fg};
  --muted: {muted};
  --signal: {accent};
  --signal-strong: {accent_strong};
  --line: {border};
}}

html, body, [data-testid="stAppViewContainer"] {{
  background:
    radial-gradient(circle at 70% -20%, rgba(78, 222, 163, 0.08), transparent 35%),
    linear-gradient(180deg, {bg} 0%, #090a0a 100%);
  color: var(--ink);
  font-size: {font_scale}%;
  font-family: "Geist", sans-serif;
}}

[data-testid="stAppViewContainer"]::before {{
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  opacity: 0.12;
  background-image:
    linear-gradient(rgba(255,255,255,.018) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,.018) 1px, transparent 1px);
  background-size: 40px 40px;
}}

[data-testid="stMainBlockContainer"] {{
  max-width: 1440px;
  padding: 2.25rem 2.5rem 5rem;
}}
[data-testid="stHeader"] {{
  background: transparent !important;
}}
[data-testid="stToolbar"] {{
  visibility: hidden;
}}
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapsedControl"] {{
  visibility: visible !important;
}}
[data-testid="stExpandSidebarButton"] {{
  color: var(--signal) !important;
  background: rgba(14,14,15,.88) !important;
  border: 1px solid var(--line) !important;
  border-radius: 4px !important;
}}
[data-testid="stDecoration"] {{
  display: none;
}}

.skip-link {{
  position: fixed;
  top: .5rem;
  left: .5rem;
  z-index: 999999;
  transform: translateY(-180%);
  padding: .65rem .85rem;
  color: #002113 !important;
  background: var(--signal);
  border-radius: 4px;
  font: 700 .75rem/1 "JetBrains Mono", monospace;
  letter-spacing: .06em;
  text-transform: uppercase;
}}
.skip-link:focus {{
  transform: translateY(0);
}}

h1, h2, h3, h4, h5, h6, p, label, span, div {{
  font-family: "Geist", sans-serif;
}}
h1 {{
  color: var(--ink) !important;
  font-size: clamp(2rem, 4vw, 3.25rem) !important;
  letter-spacing: -0.045em !important;
  line-height: 1.05 !important;
}}
h2, h3 {{
  color: var(--ink) !important;
  letter-spacing: -0.025em !important;
}}
h2 {{
  margin-top: 2.5rem !important;
  padding-top: 1rem !important;
  border-top: 1px solid rgba(255,255,255,.07);
}}
p, label, [data-testid="stCaptionContainer"] {{
  color: var(--muted) !important;
}}
code, pre, [data-testid="stMetricValue"], [data-testid="stMetricDelta"],
[data-testid="stDataFrame"], [data-testid="stCaptionContainer"],
input, textarea {{
  font-family: "JetBrains Mono", monospace !important;
}}

a, button, [role="button"], input, select, textarea {{
  outline-offset: 3px;
}}
a:focus, button:focus, [role="button"]:focus, input:focus, select:focus, textarea:focus {{
  outline: 3px solid {accent} !important;
  box-shadow: none !important;
}}
*:focus-visible {{
  outline: 3px solid {accent} !important;
  outline-offset: 3px !important;
  box-shadow: none !important;
}}

.stButton > button, [data-testid="baseButton-secondary"], [data-testid="baseButton-primary"] {{
  color: var(--signal) !important;
  background: rgba(78,222,163,.045) !important;
  border: 1px solid rgba(78,222,163,.48) !important;
  border-radius: 4px !important;
  min-height: 2.75rem;
  font-family: "JetBrains Mono", monospace !important;
  font-size: .76rem !important;
  font-weight: 700 !important;
  letter-spacing: .08em;
  text-transform: uppercase;
}}
.stButton > button:hover, [data-testid="baseButton-secondary"]:hover,
[data-testid="baseButton-primary"]:hover, .stDownloadButton > button:hover {{
  color: #002113 !important;
  background: var(--signal) !important;
  border-color: var(--signal) !important;
}}

.stDownloadButton > button, [data-testid="stDownloadButton"] > button {{
  color: var(--signal) !important;
  background: transparent !important;
  border: 1px solid rgba(78,222,163,.35) !important;
  border-radius: 4px !important;
  font-family: "JetBrains Mono", monospace !important;
  text-transform: uppercase;
  letter-spacing: .06em;
}}

[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #151617 0%, #101112 100%) !important;
  border-right: 1px solid var(--line);
  --text-color: var(--ink) !important;
  --secondary-text-color: var(--muted) !important;
}}
[data-testid="stSidebar"], [data-testid="stSidebar"] * {{
  color: var(--ink) !important;
  -webkit-text-fill-color: var(--ink) !important;
}}
[data-testid="stSidebar"] > div:first-child {{
  padding-top: 1.8rem;
}}
[data-testid="stSidebar"] h1 {{
  color: var(--signal) !important;
  font-family: "JetBrains Mono", monospace !important;
  font-size: 1.65rem !important;
  letter-spacing: -.08em !important;
}}
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {{
  color: var(--muted) !important;
  font-family: "JetBrains Mono", monospace !important;
  font-size: .7rem !important;
  letter-spacing: .14em !important;
  text-transform: uppercase;
  border: 0 !important;
}}
[data-testid="stSidebar"] input,
[data-testid="stSidebar"] textarea {{
  background: {input_bg} !important;
  border: 1px solid var(--line) !important;
}}
[data-testid="stSidebar"] [data-baseweb="select"] > div {{
  background: {input_bg} !important;
  border: 1px solid var(--line) !important;
}}
[data-testid="stSidebar"] [role="radiogroup"] {{
  gap: .25rem;
}}
[data-testid="stSidebar"] [role="radiogroup"] label {{
  padding: .62rem .7rem !important;
  border-radius: 4px;
  border-right: 2px solid transparent;
}}
[data-testid="stSidebar"] input[type="radio"] {{
  accent-color: var(--signal) !important;
}}
[data-testid="stSidebar"] [role="radio"] {{
  border-color: var(--line) !important;
}}
[data-testid="stSidebar"] [role="radio"][aria-checked="true"] {{
  background-color: var(--signal) !important;
  border-color: var(--signal) !important;
}}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{
  background: rgba(78,222,163,.08) !important;
  border-right-color: var(--signal);
}}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {{
  color: var(--signal) !important;
  -webkit-text-fill-color: var(--signal) !important;
}}

[data-testid="stMetric"] {{
  min-height: 112px;
  padding: 1rem 1.1rem;
  background: linear-gradient(145deg, rgba(28,28,31,.72), rgba(14,14,15,.78));
  border: 1px solid rgba(255,255,255,.075);
  border-radius: 8px;
  backdrop-filter: blur(12px);
}}
[data-testid="stMetricLabel"] p {{
  color: var(--muted) !important;
  font-family: "JetBrains Mono", monospace !important;
  font-size: .68rem !important;
  letter-spacing: .08em;
  text-transform: uppercase;
}}
[data-testid="stMetricValue"] {{
  color: var(--signal) !important;
  font-size: 1.65rem !important;
}}

[data-testid="stExpander"], [data-testid="stDataFrame"], [data-testid="stTable"],
[data-testid="stPlotlyChart"], [data-testid="stDeckGlJsonChart"] {{
  background: rgba(28,28,31,.58);
  border: 1px solid rgba(255,255,255,.075);
  border-radius: 8px;
  overflow: hidden;
  backdrop-filter: blur(12px);
}}

[data-testid="stAlert"] {{
  background: rgba(28,28,31,.72) !important;
  border: 1px solid var(--line) !important;
  border-radius: 4px !important;
}}

[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input, [data-baseweb="select"] > div {{
  color: var(--ink) !important;
  -webkit-text-fill-color: var(--ink) !important;
  background: {input_bg} !important;
  border-color: var(--line) !important;
  border-radius: 4px !important;
}}
[data-testid="stNumberInputStepDown"],
[data-testid="stNumberInputStepUp"] {{
  display: none !important;
}}

[data-testid="stTabs"] [role="tab"] {{
  color: var(--muted) !important;
  font-family: "JetBrains Mono", monospace !important;
  font-size: .72rem !important;
  font-weight: 600;
  letter-spacing: .06em;
  text-transform: uppercase;
}}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{
  color: var(--signal) !important;
  border-bottom: 2px solid var(--signal) !important;
}}

hr {{
  border-color: rgba(255,255,255,.07) !important;
}}

.observatory-kicker {{
  color: var(--signal);
  font: 600 .72rem/1.4 "JetBrains Mono", monospace;
  letter-spacing: .18em;
  text-transform: uppercase;
}}
.sidebar-section {{
  margin: 2rem 0 .7rem;
  color: var(--muted);
  font: 600 .7rem/1.4 "JetBrains Mono", monospace;
  letter-spacing: .14em;
  text-transform: uppercase;
}}
.observatory-title {{
  display: block;
  margin: .45rem 0 .35rem;
  color: var(--ink);
  font: 700 clamp(2rem, 4vw, 3.25rem)/1.05 "Geist", sans-serif;
  letter-spacing: -.045em;
}}
.observatory-deck {{
  max-width: 780px;
  margin: 0 0 1.6rem;
  color: var(--muted);
  font-size: 1rem;
}}
.telemetry-strip {{
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: .75rem 1.5rem;
  margin: 0 0 1.75rem;
  padding: .65rem .85rem;
  color: var(--muted);
  background: rgba(14,14,15,.72);
  border: 1px solid rgba(255,255,255,.07);
  border-radius: 4px;
  font: 500 .65rem/1.4 "JetBrains Mono", monospace;
  letter-spacing: .05em;
  text-transform: uppercase;
}}
.signal-dot {{
  display: inline-block;
  width: .42rem;
  height: .42rem;
  margin-right: .4rem;
  border-radius: 50%;
  background: var(--signal);
  box-shadow: 0 0 12px rgba(78,222,163,.75);
}}

@media (max-width: 800px) {{
  [data-testid="stMainBlockContainer"] {{
    padding: 1.25rem 1rem 4rem;
  }}
  .telemetry-strip {{
    display: block;
  }}
  .telemetry-strip span {{
    display: block;
    margin: .35rem 0;
  }}
}}
</style>
        """,
        unsafe_allow_html=True,
    )


def _render_page_header(kicker: str, title: str, description: str) -> None:
    """Render a consistent observatory masthead."""
    source_label = "Demonstration Dataset" if settings.mock_data else "NASA + NOAA"
    coverage_label = "8 mock nodes" if settings.mock_data else "153 nodes"
    mode_label = "Demo mode" if settings.mock_data else "Uplink: active"
    st.markdown(
        f"""
<div id="primary-content" tabindex="-1">
<div class="observatory-kicker">{kicker}</div>
<h1 class="observatory-title">{title}</h1>
<p class="observatory-deck">{description}</p>
<div class="telemetry-strip">
  <span><i class="signal-dot"></i>{mode_label}</span>
  <span>Model: S(t) / v0.3.1</span>
  <span>Sources: {source_label}</span>
  <span>Coverage: {coverage_label}</span>
</div>
</div>
        """,
        unsafe_allow_html=True,
    )


def _style_plotly(fig: go.Figure) -> None:
    """Apply the shared scientific-noir chart treatment."""
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(5,5,6,0.72)",
        font={"family": "JetBrains Mono", "color": "#bbcabf", "size": 11},
        title_font={"family": "Geist", "color": "#e5e2e3", "size": 18},
        legend={"bgcolor": "rgba(0,0,0,0)"},
        margin={"l": 48, "r": 24, "t": 56, "b": 44},
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.06)", zerolinecolor="rgba(255,255,255,0.1)")
    fig.update_yaxes(gridcolor="rgba(255,255,255,0.06)", zerolinecolor="rgba(255,255,255,0.1)")


def _section_heading(text: str) -> None:
    """Render a logical second-level page section heading."""
    st.markdown(f"## {text}")


SOURCE_LABELS = {
    "nasa-power": "NASA POWER Meteorological Observations",
    "nws": "NOAA National Weather Service",
    "nasa-eonet": "NASA Earth Observatory Natural Events",
    "noaa-cdo": "NOAA Climate Data Online",
    "noaa-ncei-ads": "NOAA NCEI Archive",
    "mock-observatory": "Demonstration Climate Dataset",
}

VALUE_LABELS = {
    "arid_semiarid": "Arid / Semi-Arid",
    "tropical_monsoon": "Tropical Monsoon",
    "temperate_continental": "Temperate Continental",
    "tropical_island_coastal": "Tropical Island / Coastal",
    "temperate_maritime": "Temperate Maritime",
    "food_price": "Food Price Index",
    "conflict": "Conflict Events",
    "migration": "Population Displacement",
    "crop_yield": "Crop Yield",
    "overall": "Overall System State",
    "shock": "Meteorological Shock",
    "sun": "Solar Signal",
    "moon": "Lunar Signal",
    "interaction": "Solar-Lunar Interaction",
    "memory": "System Memory",
}

TERM_LABELS = {
    "date": "Date",
    "key": "Location ID",
    "name": "Location",
    "country": "Country",
    "lat": "Latitude (degrees)",
    "lon": "Longitude (degrees)",
    "s_value": "System State S(t)",
    "s": "System State S(t)",
    "state_value": "System State S(t)",
    "band": "Relative State Band",
    "zone": "Climate Zone",
    "current_s": "Current System State S(t)",
    "status": "System Status",
    "source": "Data Source",
    "temp_c": "Air Temperature (deg C)",
    "temperature": "Air Temperature (deg C)",
    "precip_mm": "Daily Precipitation (mm)",
    "wind_mps": "Wind Speed (m/s)",
    "wind_speed": "Wind Speed (m/s)",
    "humidity": "Relative Humidity (%)",
    "pressure_hpa": "Surface Pressure (hPa)",
    "sun_season_sin": "Seasonal Solar Cycle (sine)",
    "sun_season_cos": "Seasonal Solar Cycle (cosine)",
    "sun_solar_proxy": "Solar Activity Proxy",
    "moon_age_days": "Lunar Age (days)",
    "moon_phase": "Lunar Phase (0-1)",
    "moon_cycle_sin": "Lunar Cycle (sine)",
    "moon_cycle_cos": "Lunar Cycle (cosine)",
    "interaction_1": "Solar-Lunar Interaction",
    "interaction_2": "Season-Lunar Phase Interaction",
    "interaction_3": "Solar-Lunar Alignment",
    "anomaly_temp": "Temperature Anomaly (standard deviations)",
    "precip_spike": "Precipitation Anomaly",
    "shock_index": "Meteorological Shock Index",
    "lag": "Lag (years)",
    "correlation": "Pearson Correlation (r)",
    "p_value": "Statistical Significance (p-value)",
    "n": "Paired Observations",
    "value": "Signal Value",
}

TECHNICAL_COLUMNS = {
    "created_at",
    "model_version",
    "weights_json",
    "s_components_json",
    "r",
    "g",
    "b",
    "radius",
}


def _humanize(value: Any) -> str:
    """Convert an internal identifier into a readable scientific label."""
    if value is None:
        return "Not available"
    text = str(value)
    if text in SOURCE_LABELS:
        return SOURCE_LABELS[text]
    if text in VALUE_LABELS:
        return VALUE_LABELS[text]
    return text.replace("_", " ").replace("-", " ").title()


def _humanize_text(text: str) -> str:
    """Replace internal identifiers embedded in narrative text."""
    result = text
    for identifier, label in VALUE_LABELS.items():
        result = result.replace(identifier, label)
    return result


def _scientist_table(df: pd.DataFrame, *, key: str, hide: set[str] | None = None) -> None:
    """Show a curated scientific table while preserving raw data for download."""
    if df.empty:
        st.info("No observations are available for this selection.")
        return
    display = df.copy()
    hidden = TECHNICAL_COLUMNS | {"key"} | (hide or set())
    display = display.drop(columns=[c for c in hidden if c in display.columns], errors="ignore")
    for column in ("zone", "source"):
        if column in display.columns:
            display[column] = display[column].map(_humanize)
    display = display.rename(columns={c: TERM_LABELS.get(c, _humanize(c)) for c in display.columns})
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.download_button(
        "Download complete research dataset (CSV)",
        data=df.to_csv(index=False),
        file_name=f"{key}_complete_dataset.csv",
        mime="text/csv",
        key=f"download_{key}",
    )


def _operation_summary(title: str, result: dict[str, Any], details: list[tuple[str, Any]]) -> None:
    """Render an API operation result as a concise research summary."""
    st.success(title)
    cols = st.columns(len(details))
    for col, (label, value) in zip(cols, details):
        col.metric(label, value)


def _api_get(base_url: str, path: str, **params: Any) -> Any:
    response = requests.get(f"{base_url}{path}", params=params, timeout=60)
    response.raise_for_status()
    return response.json()


def _api_post(base_url: str, path: str, payload: dict[str, Any]) -> Any:
    response = requests.post(f"{base_url}{path}", json=payload, timeout=120)
    if not response.ok:
        detail = response.text
        try:
            body = response.json()
            detail = body.get("detail", detail)
        except Exception:
            pass
        raise RuntimeError(f"{response.status_code} {detail}")
    return response.json()


def _as_dataframe(records: Any) -> pd.DataFrame:
    if isinstance(records, list) and records:
        return pd.DataFrame(records)
    return pd.DataFrame()


def _state_value_column(df: pd.DataFrame) -> str | None:
    for col in ("s_value", "s", "state_value"):
        if col in df.columns:
            return col
    return None


def _normalize(values: pd.Series) -> pd.Series:
    vmin = float(values.min())
    vmax = float(values.max())
    if vmax == vmin:
        return pd.Series([0.5] * len(values), index=values.index)
    return (values - vmin) / (vmax - vmin)


def _rgb_from_norm(norm: float) -> list[int]:
    if norm <= 0.5:
        t = norm / 0.5
        red = int(255 * (1 - t))
        green = 0
        blue = int(255 * t)
    else:
        t = (norm - 0.5) / 0.5
        red = 0
        green = int(255 * t)
        blue = int(255 * (1 - t))
    return [red, green, blue]


def _state_band(values: pd.Series) -> pd.Series:
    """Classify S(t) values into low/mid/high bands for non-color cues."""
    q1 = float(values.quantile(0.33))
    q2 = float(values.quantile(0.66))
    bands = []
    for v in values:
        if v <= q1:
            bands.append("Low")
        elif v <= q2:
            bands.append("Medium")
        else:
            bands.append("High")
    return pd.Series(bands, index=values.index)


def _plot_oscillation(df_state: pd.DataFrame, high_contrast: bool) -> None:
    value_col = _state_value_column(df_state)
    if value_col is None:
        st.warning("No S(t) value column found in state data.")
        return

    df = df_state.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    df["band"] = _state_band(df[value_col])

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df[value_col],
            mode="lines",
            line={"color": "#D3D3D3", "width": 1.5},
            name="S(t) trend",
            hoverinfo="skip",
        )
    )
    # Non-color cue: each S(t) band gets a distinct marker symbol.
    band_styles = {
        "Low": {"color": "#B00020" if high_contrast else "#CC0000", "symbol": "circle"},
        "Medium": {"color": "#0044CC" if high_contrast else "#0055FF", "symbol": "square"},
        "High": {"color": "#006400" if high_contrast else "#1F8F1F", "symbol": "diamond"},
    }
    for band in ["Low", "Medium", "High"]:
        sub = df[df["band"] == band]
        if len(sub) == 0:
            continue
        fig.add_trace(
            go.Scatter(
                x=sub["date"],
                y=sub[value_col],
                mode="markers",
                marker={
                    "size": 8,
                    "color": band_styles[band]["color"],
                    "symbol": band_styles[band]["symbol"],
                },
                customdata=sub[value_col],
                hovertemplate="Date: %{x|%Y-%m-%d}<br>S(t): %{customdata:.5f}<br>Band: " + band + "<extra></extra>",
                name=f"{band} S(t)",
            )
        )
    fig.update_layout(
        title="S(t) Oscillation Across Years",
        xaxis_title="Date",
        yaxis_title="S(t)",
        hovermode="closest",
    )
    _style_plotly(fig)
    st.caption(
        "Accessibility cue: marker shape indicates band (circle=Low, square=Medium, diamond=High); "
        "color is supplemental."
    )
    st.plotly_chart(fig, use_container_width=True)


def _resolve_preset_coords(preset: str | None, locations_data: dict[str, dict[str, Any]]) -> tuple[float | None, float | None]:
    if not preset:
        return None, None
    if preset in locations_data:
        loc = locations_data[preset]
        return float(loc.get("lat")), float(loc.get("lon"))
    coords = location_manager.get_coordinates(preset)
    if coords:
        return float(coords[0]), float(coords[1])
    return None, None


def _load_locations(api_base: str) -> dict[str, dict[str, Any]]:
    try:
        loaded = _api_get(api_base, "/locations")
        if isinstance(loaded, dict) and loaded:
            st.session_state["locations_data"] = loaded
            return loaded
    except Exception:
        pass
    return getattr(location_manager, "_locations", {})


# Region classification based on timezone prefix
_TIMEZONE_REGION_MAP: dict[str, str] = {
    "Africa/": "Africa",
    "Asia/": "Asia",
    "Europe/": "Europe",
    "America/": "Americas",
    "Pacific/": "Pacific Islands",
    "Atlantic/": "Atlantic",
    "Indian/": "Indian Ocean",
    "Antarctica/": "Antarctica",
    "Arctic/": "Arctic & Sub-Arctic",
    "Australia/": "Oceania",
}


_CARIBBEAN_COUNTRIES = {
    "Jamaica", "Haiti", "Cuba", "Dominican Republic",
    "Trinidad and Tobago", "Barbados", "Puerto Rico",
}
_CARIBBEAN_TIMEZONES = {
    "America/Martinique", "America/Barbados", "America/Jamaica",
    "America/Port-au-Prince", "America/Havana", "America/Santo_Domingo",
    "America/Puerto_Rico", "America/Port_of_Spain",
}
_SOUTH_AMERICA_COUNTRIES = {
    "Argentina", "Chile", "Peru", "Bolivia", "Paraguay",
    "Brazil", "Colombia", "Ecuador", "Uruguay", "Venezuela",
    "Guyana", "Suriname", "Falkland Islands",
}
_ARCTIC_LOCATIONS = {
    "fairbanks", "murmansk", "utqiagvik", "longyearbyen",
    "norilsk", "arkhangelsk", "nuuk", "churchill", "whitehorse",
    "kugluktuk", "khatanga", "novy_urengoy",
}


def _get_region(loc: dict[str, Any], key: str = "") -> str:
    """Classify a location into a region based on its timezone and metadata."""
    # Override: Arctic locations by key
    if key in _ARCTIC_LOCATIONS:
        return "Arctic & Sub-Arctic"
    # Override: high-latitude European Arctic
    tz = loc.get("timezone", "")
    lat = loc.get("lat", 0)
    country = loc.get("country", "")
    if tz.startswith("Europe/") and lat >= 64:
        return "Arctic & Sub-Arctic"
    for prefix, region in _TIMEZONE_REGION_MAP.items():
        if tz.startswith(prefix):
            if prefix == "America/":
                if country in ("Antarctica",):
                    return "Antarctica"
                if country in _CARIBBEAN_COUNTRIES or tz in _CARIBBEAN_TIMEZONES:
                    return "Caribbean"
                if country in _SOUTH_AMERICA_COUNTRIES:
                    return "South America"
                if country == "Greenland":
                    return "Arctic & Sub-Arctic"
                return "North America"
            return region
    return "Other"


def _format_location_label(key: str, loc: dict[str, Any]) -> str:
    """Format a location for display: 'City, Country'."""
    name = loc.get("name", key)
    country = loc.get("country", "")
    if country:
        return f"{name}, {country}"
    return name


def _group_locations_by_region(
    locations_data: dict[str, dict[str, Any]],
) -> dict[str, list[str]]:
    """Group location keys by their derived region."""
    groups: dict[str, list[str]] = {}
    for key, loc in locations_data.items():
        region = _get_region(loc, key)
        groups.setdefault(region, []).append(key)
    # Sort keys within each group by display name
    for region in groups:
        groups[region].sort(key=lambda k: _format_location_label(k, locations_data[k]))
    return groups


def _render_oscillator_page(api_base: str) -> None:
    _render_page_header(
        "Research Workspace / System State",
        "System State Analysis",
        "Prepare observations, derive celestial-cycle variables, calculate the system state, and inspect S(t).",
    )
    st.caption("Keyboard users: tab through controls in order 1 -> 2 -> 3 -> chart.")

    col_health, col_locations = st.columns(2)
    with col_health:
        if st.button("Check Data Service", use_container_width=True):
            try:
                health = _api_get(api_base, "/health")
                mode = "Demonstration data" if health.get("mock_data") else "Live data"
                _operation_summary(
                    "Data service is available.",
                    health,
                    [("Service Status", "Available"), ("Data Mode", mode), ("Model Version", health.get("version", "N/A"))],
                )
            except Exception as exc:
                st.error(f"Data service check failed: {exc}")

    locations_data: dict[str, dict[str, Any]] = st.session_state.get("locations_data", {})
    with col_locations:
        if st.button("Load Locations", use_container_width=True):
            try:
                locations_data = _load_locations(api_base)
                st.success(f"Loaded {len(locations_data)} location presets")
            except Exception as exc:
                st.error(f"Failed to load locations: {exc}")

    if not locations_data:
        locations_data = _load_locations(api_base)

    _section_heading("1) Import Meteorological Observations")
    source = st.selectbox(
        "Meteorological data source",
        options=["nasa-power", "nws", "nasa-eonet", "noaa-cdo", "noaa-ncei-ads"],
        index=0,
        format_func=_humanize,
    )

    mode = st.radio("Location Mode", options=["Preset", "Coordinates"], horizontal=True)
    preset_location = None
    lat = None
    lon = None

    if mode == "Preset":
        # Build region-grouped location options
        region_groups = _group_locations_by_region(locations_data)
        region_names = sorted(region_groups.keys())
        region_names.insert(0, "All Regions")

        col_region, col_search = st.columns(2)
        with col_region:
            selected_region = st.selectbox("Region", options=region_names, index=0)
        with col_search:
            search_query = st.text_input("Search locations", placeholder="Type to filter...")

        # Build filtered location list
        if selected_region == "All Regions":
            filtered_keys = sorted(
                locations_data.keys(),
                key=lambda k: _format_location_label(k, locations_data[k]),
            )
        else:
            filtered_keys = region_groups.get(selected_region, [])

        # Apply text search filter
        if search_query:
            q = search_query.lower()
            filtered_keys = [
                k for k in filtered_keys
                if q in k.lower()
                or q in locations_data[k].get("name", "").lower()
                or q in locations_data[k].get("country", "").lower()
            ]

        if filtered_keys:
            preset_location = st.selectbox(
                "Preset Location",
                options=filtered_keys,
                format_func=lambda k: _format_location_label(k, locations_data[k]),
                index=0,
            )
            # Show coordinates for the selected preset
            sel_loc = locations_data.get(preset_location, {})
            st.caption(
                f"Coordinates: ({sel_loc.get('lat', '?')}, {sel_loc.get('lon', '?')}) "
                f"| Timezone: {sel_loc.get('timezone', '?')}"
            )
        else:
            st.warning("No locations match your filter. Try a different search or region.")
    else:
        col_lat, col_lon = st.columns(2)
        with col_lat:
            lat = st.number_input("Latitude", value=38.9072, format="%.6f")
        with col_lon:
            lon = st.number_input("Longitude", value=-77.0369, format="%.6f")

    col_start, col_end = st.columns(2)
    with col_start:
        start_date = st.date_input("Start Date", value=date(2024, 1, 1))
    with col_end:
        end_date = st.date_input("End Date", value=date(2024, 12, 31))

    ingest_payload: dict[str, Any] = {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }
    if mode == "Preset":
        ingest_payload["location"] = preset_location
    else:
        ingest_payload["lat"] = lat
        ingest_payload["lon"] = lon

    ingest_col, _ = st.columns([1, 4])
    with ingest_col:
        ingest_clicked = st.button("Import Observations", use_container_width=True)
    if ingest_clicked:
        try:
            result = _api_post(api_base, f"/ingest/{source}", ingest_payload)
            _operation_summary(
                "Meteorological observations added to the research dataset.",
                result,
                [
                    ("Observations", f"{result.get('n_records', 0):,}"),
                    ("Data Source", _humanize(result.get("source", source))),
                    ("Study Period", f"{start_date:%Y-%m-%d} to {end_date:%Y-%m-%d}"),
                ],
            )
        except Exception as exc:
            st.error(f"Observation import failed: {exc}")

    _section_heading("2) Derive Scientific Variables")
    if mode == "Preset":
        lat, lon = _resolve_preset_coords(preset_location, locations_data)

    build_col, _ = st.columns([1, 4])
    with build_col:
        build_clicked = st.button("Calculate Derived Variables", use_container_width=True)
    if build_clicked:
        if lat is None or lon is None:
            st.error("Latitude/Longitude missing. Choose a valid location first.")
        else:
            try:
                payload = {
                    "lat": float(lat),
                    "lon": float(lon),
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                }
                result = _api_post(api_base, "/features/build", payload)
                _operation_summary(
                    "Celestial-cycle and meteorological variables calculated.",
                    result,
                    [
                        ("Daily Records", f"{result.get('n_records', 0):,}"),
                        ("Latitude", f"{lat:.4f} deg"),
                        ("Longitude", f"{lon:.4f} deg"),
                    ],
                )
            except Exception as exc:
                st.error(f"Variable calculation failed: {exc}")

    _section_heading("3) Calculate System State")
    st.caption(
        "Parameters control persistence and the relative influence of solar, lunar, "
        "interaction, and meteorological shock signals."
    )
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        a = st.slider("System memory (a)", min_value=0.0, max_value=1.0, value=0.92)
    with col_b:
        b = st.number_input("Solar influence (b)", value=0.30)
    with col_c:
        c = st.number_input("Lunar influence (c)", value=0.10)
    col_d, col_e, col_bias = st.columns(3)
    with col_d:
        d = st.number_input("Solar-lunar interaction (d)", value=0.25)
    with col_e:
        e = st.number_input("Meteorological shock influence (e)", value=0.15)
    with col_bias:
        bias = st.number_input("Baseline offset", value=0.0)

    state_col, _ = st.columns([1, 4])
    with state_col:
        state_clicked = st.button("Calculate System State", use_container_width=True)
    if state_clicked:
        try:
            payload = {"a": a, "b": b, "c": c, "d": d, "e": e, "bias": bias}
            result = _api_post(api_base, "/state/run", payload)
            _operation_summary(
                "System state calculation completed.",
                result,
                [
                    ("State Estimates", f"{result.get('n_records', 0):,}"),
                    ("Memory Coefficient", f"{a:.2f}"),
                    ("Shock Sensitivity", f"{e:.2f}"),
                ],
            )
        except Exception as exc:
            st.error(f"System state calculation failed: {exc}")

    _section_heading("Oscillation Chart")
    if st.button("Load System State Chart"):
        try:
            rows = _api_get(
                api_base,
                "/series/state",
                lat=lat,
                lon=lon,
                start_date=start_date.isoformat(),
                end_date=end_date.isoformat(),
            )
            df_state = _as_dataframe(rows)
            if len(df_state) == 0:
                st.info(
                    "No system-state data are available for this range. Import observations, "
                    "derive variables, then calculate the system state."
                )
            else:
                _plot_oscillation(df_state, st.session_state.get("high_contrast_mode", False))
                value_col = _state_value_column(df_state)
                if value_col:
                    _scientist_table(df_state[["date", value_col]], key="system_state")
        except Exception as exc:
            st.error(f"Failed to load oscillation chart: {exc}")

    # --- Precursor Detection (CSD) panel ---
    st.divider()
    _section_heading("Precursor Signal (Critical Slowing Down)")
    st.caption(
        "Detects periods of low variance + high autocorrelation in S(t), "
        "known early-warning signatures for complex system transitions."
    )

    if st.button("Check Precursor Status"):
        try:
            precursor_data = _api_get(api_base, "/precursor")
            p_status = precursor_data.get("current_status", {})

            if p_status.get("precursor_active"):
                st.warning(p_status.get("warning", p_status.get("message", "")))
                col_var, col_ac1 = st.columns(2)
                col_var.metric(
                    "Current Variance",
                    f"{p_status.get('current_variance', 0):.4f}",
                    help="Low variance = system going quiet (CSD signature #1)",
                )
                col_ac1.metric(
                    "Current AC1",
                    f"{p_status.get('current_ac1', 0):.4f}",
                    help="High AC1 = system losing resilience (CSD signature #2)",
                )
            else:
                st.success(p_status.get("message", "No active precursor signal."))

            total_flags = precursor_data.get("total_precursor_windows", 0)
            recent = precursor_data.get("recent_flags", [])
            with st.expander(f"Historical precursor windows ({total_flags} detected)"):
                if recent:
                    for flag in recent:
                        st.write(
                            f"**{flag['date']}** -- "
                            f"VAR={flag['variance']:.4f}, AC1={flag['ac1']:.4f}"
                        )
                        st.caption(flag["interpretation"])
                else:
                    st.info("No precursor windows found.")
        except Exception as exc:
            st.error(f"Precursor analysis unavailable: {exc}")

    # --- Lag-Adjusted Forecast panel ---
    st.divider()
    _section_heading("Lag-Adjusted Forecast")
    st.caption(
        "When S(t) is elevated, when do consequences typically arrive? "
        "Estimates from the historical climate-stress pathway only."
    )

    s_threshold = st.number_input(
        "Stress threshold", value=1.1, step=0.1, format="%.1f",
        help="S(t) above this triggers lag-adjusted forecasts",
    )

    if st.button("Generate Lag Forecast"):
        try:
            lag_data = _api_get(
                api_base, "/lag/forecast", threshold=s_threshold
            )
            forecasts = lag_data.get("forecasts", [])

            if not forecasts:
                st.info("No forecasts generated.")
            elif any("message" in f and "outcome_type" not in f for f in forecasts):
                # Below threshold
                for f in forecasts:
                    if "message" in f:
                        st.info(f["message"])
            else:
                st.write(f"**Current S(t): {lag_data.get('current_s', 0):.3f}** -- stress pathway active")
                for fc in forecasts:
                    col_name, col_lag, col_range = st.columns([2, 1, 1])
                    col_name.write(
                        f"**{_humanize(fc['outcome_type'])}**"
                    )
                    col_lag.metric("Median lag", f"{fc['median_lag_years']:.0f} yr")
                    col_range.write(f"Range: {fc['lag_range_years']} yr")

            st.caption(
                "Lag estimates from historical climate-stress pathway events only. "
                "Politically-driven events are not predicted by this model."
            )
        except Exception as exc:
            st.error(f"Lag forecast unavailable: {exc}")

    _section_heading("Data Preview")
    tab_obs, tab_feat, tab_state = st.tabs(["Observations", "Features", "State Table"])
    with tab_obs:
        if st.button("Refresh Observations"):
            try:
                rows = _api_get(
                    api_base,
                    "/series/observations",
                    lat=lat,
                    lon=lon,
                    start_date=start_date.isoformat(),
                    end_date=end_date.isoformat(),
                )
                df = _as_dataframe(rows)
                st.write(f"Rows: {len(df)}")
                _scientist_table(df, key="meteorological_observations")
            except Exception as exc:
                st.error(f"Failed to load observations: {exc}")
    with tab_feat:
        if st.button("Refresh Features"):
            try:
                rows = _api_get(
                    api_base,
                    "/series/features",
                    lat=lat,
                    lon=lon,
                    start_date=start_date.isoformat(),
                    end_date=end_date.isoformat(),
                )
                df = _as_dataframe(rows)
                st.write(f"Rows: {len(df)}")
                _scientist_table(df, key="derived_variables")
            except Exception as exc:
                st.error(f"Failed to load features: {exc}")
    with tab_state:
        if st.button("Refresh State Table"):
            try:
                rows = _api_get(
                    api_base,
                    "/series/state",
                    lat=lat,
                    lon=lon,
                    start_date=start_date.isoformat(),
                    end_date=end_date.isoformat(),
                )
                df = _as_dataframe(rows)
                st.write(f"Rows: {len(df)}")
                _scientist_table(df, key="system_state_records")
            except Exception as exc:
                st.error(f"Failed to load state: {exc}")


def _render_map_page(api_base: str) -> None:
    _render_page_header(
        "Research Workspace / Regional Climate",
        "Global Stress Map",
        "Live geographic view of monitored locations, their latest S(t), and climate-zone sensitivity.",
    )

    locations_data: dict[str, dict[str, Any]] = st.session_state.get("locations_data", {})
    if not locations_data:
        locations_data = _load_locations(api_base)

    map_rows: list[dict[str, Any]] = []
    for key, loc in locations_data.items():
        map_rows.append(
            {
                "key": key,
                "name": loc.get("name", key),
                "country": loc.get("country", ""),
                "lat": float(loc.get("lat", 0.0)),
                "lon": float(loc.get("lon", 0.0)),
                "s_value": 0.0,
            }
        )
    df_map = pd.DataFrame(map_rows)

    try:
        state_rows = _api_get(api_base, "/series/state")
        df_state = _as_dataframe(state_rows)
        if len(df_state) > 0 and {"lat", "lon"}.issubset(df_state.columns):
            val_col = _state_value_column(df_state)
            if val_col:
                df_state["date"] = pd.to_datetime(df_state["date"])
                latest = (
                    df_state.sort_values("date")
                    .groupby(["lat", "lon"], as_index=False)
                    .tail(1)[["lat", "lon", val_col]]
                    .rename(columns={val_col: "s_value"})
                )
                df_map = df_map.drop(columns=["s_value"]).merge(latest, on=["lat", "lon"], how="left")
                df_map["s_value"] = df_map["s_value"].fillna(0.0)
    except Exception:
        pass

    if len(df_map) == 0:
        st.info("No location data available.")
        return

    norm = _normalize(df_map["s_value"])
    df_map["band"] = _state_band(df_map["s_value"])
    colors = norm.apply(_rgb_from_norm)
    df_map["r"] = colors.apply(lambda c: c[0])
    df_map["g"] = colors.apply(lambda c: c[1])
    df_map["b"] = colors.apply(lambda c: c[2])
    df_map["radius"] = df_map["band"].map({"Low": 70000, "Medium": 90000, "High": 110000}).fillna(90000)

    mid_lat = float(df_map["lat"].mean())
    mid_lon = float(df_map["lon"].mean())
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=df_map,
        get_position=["lon", "lat"],
        get_fill_color=["r", "g", "b", 180],
        get_radius="radius",
        pickable=True,
    )
    view_state = pdk.ViewState(latitude=mid_lat, longitude=mid_lon, zoom=1.2, pitch=0)
    tooltip = {"text": "{name}\n{country}\nS(t): {s_value}"}
    st.pydeck_chart(
        pdk.Deck(
            layers=[layer],
            initial_view_state=view_state,
            tooltip=tooltip,
            map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
        )
    )

    st.caption(
        "Marker color uses red -> blue -> green S(t). Accessibility cue: marker size also indicates band "
        "(small=Low, medium=Medium, large=High)."
    )
    accessible_map_table = df_map[["key", "name", "country", "lat", "lon", "s_value", "band"]]
    with st.expander("View regional system-state table"):
        _scientist_table(accessible_map_table, key="regional_system_state")

    # ------------------------------------------------------------------
    # Climate Zone Overlay
    # ------------------------------------------------------------------
    st.markdown("---")
    _section_heading("Climate Zone Analysis")

    view_mode = st.radio(
        "Zone view",
        ["Zone stress comparison", "Detect zone for coordinates"],
        horizontal=True,
    )

    if view_mode == "Zone stress comparison":
        try:
            zone_data = _api_get(api_base, "/zones/compare")
            ranked = zone_data.get("ranked_zones", [])
            if not ranked:
                st.info(
                    "No zone results found. Compute zone state data first."
                )
            else:
                # Status-to-label mapping (accessible — no emoji-only cues)
                status_labels = {
                    "EXTREME STRESS": ("EXTREME STRESS", "error"),
                    "HIGH STRESS": ("HIGH STRESS", "warning"),
                    "ELEVATED": ("ELEVATED", "warning"),
                    "NORMAL": ("NORMAL", "info"),
                    "SUPPRESSED": ("SUPPRESSED", "info"),
                }
                for z in ranked:
                    label, _ = status_labels.get(z["status"], (z["status"], "info"))
                    st.write(
                        f"**{_humanize(z['zone'])}** "
                        f"-- S(t) = {z['current_s']:+.3f}  [{label}]"
                    )
                interp = zone_data.get("interpretation", "")
                if interp:
                    st.info(_humanize_text(interp))

                # Accessible table
                zone_df = pd.DataFrame(ranked)
                _scientist_table(zone_df, key="climate_zone_comparison")
        except Exception as exc:
            st.warning(f"Zone comparison unavailable: {exc}")
            st.info("Compute zone state data first.")

    elif view_mode == "Detect zone for coordinates":
        det_col1, det_col2 = st.columns(2)
        with det_col1:
            det_lat = st.number_input("Latitude (zone detect)", value=25.0, format="%.4f")
        with det_col2:
            det_lon = st.number_input("Longitude (zone detect)", value=30.0, format="%.4f")
        if st.button("Detect Zone"):
            try:
                result = _api_get(api_base, f"/zones/detect?lat={det_lat}&lon={det_lon}")
                st.success(
                    f"Zone: **{_humanize(result['zone'])}** "
                    f"({result.get('description', '')})"
                )
                st.write(f"Solar sensitivity: {result.get('solar_sensitivity', 'N/A')}")
                st.write(f"Lunar sensitivity: {result.get('lunar_sensitivity', 'N/A')}")
            except Exception as exc:
                st.error(f"Zone detection failed: {exc}")


def _render_prediction_card(p: dict[str, Any]) -> None:
    """Render a single prediction as an expandable card."""
    status_icon = {
        "PENDING": "PENDING",
        "CONFIRMED": "CONFIRMED",
        "FALSIFIED": "FALSIFIED",
        "PARTIAL": "PARTIAL",
    }.get(p.get("status", ""), "")

    label = f"[{status_icon}] {p.get('id', '?')} | {p.get('window', '?')} | {p.get('region', '?')}"
    with st.expander(label):
        st.write(f"**Mechanism:** {p.get('mechanism', 'N/A')}")
        st.write(f"**Outcome variable:** {p.get('outcome_variable', 'N/A')}")
        st.write(f"**Threshold:** {p.get('threshold', 'N/A')}")
        st.write(f"**Falsification:** {p.get('falsification', 'N/A')}")
        st.write(f"**Confidence:** {p.get('confidence', 'N/A')}")
        st.write(f"**Filed:** {p.get('filed_date', 'N/A')}")
        if p.get("outcome_notes"):
            st.write(f"**Outcome:** {p['outcome_notes']}")
        if p.get("closed_date"):
            st.write(f"**Closed:** {p['closed_date']}")


def _render_validation_page(api_base: str) -> None:
    """Outcome Validation page."""
    _render_page_header(
        "Research Workspace / Statistical Validation",
        "Outcome Validation",
        "Test whether S(t) predicts real-world outcomes with transparent statistical results.",
    )

    outcome = st.selectbox(
        "Outcome variable",
        ["fao", "acled"],
        format_func=lambda value: {
            "fao": "FAO Food Price Index",
            "acled": "ACLED Armed Conflict Events",
        }[value],
    )
    max_lag = st.slider("Maximum lag (years)", 1, 20, 10)

    if st.button("Run Correlation Analysis"):
        try:
            result = _api_post(
                api_base,
                "/outcomes/correlate",
                {"outcome": outcome, "max_lag": max_lag},
            )

            if "error" in result:
                st.error(result["error"])
                return

            _section_heading("Lagged Correlation Results")
            col1, col2, col3 = st.columns(3)
            col1.metric("Best Lag", f"{result['best_lag']} years")
            col2.metric("Correlation (r)", f"{result['best_correlation']:.3f}")
            col3.metric("p-value", f"{result['best_p_value']:.4f}")

            if result.get("warning"):
                st.warning(result["warning"])
            else:
                st.success(result["interpretation"])

            # Plot correlation by lag
            all_lags = result.get("all_lags", {})
            if all_lags:
                lags = [v["lag"] for v in all_lags.values()]
                rs = [v["correlation"] for v in all_lags.values()]

                fig = go.Figure()
                colors = ["#1F8F1F" if r > 0 else "#CC0000" for r in rs]
                fig.add_bar(x=lags, y=rs, marker_color=colors)
                fig.add_hline(y=0.3, line_dash="dash", line_color="gray",
                              annotation_text="r=0.3 (moderate)")
                fig.add_hline(y=-0.3, line_dash="dash", line_color="gray")
                fig.update_layout(
                    title=f"S(t) -> {outcome.upper()} correlation by lag",
                    xaxis_title="Lag (years)",
                    yaxis_title="Pearson r",
                )
                _style_plotly(fig)
                st.plotly_chart(fig, use_container_width=True)

                st.caption(
                    "Positive bars = S(t) elevation precedes outcome increases. "
                    "The bar at lag N means: S(t) today predicts outcome in N years. "
                    "Gray dashed lines at r=0.3 indicate moderate correlation threshold."
                )

                # Accessible table
                lag_df = pd.DataFrame(all_lags.values())
                _scientist_table(lag_df, key=f"correlation_{outcome}")

        except Exception as exc:
            st.error(f"Correlation analysis failed: {exc}")
            st.info(
                "This may require: 1) S(t) data loaded (Run State Model first), "
                "2) Outcome data accessible (FAO requires internet, ACLED requires API key)."
            )


def _render_world_state_page(api_base: str) -> None:
    """World State Report page."""
    _render_page_header(
        "Research Workspace / Integrated Assessment",
        "World State",
        "Integrated global S(t), zone breakdown, precursor status, lag forecasts, and prediction registry.",
    )

    gen_col, _ = st.columns([1, 4])
    with gen_col:
        generate_clicked = st.button("Generate Report", use_container_width=True)

    if generate_clicked:
        with st.spinner("Generating World State Report..."):
            try:
                _api_get(api_base, "/report/world-state")
                st.success("Report generated.")
            except Exception as exc:
                st.error(f"Failed to generate report: {exc}")
                st.info("Ensure S(t) data has been computed via the Oscillator page first.")
                return

    # Load current report
    try:
        report = _api_get(api_base, "/report/world-state")
    except Exception:
        st.info(
            "No report available yet. Run state computation on the Oscillator "
            "page, then click 'Generate Report' above."
        )
        return

    if "error" in report:
        st.warning(report["error"])
        return

    # Global status banner
    gs = report.get("global_state", {})
    status = gs.get("status", "UNKNOWN")
    status_labels = {
        "EXTREME STRESS": "error",
        "HIGH STRESS": "warning",
        "ELEVATED": "warning",
        "NORMAL": "info",
        "SUPPRESSED": "info",
        "EXTREME EASE": "info",
    }
    _section_heading(f"Global Status: {status}")

    col_s, col_sigma, col_status = st.columns(3)
    col_s.metric("Global S(t)", f"{gs.get('current_s', 0):+.4f}")
    col_sigma.metric("Sigma", f"{gs.get('sigma', 0):+.2f} sigma")
    col_status.metric("Status", status)

    # Executive summary
    exec_summary = report.get("executive_summary", "")
    if exec_summary:
        st_method = getattr(st, status_labels.get(status, "info"))
        st_method(exec_summary)

    # Zone breakdown
    zb = report.get("zone_breakdown")
    if zb and zb.get("ranked_zones"):
        _section_heading("Zone Breakdown")
        for z in zb["ranked_zones"]:
            st.write(
                f"**{_humanize(z['zone'])}** "
                f"-- S(t) = {z['current_s']:+.3f}  [{z['status']}]"
            )
        zone_df = pd.DataFrame(zb["ranked_zones"])
        _scientist_table(zone_df, key="world_state_climate_zones")

    # Precursor status
    ps = report.get("precursor_status")
    if ps:
        _section_heading("Precursor Signal")
        if ps.get("precursor_active"):
            st.warning(
                "PRECURSOR ACTIVE: Critical slowing down signatures detected. "
                + ps.get("message", "")
            )
        else:
            st.success("No active precursor. " + ps.get("message", ""))

    # Lag forecasts
    lf = report.get("lag_forecasts")
    if lf:
        _section_heading("Lag-Adjusted Outcome Forecasts")
        st.caption("Climate-stress pathway only. Historical lags from 2500-year record.")
        lag_rows = []
        for f in lf:
            if "outcome_type" in f:
                lag_rows.append(
                    {
                        "Outcome": _humanize(f["outcome_type"]),
                        "Median Lag (years)": f.get("median_lag_years", "N/A"),
                        "Range (years)": f.get("lag_range_years", "N/A"),
                    }
                )
        if lag_rows:
            _scientist_table(pd.DataFrame(lag_rows), key="lag_adjusted_outcome_forecasts")

    # Prediction registry
    pr = report.get("prediction_registry")
    if pr:
        _section_heading("Prediction Registry")
        pr_col1, pr_col2, pr_col3, pr_col4 = st.columns(4)
        pr_col1.metric("Filed", pr.get("total_predictions", 0))
        pr_col2.metric("Confirmed", pr.get("confirmed", 0))
        pr_col3.metric("Falsified", pr.get("falsified", 0))
        pr_col4.metric("Hit Rate", pr.get("advance_hit_rate") or "N/A")

    # Confidence & scope
    conf = report.get("confidence", {})
    if conf.get("notes"):
        _section_heading("Confidence & Limitations")
        for note in conf["notes"]:
            st.write(f"- {note}")

    # Scope warning (always shown)
    scope = report.get("scope_warning", "")
    if scope:
        st.warning(scope)

    # Download
    st.markdown("---")
    try:
        md_resp = requests.get(f"{api_base}/report/world-state/markdown")
        if md_resp.status_code == 200 and md_resp.text:
            st.download_button(
                "Download Report (Markdown)",
                data=md_resp.text,
                file_name=f"corns_world_state_{report.get('metadata', {}).get('report_date', 'latest')}.md",
                mime="text/markdown",
            )
    except Exception:
        pass


def _render_predictions_page(api_base: str) -> None:
    _render_page_header(
        "Research Workspace / Prediction Registry",
        "Advance Signals",
        "Timestamped, falsifiable predictions with an auditable evaluation record.",
    )

    try:
        response = requests.get(f"{api_base}/predictions", timeout=30)
        response.raise_for_status()
        data = response.json()
    except Exception as exc:
        st.error(f"Could not load predictions: {exc}")
        st.info("Ensure the API server is running.")
        return

    # Scorecard metrics
    sc = data["scorecard"]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Filed", sc["total_predictions"])
    col2.metric("Pending", sc["pending"])
    col3.metric("Confirmed", sc["confirmed"])
    hit_rate_display = (
        f"{sc['advance_hit_rate']:.0%}" if sc["advance_hit_rate"] is not None else "N/A"
    )
    col4.metric("Hit Rate", hit_rate_display)

    col5, col6 = st.columns(2)
    col5.metric("Falsified", sc["falsified"])
    col6.metric("Target", f">={int(sc['target_hit_rate'] * 100)}% by {sc['target_date']}")

    st.markdown("---")

    # S(t) Signal Evaluation
    _section_heading("S(t) Signal Evaluation")
    st.caption("Evaluate pending predictions against computed S(t) state data.")

    eval_results: dict[str, dict[str, Any]] = st.session_state.get("eval_results", {})

    if st.button("Evaluate Against S(t)", use_container_width=False):
        try:
            eval_response = _api_get(api_base, "/predictions/evaluate")
            if eval_response.get("status") == "success":
                for r in eval_response.get("evaluations", []):
                    eval_results[r["pred_id"]] = r
                st.session_state["eval_results"] = eval_results
                st.success(f"Evaluated {len(eval_results)} pending predictions")
            else:
                st.warning("Evaluation returned no results.")
        except Exception as exc:
            st.error(f"Evaluation failed: {exc}")

    st.markdown("---")

    # Filter controls
    status_filter = st.radio(
        "Filter by status",
        options=["All", "PENDING", "CONFIRMED", "FALSIFIED", "PARTIAL"],
        horizontal=True,
    )

    predictions = data["predictions"]
    if status_filter != "All":
        predictions = [p for p in predictions if p["status"] == status_filter]

    if not predictions:
        st.info("No predictions match the selected filter.")
        return

    _section_heading(f"Predictions ({len(predictions)})")

    _eval_badge_map = {
        "SIGNAL_DETECTED": "SIGNAL DETECTED",
        "NO_SIGNAL": "NO SIGNAL",
        "INSUFFICIENT_DATA": "INSUFFICIENT DATA",
        "NOT_CONFIGURED": "NOT CONFIGURED",
    }

    for p in predictions:
        # Build expander label with evaluation badge if available
        ev = eval_results.get(p["id"])
        expander_label = f"[{p['status']}] {p['id']} | {p['window']} | {p['region'][:50]}"

        with st.expander(expander_label):
            detail_col1, detail_col2 = st.columns(2)
            with detail_col1:
                st.markdown(f"**Filed:** {p['filed_date']}")
                st.markdown(f"**Confidence:** {p['confidence']}")
                st.markdown(f"**Outcome variable:** {p['outcome_variable']}")
            with detail_col2:
                st.markdown(f"**Window:** {p['window']}")
                st.markdown(f"**Region:** {p['region']}")
            st.markdown(f"**Threshold:** {p['threshold']}")
            st.markdown(f"**Falsification:** {p['falsification']}")
            if p.get("outcome_notes"):
                st.markdown(f"**Outcome notes:** {p['outcome_notes']}")

            # Evaluation results section
            if ev:
                st.markdown("---")
                eval_status = ev.get("eval_status", "NOT_CONFIGURED")
                badge_label = _eval_badge_map.get(eval_status, eval_status)

                st.markdown(f"**S(t) Evaluation: {badge_label}**")

                if ev.get("message"):
                    st.info(ev["message"])

                # Mini chart of signal over prediction window
                if ev.get("series_data"):
                    chart_df = pd.DataFrame(ev["series_data"])
                    chart_df["date"] = pd.to_datetime(chart_df["date"])

                    fig = go.Figure()
                    fig.add_trace(go.Scatter(
                        x=chart_df["date"],
                        y=chart_df["value"],
                        mode="lines",
                        name=f"S(t) {ev.get('signal_name', 'overall')}",
                        line={"width": 1.5, "color": "#0055FF"},
                    ))

                    # Add threshold line
                    if ev.get("threshold") is not None:
                        fig.add_hline(
                            y=ev["threshold"],
                            line_dash="dash",
                            line_color="red",
                            annotation_text=f"Threshold: {ev['threshold']}",
                        )

                    fig.update_layout(
                        title=f"S(t) {ev.get('signal_name', 'signal')} — {p['id']}",
                        xaxis_title="Date",
                        yaxis_title="Signal Value",
                        height=300,
                        margin={"l": 40, "r": 20, "t": 40, "b": 30},
                    )
                    _style_plotly(fig)
                    st.plotly_chart(fig, use_container_width=True)
                    with st.expander("Accessible signal data table"):
                        _scientist_table(chart_df, key=f"prediction_signal_{p['id']}")

                # Signal statistics
                if ev.get("signal_stats"):
                    stats = ev["signal_stats"]
                    stat_cols = st.columns(4)
                    stat_cols[0].metric("Mean", f"{stats.get('mean', 0):.4f}")
                    stat_cols[1].metric("Std Dev", f"{stats.get('std', 0):.4f}")
                    stat_cols[2].metric("Min", f"{stats.get('min', 0):.4f}")
                    stat_cols[3].metric("Max", f"{stats.get('max', 0):.4f}")

                # Threshold summary
                if ev.get("days_above_threshold") is not None:
                    direction = ev.get("direction", "above")
                    st.markdown(
                        f"Days {direction} threshold: "
                        f"**{ev['days_above_threshold']}** / "
                        f"{ev.get('total_days_in_window', '?')} "
                        f"({ev.get('pct_above_threshold', 0):.1%})"
                    )
                if ev.get("longest_consecutive_met") is not None:
                    required = ev.get("consecutive_required", "?")
                    longest = ev["longest_consecutive_met"]
                    st.markdown(
                        f"Longest consecutive run: **{longest}** days "
                        f"(required: {required})"
                    )

    # Download predictions table
    pred_df = pd.DataFrame(predictions)
    if len(pred_df) > 0:
        st.download_button(
            "Download Predictions Table (CSV)",
            data=pred_df.to_csv(index=False),
            file_name="predictions_registry.csv",
            mime="text/csv",
        )


def main() -> None:
    api_default = f"http://{settings.api_host}:{settings.api_port}"
    pages = ["Oscillator", "Map", "World State", "Predictions", "Validation"]
    page_labels = {
        "Oscillator": "System State",
        "Map": "Global Map",
        "World State": "Integrated Assessment",
        "Predictions": "Prediction Registry",
        "Validation": "Statistical Validation",
    }
    requested_page = st.query_params.get("page", "Oscillator")
    requested_index = pages.index(requested_page) if requested_page in pages else 0
    with st.sidebar:
        st.markdown(
            '<a class="skip-link" href="#primary-content">Skip to primary content</a>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="observatory-title" role="img" aria-label="Corn Grand Model">'
            "CORN'S GRAND MODEL</div>",
            unsafe_allow_html=True,
        )
        st.caption("CLIMATE SYSTEMS RESEARCH WORKSPACE")
        if settings.mock_data:
            st.info("Demo deployment: deterministic mock data")
        st.markdown('<div class="sidebar-section">Data Service</div>', unsafe_allow_html=True)
        api_base = st.text_input("Data service address", value=api_default).rstrip("/")
        st.markdown('<div class="sidebar-section">Navigation</div>', unsafe_allow_html=True)
        page = st.radio(
            "Page",
            options=pages,
            index=requested_index,
            format_func=lambda value: page_labels[value],
            label_visibility="collapsed",
        )
        st.markdown('<div class="sidebar-section">Display</div>', unsafe_allow_html=True)
        high_contrast = st.toggle("Enhanced contrast", value=False)
        font_scale = st.select_slider("Text scale", options=[90, 100, 110, 120], value=100)
        st.session_state["high_contrast_mode"] = high_contrast
        st.caption("Keyboard focus, non-color chart cues, and table exports remain active.")
        st.markdown("---")
        st.caption("RESEARCH MODEL / v0.3.1")

    if st.query_params.get("page") != page:
        st.query_params["page"] = page

    _apply_accessibility_styles(high_contrast, font_scale)

    if page == "Oscillator":
        _render_oscillator_page(api_base)
    elif page == "Map":
        _render_map_page(api_base)
    elif page == "World State":
        _render_world_state_page(api_base)
    elif page == "Predictions":
        _render_predictions_page(api_base)
    elif page == "Validation":
        _render_validation_page(api_base)


if __name__ == "__main__":
    main()

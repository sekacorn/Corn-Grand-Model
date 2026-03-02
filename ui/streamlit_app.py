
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


st.set_page_config(page_title="Corn-Grand-Model", layout="wide")


def _apply_accessibility_styles(high_contrast: bool, font_scale: int) -> None:
    """Apply global visual accessibility styles for keyboard and contrast."""
    bg = "#FFFFFF"
    fg = "#111111"
    accent = "#005FCC"
    btn_bg = "#F2F6FF"
    btn_fg = "#0B0F19"
    btn_border = "#2C5CC5"
    input_bg = "#FFFFFF"
    input_fg = "#111111"
    input_border = "#8AA2D8"
    sidebar_bg = "#2F3136"
    sidebar_fg = "#F8FAFC"
    if high_contrast:
        bg = "#FFFFFF"
        fg = "#000000"
        accent = "#003B8E"
        btn_bg = "#003B8E"
        btn_fg = "#FFFFFF"
        btn_border = "#001F4D"
        input_bg = "#FFFFFF"
        input_fg = "#000000"
        input_border = "#003B8E"
        sidebar_bg = "#1A1A1A"
        sidebar_fg = "#FFFFFF"

    st.markdown(
        f"""
<style>
html, body, [data-testid="stAppViewContainer"] {{
  background-color: {bg};
  color: {fg};
  font-size: {font_scale}%;
}}
a, button, [role="button"], input, select, textarea {{
  outline-offset: 2px;
}}
a:focus, button:focus, [role="button"]:focus, input:focus, select:focus, textarea:focus {{
  outline: 3px solid {accent} !important;
  box-shadow: none !important;
}}
.stButton > button, [data-testid="baseButton-secondary"], [data-testid="baseButton-primary"] {{
  color: {btn_fg} !important;
  background: {btn_bg} !important;
  border: 1px solid {btn_border} !important;
  font-weight: 600 !important;
}}
.stDownloadButton > button, [data-testid="stDownloadButton"] > button {{
  color: {btn_fg} !important;
  background: {btn_bg} !important;
  border: 1px solid {btn_border} !important;
  font-weight: 600 !important;
}}
.stButton > button:hover, [data-testid="baseButton-secondary"]:hover, [data-testid="baseButton-primary"]:hover {{
  filter: brightness(0.96);
}}
.stDownloadButton > button:hover, [data-testid="stDownloadButton"] > button:hover {{
  filter: brightness(0.96);
}}
[data-testid="stSidebar"] {{
  background-color: {sidebar_bg} !important;
  --text-color: {sidebar_fg} !important;
  --secondary-text-color: {sidebar_fg} !important;
}}
[data-testid="stSidebar"], [data-testid="stSidebar"] * {{
  color: {sidebar_fg} !important;
  -webkit-text-fill-color: {sidebar_fg} !important;
}}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4,
[data-testid="stSidebar"] h5,
[data-testid="stSidebar"] h6,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] div {{
  color: {sidebar_fg} !important;
  -webkit-text-fill-color: {sidebar_fg} !important;
}}
[data-testid="stSidebar"] input,
[data-testid="stSidebar"] textarea {{
  background: #111827 !important;
  color: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
  border: 1px solid #4B5563 !important;
}}
[data-testid="stSidebar"] [data-baseweb="select"] > div {{
  background: #111827 !important;
  border: 1px solid #4B5563 !important;
}}
[data-testid="stSidebar"] [data-baseweb="select"] * {{
  color: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
}}
[data-testid="stSidebar"] [data-baseweb="slider"] *,
[data-testid="stSidebar"] [data-baseweb="slider"] svg text {{
  color: #FFFFFF !important;
  fill: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
}}
[data-testid="stSidebar"] [data-testid="stRadio"] > label,
[data-testid="stSidebar"] [data-testid="stRadio"] > label p,
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label,
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label p,
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radio"],
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radio"] p {{
  color: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
}}
[data-testid="stSidebar"] [data-testid="stSelectSlider"] > label,
[data-testid="stSidebar"] [data-testid="stSelectSlider"] > label p,
[data-testid="stSidebar"] [data-testid="stSelectSlider"] [role="slider"],
[data-testid="stSidebar"] [data-testid="stSelectSlider"] span,
[data-testid="stSidebar"] [data-testid="stSelectSlider"] p {{
  color: #FFFFFF !important;
  fill: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
}}
[data-testid="stSidebar"] [data-testid="stSlider"] label,
[data-testid="stSidebar"] [data-testid="stSlider"] span,
[data-testid="stSidebar"] [data-testid="stSlider"] p {{
  color: #FFFFFF !important;
  fill: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
}}
[data-testid="stSlider"] label,
[data-testid="stSlider"] span,
[data-testid="stSlider"] p,
[data-testid="stNumberInput"] label,
[data-testid="stNumberInput"] span,
[data-testid="stNumberInput"] p {{
  color: {input_fg} !important;
  -webkit-text-fill-color: {input_fg} !important;
}}
[data-testid="stTabs"] [role="tab"] {{
  color: {input_fg} !important;
  -webkit-text-fill-color: {input_fg} !important;
  font-weight: 600 !important;
}}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{
  border-bottom: 2px solid {btn_border} !important;
}}
[role="radiogroup"] label, [data-testid="stRadio"] label {{
  color: {input_fg} !important;
  font-weight: 600 !important;
}}
[data-testid="stRadio"] div[role="radio"] {{
  color: {input_fg} !important;
  border: 1px solid {input_border} !important;
  background: {input_bg} !important;
}}
[data-testid="stRadio"] div[role="radio"] *,
[data-testid="stRadio"] p,
[data-testid="stRadio"] span {{
  color: {input_fg} !important;
  -webkit-text-fill-color: {input_fg} !important;
}}
[data-testid="stSelectbox"] label, [data-testid="stSelectbox"] * {{
  color: {input_fg} !important;
}}
[data-baseweb="select"] > div {{
  background: {input_bg} !important;
  border: 1px solid {input_border} !important;
}}
[data-baseweb="select"] *,
[data-baseweb="select"] span,
[data-baseweb="select"] input {{
  color: {input_fg} !important;
  -webkit-text-fill-color: {input_fg} !important;
}}
</style>
        """,
        unsafe_allow_html=True,
    )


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
    st.markdown("# Corn's Grand Model:")
    st.markdown("## Oscillator")
    st.caption("Ingest observations, build features, run the state model, and inspect S(t).")
    st.caption("Keyboard users: tab through controls in order 1 -> 2 -> 3 -> chart.")

    col_health, col_locations = st.columns(2)
    with col_health:
        if st.button("Check API Health", use_container_width=True):
            try:
                health = _api_get(api_base, "/health")
                st.success(f"API is healthy: {health}")
            except Exception as exc:
                st.error(f"API health check failed: {exc}")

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

    st.subheader("1) Ingest Data")
    source = st.selectbox(
        "Source",
        options=["nasa-power", "nws", "nasa-eonet", "noaa-cdo", "noaa-ncei-ads"],
        index=0,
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
        ingest_clicked = st.button("Run Ingest", use_container_width=True)
    if ingest_clicked:
        try:
            result = _api_post(api_base, f"/ingest/{source}", ingest_payload)
            st.success(f"Ingested {result.get('n_records', 0)} records from {source}")
            st.json(result)
        except Exception as exc:
            st.error(f"Ingest failed: {exc}")

    st.subheader("2) Build Features")
    if mode == "Preset":
        lat, lon = _resolve_preset_coords(preset_location, locations_data)

    build_col, _ = st.columns([1, 4])
    with build_col:
        build_clicked = st.button("Run Build Features", use_container_width=True)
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
                st.success(f"Built {result.get('n_records', 0)} feature rows")
                st.json(result)
            except Exception as exc:
                st.error(f"Feature build failed: {exc}")

    st.subheader("3) Run State")
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        a = st.slider("a", min_value=0.0, max_value=1.0, value=0.92)
    with col_b:
        b = st.number_input("b", value=0.30)
    with col_c:
        c = st.number_input("c", value=0.10)
    col_d, col_e, col_bias = st.columns(3)
    with col_d:
        d = st.number_input("d", value=0.25)
    with col_e:
        e = st.number_input("e", value=0.15)
    with col_bias:
        bias = st.number_input("bias", value=0.0)

    state_col, _ = st.columns([1, 4])
    with state_col:
        state_clicked = st.button("Run State Model", use_container_width=True)
    if state_clicked:
        try:
            payload = {"a": a, "b": b, "c": c, "d": d, "e": e, "bias": bias}
            result = _api_post(api_base, "/state/run", payload)
            st.success(f"Computed {result.get('n_records', 0)} state values")
            st.json(result)
        except Exception as exc:
            st.error(f"State run failed: {exc}")

    st.subheader("Oscillation Chart")
    if st.button("Load Oscillation Chart"):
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
                st.info("No state data for this range. Run Ingest -> Build Features -> Run State Model.")
            else:
                _plot_oscillation(df_state, st.session_state.get("high_contrast_mode", False))
                value_col = _state_value_column(df_state)
                if value_col:
                    st.dataframe(df_state[["date", value_col]], use_container_width=True)
                    st.download_button(
                        "Download State Table (CSV)",
                        data=df_state[["date", value_col]].to_csv(index=False),
                        file_name="state_table.csv",
                        mime="text/csv",
                    )
        except Exception as exc:
            st.error(f"Failed to load oscillation chart: {exc}")

    # --- Precursor Detection (CSD) panel ---
    st.divider()
    st.subheader("Precursor Signal (Critical Slowing Down)")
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
            st.error(f"Precursor API unavailable: {exc}")

    # --- Lag-Adjusted Forecast panel ---
    st.divider()
    st.subheader("Lag-Adjusted Forecast")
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
                        f"**{fc['outcome_type'].replace('_', ' ').title()}**"
                    )
                    col_lag.metric("Median lag", f"{fc['median_lag_years']:.0f} yr")
                    col_range.write(f"Range: {fc['lag_range_years']} yr")

            st.caption(
                "Lag estimates from historical climate-stress pathway events only. "
                "Politically-driven events are not predicted by this model."
            )
        except Exception as exc:
            st.error(f"Lag forecast unavailable: {exc}")

    st.subheader("Data Preview")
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
                st.dataframe(df, use_container_width=True)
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
                st.dataframe(df, use_container_width=True)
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
                st.dataframe(df, use_container_width=True)
            except Exception as exc:
                st.error(f"Failed to load state: {exc}")


def _render_map_page(api_base: str) -> None:
    st.markdown("# Corn's Grand Model:")
    st.markdown("## Oscillator")
    st.subheader("Location Map")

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
    st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view_state, tooltip=tooltip))

    st.caption(
        "Marker color uses red -> blue -> green S(t). Accessibility cue: marker size also indicates band "
        "(small=Low, medium=Medium, large=High)."
    )
    accessible_map_table = df_map[["key", "name", "country", "lat", "lon", "s_value", "band"]]
    st.dataframe(accessible_map_table, use_container_width=True)
    st.download_button(
        "Download Map Table (CSV)",
        data=accessible_map_table.to_csv(index=False),
        file_name="map_state_table.csv",
        mime="text/csv",
    )

    # ------------------------------------------------------------------
    # Climate Zone Overlay
    # ------------------------------------------------------------------
    st.markdown("---")
    st.subheader("Climate Zone Analysis")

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
                        f"**{z['zone'].replace('_', ' ').title()}** "
                        f"-- S(t) = {z['current_s']:+.3f}  [{label}]"
                    )
                interp = zone_data.get("interpretation", "")
                if interp:
                    st.info(interp)

                # Accessible table
                zone_df = pd.DataFrame(ranked)
                st.dataframe(zone_df, use_container_width=True)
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
                    f"Zone: **{result['zone'].replace('_', ' ').title()}** "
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
    st.markdown("# Corn's Grand Model:")
    st.markdown("## Outcome Validation")
    st.caption(
        "Does S(t) predict real-world outcomes? Statistical tests, reported honestly."
    )

    outcome = st.selectbox("Outcome variable", ["fao", "acled"])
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

            st.subheader("Lagged Correlation Results")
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
                st.plotly_chart(fig, use_container_width=True)

                st.caption(
                    "Positive bars = S(t) elevation precedes outcome increases. "
                    "The bar at lag N means: S(t) today predicts outcome in N years. "
                    "Gray dashed lines at r=0.3 indicate moderate correlation threshold."
                )

                # Accessible table
                lag_df = pd.DataFrame(all_lags.values())
                st.dataframe(lag_df, use_container_width=True)
                st.download_button(
                    "Download Correlation Table (CSV)",
                    data=lag_df.to_csv(index=False),
                    file_name=f"correlation_{outcome}.csv",
                    mime="text/csv",
                )

        except Exception as exc:
            st.error(f"Correlation analysis failed: {exc}")
            st.info(
                "This may require: 1) S(t) data loaded (Run State Model first), "
                "2) Outcome data accessible (FAO requires internet, ACLED requires API key)."
            )


def _render_world_state_page(api_base: str) -> None:
    """World State Report page."""
    st.markdown("# Corn's Grand Model:")
    st.markdown("## World State Report")
    st.caption(
        "Integrated synthesis of all analysis outputs -- global S(t), zone "
        "breakdown, precursor status, lag forecasts, and prediction registry."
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
    st.markdown(f"### Global Status: {status}")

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
        st.subheader("Zone Breakdown")
        for z in zb["ranked_zones"]:
            st.write(
                f"**{z['zone'].replace('_', ' ').title()}** "
                f"-- S(t) = {z['current_s']:+.3f}  [{z['status']}]"
            )
        zone_df = pd.DataFrame(zb["ranked_zones"])
        st.dataframe(zone_df, use_container_width=True)

    # Precursor status
    ps = report.get("precursor_status")
    if ps:
        st.subheader("Precursor Signal")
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
        st.subheader("Lag-Adjusted Outcome Forecasts")
        st.caption("Climate-stress pathway only. Historical lags from 2500-year record.")
        lag_rows = []
        for f in lf:
            if "outcome_type" in f:
                lag_rows.append(
                    {
                        "Outcome": f["outcome_type"].replace("_", " ").title(),
                        "Median Lag (years)": f.get("median_lag_years", "N/A"),
                        "Range (years)": f.get("lag_range_years", "N/A"),
                    }
                )
        if lag_rows:
            st.dataframe(pd.DataFrame(lag_rows), use_container_width=True)

    # Prediction registry
    pr = report.get("prediction_registry")
    if pr:
        st.subheader("Prediction Registry")
        pr_col1, pr_col2, pr_col3, pr_col4 = st.columns(4)
        pr_col1.metric("Filed", pr.get("total_predictions", 0))
        pr_col2.metric("Confirmed", pr.get("confirmed", 0))
        pr_col3.metric("Falsified", pr.get("falsified", 0))
        pr_col4.metric("Hit Rate", pr.get("advance_hit_rate") or "N/A")

    # Confidence & scope
    conf = report.get("confidence", {})
    if conf.get("notes"):
        st.subheader("Confidence & Limitations")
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
    st.markdown("# Corn's Grand Model:")
    st.markdown("## Prediction Registry")
    st.caption("Timestamped advance predictions. Git commits are the tamper-proof record.")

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
    st.subheader("S(t) Signal Evaluation")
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

    st.subheader(f"Predictions ({len(predictions)})")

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
                    st.plotly_chart(fig, use_container_width=True)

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
    with st.sidebar:
        st.header("Connection")
        api_base = st.text_input("API Base URL", value=api_default).rstrip("/")
        page = st.radio(
            "Page",
            options=["Oscillator", "Map", "World State", "Predictions", "Validation"],
            index=0,
        )
        st.header("Accessibility")
        high_contrast = st.toggle("High contrast mode", value=True)
        font_scale = st.select_slider("Text scale", options=[90, 100, 110, 120], value=100)
        st.session_state["high_contrast_mode"] = high_contrast
        st.caption("Section 508 support: keyboard focus outlines, non-color cues, and table exports.")
        st.markdown("---")
        st.caption("Author: Sekacorn")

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

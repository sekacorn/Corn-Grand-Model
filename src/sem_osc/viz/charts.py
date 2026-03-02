"""Chart generation utilities using Plotly."""

from typing import Optional
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def plot_state_series(state_series: pd.DataFrame, title: str = "S(t) State Series") -> go.Figure:
    """Plot S(t) state series with rolling mean and color-coded segments.

    Color scheme based on rate of change:
    - GREEN: Rise in S(t) (positive trend)
    - YELLOW/AMBER: Moderate change (transition)
    - RED: Drop in S(t) (negative trend)
    - PURPLE/MAGENTA: Massive change (extreme acceleration/deceleration)

    Args:
        state_series: State series dataframe
        title: Plot title

    Returns:
        Plotly figure
    """
    state_series = state_series.sort_values("date").copy()

    # Compute rolling mean (30-day window)
    state_series['s_rolling_mean'] = state_series['s_value'].rolling(window=30, min_periods=1).mean()

    # Compute rate of change (delta)
    state_series['s_delta'] = state_series['s_value'].diff()

    # Assign colors based on rate of change
    def get_color(delta, threshold_extreme=None):
        if pd.isna(delta):
            return 'gray'

        if threshold_extreme is None:
            # Auto-compute threshold from std dev
            delta_std = state_series['s_delta'].std()
            if pd.isna(delta_std) or delta_std == 0:
                delta_std = 1.0
            threshold_extreme = 2.0 * delta_std

        if abs(delta) > threshold_extreme:
            # Massive change
            return 'magenta' if delta > 0 else 'purple'
        elif delta > 0.01:
            # Rising
            return 'green'
        elif delta < -0.01:
            # Dropping
            return 'red'
        else:
            # Moderate/stable
            return 'gold'

    state_series['color'] = state_series['s_delta'].apply(get_color)

    fig = go.Figure()

    # Create color-coded segments
    for i in range(len(state_series) - 1):
        fig.add_trace(go.Scatter(
            x=state_series["date"].iloc[i:i+2],
            y=state_series["s_value"].iloc[i:i+2],
            mode='lines',
            line=dict(color=state_series['color'].iloc[i], width=2),
            showlegend=False,
            hovertemplate=(
                f"Date: %{{x}}<br>"
                f"S(t): %{{y:.4f}}<br>"
                f"Delta: {state_series['s_delta'].iloc[i]:.4f}<br>"
                "<extra></extra>"
            ),
        ))

    # Add rolling mean
    fig.add_trace(go.Scatter(
        x=state_series["date"],
        y=state_series["s_rolling_mean"],
        mode='lines',
        name='30-day Rolling Mean',
        line=dict(color='black', width=2, dash='dash'),
    ))

    # Add color legend
    legend_colors = [
        ('Green', 'Rise (positive trend)'),
        ('Gold', 'Stable (moderate change)'),
        ('Red', 'Drop (negative trend)'),
        ('Magenta/Purple', 'Massive change (extreme)'),
    ]

    for color_name, description in legend_colors:
        color_map = {
            'Green': 'green',
            'Gold': 'gold',
            'Red': 'red',
            'Magenta/Purple': 'magenta',
        }
        fig.add_trace(go.Scatter(
            x=[None],
            y=[None],
            mode='lines',
            name=f'{color_name}: {description}',
            line=dict(color=color_map[color_name], width=4),
        ))

    # Fixed y-axis range from -2 to 2 for consistent visualization
    y_axis_min = -2
    y_axis_max = 2

    fig.update_layout(
        title=title,
        xaxis_title="Date",
        yaxis_title="S(t)",
        hovermode='closest',
        template='plotly_white',
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.3,
            xanchor="center",
            x=0.5
        ),
        yaxis=dict(
            range=[y_axis_min, y_axis_max],
            fixedrange=False,  # Allow zoom
        ),
        xaxis=dict(
            rangeselector=dict(
                buttons=list([
                    dict(count=1, label="1m", step="month", stepmode="backward"),
                    dict(count=3, label="3m", step="month", stepmode="backward"),
                    dict(count=6, label="6m", step="month", stepmode="backward"),
                    dict(count=1, label="1y", step="year", stepmode="backward"),
                    dict(step="all", label="All")
                ])
            ),
            rangeslider=dict(visible=True),
            type="date"
        ),
    )

    return fig


def plot_sun_features(features: pd.DataFrame, title: str = "Sun Features") -> go.Figure:
    """Plot Sun seasonal features.

    Args:
        features: Features dataframe
        title: Plot title

    Returns:
        Plotly figure
    """
    features = features.sort_values("date").copy()

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=features["date"],
        y=features["sun_season_sin"],
        mode='lines',
        name='Sun Season (sin)',
        line=dict(color='orange', width=1),
    ))

    fig.add_trace(go.Scatter(
        x=features["date"],
        y=features["sun_season_cos"],
        mode='lines',
        name='Sun Season (cos)',
        line=dict(color='red', width=1),
    ))

    fig.update_layout(
        title=title,
        xaxis_title="Date",
        yaxis_title="Value",
        hovermode='x unified',
        template='plotly_white',
        yaxis=dict(fixedrange=False),  # Allow zoom
        xaxis=dict(
            rangeselector=dict(
                buttons=list([
                    dict(count=1, label="1m", step="month", stepmode="backward"),
                    dict(count=3, label="3m", step="month", stepmode="backward"),
                    dict(count=6, label="6m", step="month", stepmode="backward"),
                    dict(count=1, label="1y", step="year", stepmode="backward"),
                    dict(step="all", label="All")
                ])
            ),
            rangeslider=dict(visible=True),
            type="date"
        ),
    )

    return fig


def plot_moon_features(features: pd.DataFrame, title: str = "Moon Features") -> go.Figure:
    """Plot Moon phase features.

    Args:
        features: Features dataframe
        title: Plot title

    Returns:
        Plotly figure
    """
    features = features.sort_values("date").copy()

    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=("Moon Phase", "Moon Cycle (sin/cos)"),
        vertical_spacing=0.15,
    )

    # Moon phase
    fig.add_trace(go.Scatter(
        x=features["date"],
        y=features["moon_phase"],
        mode='lines',
        name='Moon Phase',
        line=dict(color='purple', width=1),
    ), row=1, col=1)

    # Moon cycle sin/cos
    fig.add_trace(go.Scatter(
        x=features["date"],
        y=features["moon_cycle_sin"],
        mode='lines',
        name='Moon Cycle (sin)',
        line=dict(color='blue', width=1),
    ), row=2, col=1)

    fig.add_trace(go.Scatter(
        x=features["date"],
        y=features["moon_cycle_cos"],
        mode='lines',
        name='Moon Cycle (cos)',
        line=dict(color='cyan', width=1),
    ), row=2, col=1)

    fig.update_layout(
        title_text=title,
        hovermode='x unified',
        template='plotly_white',
        height=600,
    )

    # Add range selectors to both x-axes
    fig.update_xaxes(
        title_text="Date",
        rangeselector=dict(
            buttons=list([
                dict(count=1, label="1m", step="month", stepmode="backward"),
                dict(count=3, label="3m", step="month", stepmode="backward"),
                dict(count=6, label="6m", step="month", stepmode="backward"),
                dict(count=1, label="1y", step="year", stepmode="backward"),
                dict(step="all", label="All")
            ])
        ),
        rangeslider=dict(visible=True),
        type="date",
        row=2, col=1
    )
    fig.update_xaxes(type="date", row=1, col=1)

    # Allow zoom on y-axes
    fig.update_yaxes(title_text="Phase (0-1)", fixedrange=False, row=1, col=1)
    fig.update_yaxes(title_text="Value", fixedrange=False, row=2, col=1)

    return fig


def plot_interaction_heatmap(
    features: pd.DataFrame, title: str = "Sun-Moon Interaction Heatmap"
) -> go.Figure:
    """Plot Sun-Moon interaction as a heatmap.

    Args:
        features: Features dataframe
        title: Plot title

    Returns:
        Plotly figure
    """
    features = features.sort_values("date").copy()

    # Create a pivot-like structure for heatmap
    # X-axis: days, Y-axis: interaction strength
    # This is simplified - a true heatmap would need 2D binning

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=features["date"],
        y=features["interaction_1"],
        mode='markers',
        marker=dict(
            size=5,
            color=features["interaction_1"],
            colorscale='RdBu',
            showscale=True,
            colorbar=dict(title="Interaction"),
        ),
        name='Interaction 1',
    ))

    fig.update_layout(
        title=title,
        xaxis_title="Date",
        yaxis_title="Interaction Value",
        template='plotly_white',
    )

    return fig


def plot_bends(
    state_series: pd.DataFrame, title: str = "Bend Detection"
) -> go.Figure:
    """Plot S(t) with bend markers.

    Args:
        state_series: State series dataframe (must have 'is_bend' column)
        title: Plot title

    Returns:
        Plotly figure
    """
    from sem_osc.model.s_state import detect_bends

    # Detect bends if not already done
    if "is_bend" not in state_series.columns:
        state_series = detect_bends(state_series)

    state_series = state_series.sort_values("date").copy()

    # Filter bend points
    bends = state_series[state_series["is_bend"]]

    fig = go.Figure()

    # Add S(t) line
    fig.add_trace(go.Scatter(
        x=state_series["date"],
        y=state_series["s_value"],
        mode='lines',
        name='S(t)',
        line=dict(color='blue', width=1),
    ))

    # Add bend markers
    fig.add_trace(go.Scatter(
        x=bends["date"],
        y=bends["s_value"],
        mode='markers',
        name='Bends',
        marker=dict(color='red', size=10, symbol='x'),
    ))

    fig.update_layout(
        title=title,
        xaxis_title="Date",
        yaxis_title="S(t)",
        hovermode='x unified',
        template='plotly_white',
    )

    return fig


def plot_backtest(
    predicted: pd.DataFrame,
    observed: Optional[pd.DataFrame] = None,
    title: str = "Backtest: Predicted vs Observed",
) -> go.Figure:
    """Plot backtest comparison.

    Args:
        predicted: Predicted state series
        observed: Observed state series (optional)
        title: Plot title

    Returns:
        Plotly figure
    """
    predicted = predicted.sort_values("date").copy()

    fig = go.Figure()

    # Add predicted line
    fig.add_trace(go.Scatter(
        x=predicted["date"],
        y=predicted["s_value"],
        mode='lines',
        name='Predicted',
        line=dict(color='blue', width=2),
    ))

    # Add observed line if provided
    if observed is not None:
        observed = observed.sort_values("date").copy()
        fig.add_trace(go.Scatter(
            x=observed["date"],
            y=observed["s_target"],
            mode='lines',
            name='Observed',
            line=dict(color='green', width=2, dash='dash'),
        ))

    fig.update_layout(
        title=title,
        xaxis_title="Date",
        yaxis_title="S(t)",
        hovermode='x unified',
        template='plotly_white',
    )

    return fig


def plot_world_map(location_data: pd.DataFrame, title: str = "Global Temperature Data") -> go.Figure:
    """Plot world map with temperature data for cities.

    Args:
        location_data: DataFrame with columns: name, lat, lon, temp_c, has_data
        title: Plot title

    Returns:
        Plotly figure
    """
    # Convert Celsius to Fahrenheit
    location_data['temp_f'] = location_data['temp_c'] * 9/5 + 32

    # Create hover text with both C and F
    location_data['hover_text'] = location_data.apply(
        lambda row: (
            f"<b>{row['name']}</b><br>"
            f"Temperature: {row['temp_c']:.1f}°C / {row['temp_f']:.1f}°F<br>"
            f"Data Available: {'Yes' if row['has_data'] else 'No'}"
        ) if pd.notna(row['temp_c']) else (
            f"<b>{row['name']}</b><br>"
            f"Temperature: N/A<br>"
            f"Data Available: {'Yes' if row['has_data'] else 'No'}"
        ),
        axis=1
    )

    # Create color based on data availability and temperature with enhanced color scheme
    def get_weather_color(temp_c):
        """Get color based on temperature with enhanced weather-based scheme."""
        if pd.isna(temp_c):
            return 'lightgray'
        elif temp_c >= 35:
            return '#8B0000'  # Dark red - Extreme heat
        elif temp_c >= 30:
            return '#FF0000'  # Red - Very hot
        elif temp_c >= 25:
            return '#FF6347'  # Tomato - Hot
        elif temp_c >= 20:
            return '#FFA500'  # Orange - Warm
        elif temp_c >= 15:
            return '#FFD700'  # Gold - Mild
        elif temp_c >= 10:
            return '#90EE90'  # Light green - Cool
        elif temp_c >= 5:
            return '#87CEEB'  # Sky blue - Cold
        elif temp_c >= 0:
            return '#4169E1'  # Royal blue - Very cold
        elif temp_c >= -10:
            return '#0000CD'  # Medium blue - Freezing
        else:
            return '#191970'  # Midnight blue - Extreme cold

    location_data['marker_color'] = location_data['temp_c'].apply(get_weather_color)

    # Create marker size based on data availability
    location_data['marker_size'] = location_data['has_data'].apply(lambda x: 14 if x else 7)

    fig = go.Figure(data=go.Scattergeo(
        lon=location_data['lon'],
        lat=location_data['lat'],
        text=location_data['hover_text'],
        mode='markers',
        marker=dict(
            size=location_data['marker_size'],
            color=location_data['marker_color'],
            line=dict(width=1, color='darkgray'),
        ),
        hovertemplate='%{text}<extra></extra>',
    ))

    fig.update_layout(
        title=title,
        geo=dict(
            projection_type='natural earth',
            showland=True,
            landcolor='rgb(243, 243, 243)',
            coastlinecolor='rgb(204, 204, 204)',
            showocean=True,
            oceancolor='rgb(230, 245, 255)',
            showcountries=True,
            countrycolor='rgb(204, 204, 204)',
        ),
        height=600,
        margin=dict(l=0, r=0, t=40, b=0),
    )

    return fig

"""
Tests for feature engineering modules.
"""
import pandas as pd
import numpy as np


class TestSunFeatures:
    """Test Sun feature calculations."""

    def test_seasonal_sin_cos_range(self, sample_date_range):
        """Test that sun sin/cos features are in valid range."""
        from sem_osc.features.sun_features import compute_sun_features

        start_date, end_date = sample_date_range
        dates = pd.date_range(start_date, end_date, freq='D')

        df = pd.DataFrame({'date': dates})
        result = compute_sun_features(df)

        assert 'sun_sin' in result.columns
        assert 'sun_cos' in result.columns
        assert result['sun_sin'].min() >= -1.0
        assert result['sun_sin'].max() <= 1.0
        assert result['sun_cos'].min() >= -1.0
        assert result['sun_cos'].max() <= 1.0

    def test_sun_features_periodicity(self):
        """Test that sun features have correct periodicity."""
        from sem_osc.features.sun_features import compute_sun_features

        # Create exactly 2 years of data
        dates = pd.date_range('2024-01-01', '2025-12-31', freq='D')
        df = pd.DataFrame({'date': dates})
        result = compute_sun_features(df)

        # Values should repeat with ~365 day period
        # Compare values 365 days apart
        year_1_values = result['sun_sin'].iloc[:365].values
        year_2_values = result['sun_sin'].iloc[365:730].values

        # Should be very similar (allowing for leap year differences)
        correlation = np.corrcoef(year_1_values, year_2_values[:len(year_1_values)])[0, 1]
        assert correlation > 0.99


class TestMoonFeatures:
    """Test Moon feature calculations."""

    def test_moon_phase_range(self, sample_date_range):
        """Test that moon phase is in valid range."""
        from sem_osc.features.moon_features import compute_moon_features

        start_date, end_date = sample_date_range
        dates = pd.date_range(start_date, end_date, freq='D')

        df = pd.DataFrame({'date': dates})
        result = compute_moon_features(df)

        assert 'moon_phase' in result.columns
        assert result['moon_phase'].min() >= 0.0
        assert result['moon_phase'].max() <= 1.0

    def test_moon_sin_cos_range(self, sample_date_range):
        """Test that moon sin/cos features are in valid range."""
        from sem_osc.features.moon_features import compute_moon_features

        start_date, end_date = sample_date_range
        dates = pd.date_range(start_date, end_date, freq='D')

        df = pd.DataFrame({'date': dates})
        result = compute_moon_features(df)

        assert 'moon_sin' in result.columns
        assert 'moon_cos' in result.columns
        assert result['moon_sin'].min() >= -1.0
        assert result['moon_sin'].max() <= 1.0
        assert result['moon_cos'].min() >= -1.0
        assert result['moon_cos'].max() <= 1.0


class TestInteractionFeatures:
    """Test interaction feature calculations."""

    def test_sun_moon_interaction(self, sample_features_data):
        """Test Sun-Moon interaction calculation."""
        from sem_osc.features.interactions import compute_interactions

        df = sample_features_data
        result = compute_interactions(df)

        assert 'sun_moon_interaction' in result.columns

        # Interaction should be bounded since both inputs are in [-1, 1]
        assert result['sun_moon_interaction'].min() >= -1.0
        assert result['sun_moon_interaction'].max() <= 1.0

    def test_interaction_zero_when_either_zero(self):
        """Test that interaction is zero when either input is zero."""
        from sem_osc.features.interactions import compute_interactions

        df = pd.DataFrame({
            'date': pd.date_range('2024-01-01', periods=10),
            'sun_sin': [0.0] * 10,
            'moon_sin': [0.5] * 10,
        })

        result = compute_interactions(df)

        assert (result['sun_moon_interaction'] == 0.0).all()


class TestShockFeatures:
    """Test shock/anomaly feature calculations."""

    def test_shock_detection(self, sample_observations_data):
        """Test basic shock detection."""
        from sem_osc.features.shock_features import detect_shocks

        df = sample_observations_data
        result = detect_shocks(df, threshold=2.0)

        assert 'shock' in result.columns
        assert result['shock'].dtype in [np.float64, np.float32]

    def test_shock_threshold(self, sample_observations_data):
        """Test that shock detection respects threshold."""
        from sem_osc.features.shock_features import detect_shocks

        df = sample_observations_data

        # With very high threshold, should detect few/no shocks
        result_high = detect_shocks(df, threshold=10.0)
        high_shock_count = (result_high['shock'].abs() > 0.1).sum()

        # With low threshold, should detect more shocks
        result_low = detect_shocks(df, threshold=1.0)
        low_shock_count = (result_low['shock'].abs() > 0.1).sum()

        assert low_shock_count >= high_shock_count


class TestNormalization:
    """Test feature normalization."""

    def test_normalize_features(self, sample_features_data):
        """Test feature normalization to [0, 1] range."""
        from sem_osc.features.normalize import normalize_features

        df = sample_features_data
        result = normalize_features(df, columns=['sun_sin', 'moon_sin'])

        assert 'sun_sin_norm' in result.columns
        assert 'moon_sin_norm' in result.columns

        assert result['sun_sin_norm'].min() >= 0.0
        assert result['sun_sin_norm'].max() <= 1.0
        assert result['moon_sin_norm'].min() >= 0.0
        assert result['moon_sin_norm'].max() <= 1.0

    def test_normalize_preserves_relationships(self):
        """Test that normalization preserves relative relationships."""
        from sem_osc.features.normalize import normalize_features

        df = pd.DataFrame({
            'date': pd.date_range('2024-01-01', periods=5),
            'value': [1, 2, 3, 4, 5],
        })

        result = normalize_features(df, columns=['value'])

        # Relative order should be preserved
        assert result['value_norm'].is_monotonic_increasing
        # Min should map to 0, max to 1
        assert result['value_norm'].min() == 0.0
        assert result['value_norm'].max() == 1.0

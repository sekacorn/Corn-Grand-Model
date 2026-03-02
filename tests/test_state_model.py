"""
Tests for the S(t) state model.
"""
import pytest


class TestStateModel:
    """Test the S(t) state computation."""

    def test_compute_state_basic(self, sample_features_data):
        """Test basic state computation."""
        from sem_osc.model.s_state import compute_state

        df = sample_features_data
        weights = {
            'a': 0.9,
            'b': 0.3,
            'c': 0.1,
            'd': 0.2,
            'e': 0.1,
            'bias': 0.0
        }

        result = compute_state(df, weights)

        assert 's' in result.columns
        assert len(result) == len(df)
        assert not result['s'].isna().any()

    def test_compute_state_memory_coefficient(self, sample_features_data):
        """Test that memory coefficient affects smoothness."""
        from sem_osc.model.s_state import compute_state

        df = sample_features_data

        # High memory = smoother
        weights_high = {
            'a': 0.99,
            'b': 0.3,
            'c': 0.1,
            'd': 0.2,
            'e': 0.1,
            'bias': 0.0
        }
        result_high = compute_state(df, weights_high)

        # Low memory = more reactive
        weights_low = {
            'a': 0.5,
            'b': 0.3,
            'c': 0.1,
            'd': 0.2,
            'e': 0.1,
            'bias': 0.0
        }
        result_low = compute_state(df, weights_low)

        # Higher memory should have lower variance
        var_high = result_high['s'].var()
        var_low = result_low['s'].var()

        # This relationship should hold for most cases
        assert var_high <= var_low * 1.5

    def test_compute_state_bias(self, sample_features_data):
        """Test that bias shifts the state values."""
        from sem_osc.model.s_state import compute_state

        df = sample_features_data

        weights_zero_bias = {
            'a': 0.9,
            'b': 0.3,
            'c': 0.1,
            'd': 0.2,
            'e': 0.1,
            'bias': 0.0
        }
        result_zero = compute_state(df, weights_zero_bias)

        weights_pos_bias = {
            'a': 0.9,
            'b': 0.3,
            'c': 0.1,
            'd': 0.2,
            'e': 0.1,
            'bias': 10.0
        }
        result_pos = compute_state(df, weights_pos_bias)

        # Mean should be roughly shifted by bias amount
        mean_diff = result_pos['s'].mean() - result_zero['s'].mean()
        assert mean_diff > 5.0  # Should be positive and significant

    def test_compute_state_weights_validation(self, sample_features_data):
        """Test that invalid weights raise errors."""
        from sem_osc.model.s_state import compute_state

        df = sample_features_data

        # Memory coefficient should be in [0, 1]
        with pytest.raises((ValueError, AssertionError)):
            weights = {
                'a': 1.5,  # Invalid
                'b': 0.3,
                'c': 0.1,
                'd': 0.2,
                'e': 0.1,
                'bias': 0.0
            }
            compute_state(df, weights)


class TestFitWeights:
    """Test weight fitting functionality."""

    def test_fit_weights_basic(self, sample_features_data, sample_state_series):
        """Test basic weight fitting."""
        from sem_osc.model.fit_weights import fit_weights

        features_df = sample_features_data
        target_df = sample_state_series

        # Merge on date
        df = features_df.merge(target_df, on='date')

        weights, metrics = fit_weights(df, target_col='s', train_split=0.8)

        assert 'a' in weights
        assert 'b' in weights
        assert 'c' in weights
        assert 'd' in weights
        assert 'e' in weights

        # Memory coefficient should be in valid range
        assert 0.0 <= weights['a'] <= 1.0

        # Metrics should be present
        assert 'train_r2' in metrics
        assert 'test_r2' in metrics

    def test_fit_weights_reproducibility(self, sample_features_data, sample_state_series):
        """Test that fitting is reproducible."""
        from sem_osc.model.fit_weights import fit_weights

        features_df = sample_features_data
        target_df = sample_state_series
        df = features_df.merge(target_df, on='date')

        weights1, _metrics1 = fit_weights(df, target_col='s', train_split=0.8, random_state=42)
        weights2, _metrics2 = fit_weights(df, target_col='s', train_split=0.8, random_state=42)

        for key in ['a', 'b', 'c', 'd', 'e']:
            assert abs(weights1[key] - weights2[key]) < 1e-6


class TestBacktest:
    """Test backtesting functionality."""

    def test_backtest_basic(self, sample_features_data, sample_state_series):
        """Test basic backtesting."""
        from sem_osc.model.backtest import run_backtest

        features_df = sample_features_data
        target_df = sample_state_series
        df = features_df.merge(target_df, on='date')

        weights = {
            'a': 0.9,
            'b': 0.3,
            'c': 0.1,
            'd': 0.2,
            'e': 0.1,
            'bias': 0.0
        }

        result = run_backtest(df, weights, target_col='s')

        assert 's_predicted' in result.columns
        assert 's_actual' in result.columns
        assert 'error' in result.columns
        assert len(result) == len(df)

    def test_backtest_metrics(self, sample_features_data, sample_state_series):
        """Test that backtest produces reasonable metrics."""
        from sem_osc.model.backtest import run_backtest, compute_metrics

        features_df = sample_features_data
        target_df = sample_state_series
        df = features_df.merge(target_df, on='date')

        weights = {
            'a': 0.9,
            'b': 0.3,
            'c': 0.1,
            'd': 0.2,
            'e': 0.1,
            'bias': 0.0
        }

        result = run_backtest(df, weights, target_col='s')
        metrics = compute_metrics(result)

        assert 'rmse' in metrics
        assert 'mae' in metrics
        assert 'r2' in metrics

        # Metrics should be reasonable
        assert metrics['rmse'] >= 0.0
        assert metrics['mae'] >= 0.0
        assert -1.0 <= metrics['r2'] <= 1.0


class TestForecast:
    """Test forecasting functionality."""

    def test_forecast_naive(self, sample_state_series):
        """Test naive forecasting (last value repeated)."""
        from sem_osc.model.forecast import forecast_naive

        df = sample_state_series
        horizon = 30

        result = forecast_naive(df, horizon=horizon, value_col='s')

        assert len(result) == horizon
        assert 's_forecast' in result.columns
        # All forecast values should equal the last observed value
        assert (result['s_forecast'] == df['s'].iloc[-1]).all()

    def test_forecast_horizon(self, sample_state_series):
        """Test that forecast produces correct number of periods."""
        from sem_osc.model.forecast import forecast_naive

        df = sample_state_series

        for horizon in [7, 30, 90]:
            result = forecast_naive(df, horizon=horizon, value_col='s')
            assert len(result) == horizon

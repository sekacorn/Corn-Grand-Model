"""
Tests for storage and database operations.
"""
import pandas as pd
from pathlib import Path
from datetime import datetime
import shutil
import uuid


class TestDuckDBStore:
    """Test DuckDB storage operations."""

    def test_init_database(self, temp_db_path):
        """Test database initialization."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()

        # Should create the database file
        import os
        assert os.path.exists(temp_db_path)

    def test_store_and_retrieve_observations(self, temp_db_path, sample_observations_data):
        """Test storing and retrieving observations."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()

        # Store data
        store.store_observations(sample_observations_data, source='test_source')

        # Retrieve data
        result = store.get_observations(source='test_source')

        assert len(result) == len(sample_observations_data)
        assert 'date' in result.columns
        assert 'temperature' in result.columns

    def test_store_and_retrieve_features(self, temp_db_path, sample_features_data):
        """Test storing and retrieving features."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()

        # Store data
        store.store_features(sample_features_data)

        # Retrieve data
        result = store.get_features()

        assert len(result) == len(sample_features_data)
        assert 'date' in result.columns
        assert 'sun_sin' in result.columns
        assert 'moon_sin' in result.columns

    def test_store_and_retrieve_state(self, temp_db_path, sample_state_series):
        """Test storing and retrieving state series."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()

        weights = {
            'a': 0.9,
            'b': 0.3,
            'c': 0.1,
            'd': 0.2,
            'e': 0.1,
            'bias': 0.0
        }

        # Store data
        store.store_state(sample_state_series, weights=weights)

        # Retrieve data
        result = store.get_state()

        assert len(result) == len(sample_state_series)
        assert 'date' in result.columns
        assert 's' in result.columns

    def test_date_filtering(self, temp_db_path, sample_observations_data):
        """Test filtering data by date range."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()

        store.store_observations(sample_observations_data, source='test_source')

        # Filter to first quarter
        start_date = datetime(2024, 1, 1)
        end_date = datetime(2024, 3, 31)

        result = store.get_observations(
            source='test_source',
            start_date=start_date,
            end_date=end_date
        )

        assert len(result) <= 91  # Max days in Q1
        assert result['date'].min() >= pd.Timestamp(start_date)
        assert result['date'].max() <= pd.Timestamp(end_date)

    def test_duplicate_prevention(self, temp_db_path, sample_observations_data):
        """Test that storing duplicate data doesn't create duplicates."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()

        # Store same data twice
        store.store_observations(sample_observations_data, source='test_source')
        store.store_observations(sample_observations_data, source='test_source')

        result = store.get_observations(source='test_source')

        # Should only have one copy
        assert len(result) == len(sample_observations_data)

    def test_empty_table_handling(self, temp_db_path):
        """Test handling of empty tables."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()

        # Try to retrieve from empty tables
        observations = store.get_observations(source='nonexistent')
        features = store.get_features()
        state = store.get_state()

        assert len(observations) == 0
        assert len(features) == 0
        assert len(state) == 0


class TestDataExport:
    """Test data export functionality."""

    def test_export_to_csv(self, temp_db_path, sample_observations_data):
        """Test exporting data to CSV."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()
        store.store_observations(sample_observations_data, source='test_source')

        # Export
        export_dir = Path(".tmp") / "test_storage_exports" / f"csv_{uuid.uuid4().hex}"
        export_dir.mkdir(parents=True, exist_ok=True)
        output_file = export_dir / "export.csv"
        store.export_observations_to_csv(str(output_file), source='test_source')

        # Read back
        result = pd.read_csv(output_file)
        assert len(result) == len(sample_observations_data)
        shutil.rmtree(export_dir, ignore_errors=True)

    def test_export_to_parquet(self, temp_db_path, sample_observations_data):
        """Test exporting data to Parquet."""
        from sem_osc.storage.duckdb_store import DuckDBStore

        store = DuckDBStore(temp_db_path)
        store.init_db()
        store.store_observations(sample_observations_data, source='test_source')

        # Export
        export_dir = Path(".tmp") / "test_storage_exports" / f"parquet_{uuid.uuid4().hex}"
        export_dir.mkdir(parents=True, exist_ok=True)
        output_file = export_dir / "export.parquet"
        store.export_observations_to_parquet(str(output_file), source='test_source')

        # Read back
        result = pd.read_parquet(output_file)
        assert len(result) == len(sample_observations_data)
        shutil.rmtree(export_dir, ignore_errors=True)

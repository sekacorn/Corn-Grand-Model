"""
Tests for Prediction Registry module.

Covers prediction lifecycle (add, close), scorecard computation,
duplicate detection, summary text formatting, and persistence round-trips.
"""

import pytest

from sem_osc.model.predictions import (
    Prediction,
    add_prediction,
    close_prediction,
    get_scorecard,
    load_predictions,
    save_predictions,
    summary_text,
)


@pytest.fixture(autouse=True)
def _use_tmp_json(tmp_path, monkeypatch):
    """Redirect predictions storage to a temp file for every test."""
    monkeypatch.setattr(
        "sem_osc.model.predictions.PREDICTIONS_JSON", tmp_path / "predictions.json"
    )


def _make_prediction(pred_id: str = "TEST-001", **overrides) -> Prediction:
    """Factory helper -- returns a valid Prediction with sensible defaults."""
    defaults = dict(
        id=pred_id,
        filed_date="",
        model_version="test",
        window_start=2026,
        window_end=2030,
        region="Test region",
        outcome_variable="FAO FPI",
        threshold="FPI > 130",
        falsification="FPI < 115",
        mechanism="Test mechanism",
        confidence="MEDIUM",
        filed_by="test",
    )
    defaults.update(overrides)
    return Prediction(**defaults)


# ------------------------------------------------------------------
# Core lifecycle tests
# ------------------------------------------------------------------


class TestAddPrediction:
    """Tests for adding predictions."""

    def test_add_prediction(self):
        """Prediction is saved and retrievable."""
        add_prediction(_make_prediction("TEST-001"))
        loaded = load_predictions()
        assert len(loaded) == 1
        assert loaded[0].id == "TEST-001"
        assert loaded[0].status == "PENDING"

    def test_add_sets_filed_date(self):
        """Filed date is set automatically on add."""
        pred = _make_prediction("TEST-002")
        assert pred.filed_date == ""
        add_prediction(pred)
        loaded = load_predictions()
        assert loaded[0].filed_date != ""

    def test_add_duplicate_raises(self):
        """Cannot add a prediction with a duplicate ID."""
        add_prediction(_make_prediction("TEST-DUP"))
        with pytest.raises(ValueError, match="already exists"):
            add_prediction(_make_prediction("TEST-DUP"))

    def test_add_multiple(self):
        """Multiple predictions can be added."""
        add_prediction(_make_prediction("TEST-A"))
        add_prediction(_make_prediction("TEST-B"))
        add_prediction(_make_prediction("TEST-C"))
        loaded = load_predictions()
        assert len(loaded) == 3
        assert {p.id for p in loaded} == {"TEST-A", "TEST-B", "TEST-C"}


class TestClosePrediction:
    """Tests for closing predictions."""

    def test_close_confirmed(self):
        """Closing a prediction as CONFIRMED updates status, notes, and closed_date."""
        add_prediction(_make_prediction("TEST-CLOSE"))
        close_prediction("TEST-CLOSE", "CONFIRMED", "FPI hit 145 in Q2 2028")
        loaded = load_predictions()
        assert loaded[0].status == "CONFIRMED"
        assert loaded[0].outcome_notes == "FPI hit 145 in Q2 2028"
        assert loaded[0].closed_date is not None

    def test_close_falsified(self):
        """Closing a prediction as FALSIFIED works."""
        add_prediction(_make_prediction("TEST-FALSE"))
        close_prediction("TEST-FALSE", "FALSIFIED", "FPI stayed below 115")
        loaded = load_predictions()
        assert loaded[0].status == "FALSIFIED"

    def test_close_partial(self):
        """Closing a prediction as PARTIAL works."""
        add_prediction(_make_prediction("TEST-PARTIAL"))
        close_prediction("TEST-PARTIAL", "PARTIAL", "Threshold met in 1 of 5 years")
        loaded = load_predictions()
        assert loaded[0].status == "PARTIAL"

    def test_close_invalid_status_raises(self):
        """Cannot close with an invalid status."""
        add_prediction(_make_prediction("TEST-BAD"))
        with pytest.raises(ValueError, match="status must be one of"):
            close_prediction("TEST-BAD", "INVALID", "notes")

    def test_close_nonexistent_raises(self):
        """Cannot close a prediction that does not exist."""
        with pytest.raises(ValueError, match="not found"):
            close_prediction("NOPE-999", "CONFIRMED", "notes")


# ------------------------------------------------------------------
# Scorecard tests
# ------------------------------------------------------------------


class TestScorecard:
    """Tests for the scorecard."""

    def test_scorecard_empty(self):
        """Scorecard returns None hit rate when no predictions exist."""
        sc = get_scorecard()
        assert sc["advance_hit_rate"] is None
        assert sc["total_predictions"] == 0

    def test_scorecard_all_pending(self):
        """Hit rate is None when all predictions are still pending."""
        add_prediction(_make_prediction("TEST-P1"))
        add_prediction(_make_prediction("TEST-P2"))
        sc = get_scorecard()
        assert sc["total_predictions"] == 2
        assert sc["pending"] == 2
        assert sc["closed"] == 0
        assert sc["advance_hit_rate"] is None

    def test_scorecard_with_closed(self):
        """Hit rate computed correctly with mixed outcomes."""
        add_prediction(_make_prediction("TEST-S1"))
        add_prediction(_make_prediction("TEST-S2"))
        add_prediction(_make_prediction("TEST-S3"))
        close_prediction("TEST-S1", "CONFIRMED", "hit")
        close_prediction("TEST-S2", "FALSIFIED", "miss")
        sc = get_scorecard()
        assert sc["total_predictions"] == 3
        assert sc["pending"] == 1
        assert sc["closed"] == 2
        assert sc["confirmed"] == 1
        assert sc["falsified"] == 1
        assert sc["advance_hit_rate"] == 0.5

    def test_scorecard_all_closed_with_partial(self):
        """Scorecard computes correct hit rate with all three outcome types."""
        add_prediction(_make_prediction("TEST-AC1"))
        add_prediction(_make_prediction("TEST-AC2"))
        add_prediction(_make_prediction("TEST-AC3"))
        close_prediction("TEST-AC1", "CONFIRMED", "Hit threshold")
        close_prediction("TEST-AC2", "FALSIFIED", "Below threshold")
        close_prediction("TEST-AC3", "PARTIAL", "Partial match")
        sc = get_scorecard()
        assert sc["total_predictions"] == 3
        assert sc["closed"] == 3
        assert sc["confirmed"] == 1
        assert sc["falsified"] == 1
        assert sc["partial"] == 1
        assert sc["advance_hit_rate"] == pytest.approx(1 / 3)

    def test_scorecard_mixed_pending_and_closed(self):
        """Hit rate only considers closed predictions, not pending ones."""
        add_prediction(_make_prediction("TEST-MPC1"))
        add_prediction(_make_prediction("TEST-MPC2"))
        close_prediction("TEST-MPC1", "CONFIRMED", "Hit")
        # TEST-MPC2 stays PENDING
        sc = get_scorecard()
        assert sc["total_predictions"] == 2
        assert sc["pending"] == 1
        assert sc["closed"] == 1
        assert sc["advance_hit_rate"] == 1.0

    def test_scorecard_perfect(self):
        """100% hit rate when all confirmed."""
        add_prediction(_make_prediction("TEST-P"))
        close_prediction("TEST-P", "CONFIRMED", "nailed it")
        sc = get_scorecard()
        assert sc["advance_hit_rate"] == 1.0


# ------------------------------------------------------------------
# Summary text
# ------------------------------------------------------------------


class TestSummaryText:
    """Tests for the summary text output."""

    def test_summary_text_empty(self):
        """Summary text works with no predictions."""
        text = summary_text()
        assert "Prediction Registry" in text
        assert "N/A" in text

    def test_summary_text_with_data(self):
        """Summary text reflects actual counts."""
        add_prediction(_make_prediction("TEST-T1"))
        add_prediction(_make_prediction("TEST-T2"))
        close_prediction("TEST-T1", "CONFIRMED", "hit")
        text = summary_text()
        assert "Filed:     2" in text
        assert "Confirmed: 1" in text
        assert "100%" in text


# ------------------------------------------------------------------
# Persistence round-trip
# ------------------------------------------------------------------


class TestPersistence:
    """Tests for save/load persistence."""

    def test_save_and_load_roundtrip(self):
        """Predictions survive a save/load round-trip without data loss."""
        original = _make_prediction(
            "RT-001",
            filed_date="2026-03-01",
            outcome_notes="some notes",
            closed_date="2028-06-15",
            status="CONFIRMED",
        )
        save_predictions([original])

        loaded = load_predictions()
        assert len(loaded) == 1
        p = loaded[0]
        assert p.id == "RT-001"
        assert p.filed_date == "2026-03-01"
        assert p.status == "CONFIRMED"
        assert p.outcome_notes == "some notes"
        assert p.closed_date == "2028-06-15"
        assert p.window_start == 2026
        assert p.window_end == 2030

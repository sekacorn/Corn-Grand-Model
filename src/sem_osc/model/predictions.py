"""
Prediction Registry
Manages advance predictions, scoring, and status tracking.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path
from typing import Optional

PREDICTIONS_JSON = Path(__file__).resolve().parents[3] / "data" / "predictions.json"


@dataclass
class Prediction:
    id: str
    filed_date: str  # ISO format YYYY-MM-DD
    model_version: str
    window_start: int  # year
    window_end: int  # year
    region: str
    outcome_variable: str
    threshold: str  # plain language description
    falsification: str  # plain language — what would prove it wrong
    mechanism: str
    confidence: str  # LOW / LOW-MEDIUM / MEDIUM / HIGH
    filed_by: str
    status: str = "PENDING"  # PENDING / CONFIRMED / FALSIFIED / PARTIAL
    outcome_notes: str = ""
    closed_date: Optional[str] = None
    # S(t) evaluation criteria (optional, for auto-evaluation against state data)
    s_signal: Optional[str] = None  # "overall", "shock", "sun", "moon", "interaction", "memory"
    s_threshold_value: Optional[float] = None  # numeric threshold
    s_direction: Optional[str] = None  # "above" or "below"
    s_consecutive_days: Optional[int] = None  # consecutive days required to trigger


def load_predictions() -> list[Prediction]:
    """Load predictions from JSON store."""
    if not PREDICTIONS_JSON.exists():
        return []
    with open(PREDICTIONS_JSON) as f:
        data = json.load(f)
    return [Prediction(**p) for p in data]


def save_predictions(predictions: list[Prediction]) -> None:
    """Persist predictions to JSON store."""
    PREDICTIONS_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(PREDICTIONS_JSON, "w") as f:
        json.dump([asdict(p) for p in predictions], f, indent=2)


def add_prediction(prediction: Prediction) -> None:
    """Add a new prediction. Filed date is set automatically."""
    prediction.filed_date = date.today().isoformat()
    predictions = load_predictions()
    ids = {p.id for p in predictions}
    if prediction.id in ids:
        raise ValueError(f"Prediction {prediction.id} already exists.")
    predictions.append(prediction)
    save_predictions(predictions)


def close_prediction(
    pred_id: str,
    status: str,
    outcome_notes: str,
) -> None:
    """
    Close a prediction with outcome.
    status must be: CONFIRMED / FALSIFIED / PARTIAL
    """
    allowed = {"CONFIRMED", "FALSIFIED", "PARTIAL"}
    if status not in allowed:
        raise ValueError(f"status must be one of {allowed}")
    predictions = load_predictions()
    for p in predictions:
        if p.id == pred_id:
            p.status = status
            p.outcome_notes = outcome_notes
            p.closed_date = date.today().isoformat()
            save_predictions(predictions)
            return
    raise ValueError(f"Prediction {pred_id} not found.")


def get_scorecard() -> dict:
    """
    Return honest scoring of advance predictions.
    Excludes PENDING (not yet closed).
    """
    predictions = load_predictions()
    closed = [p for p in predictions if p.status != "PENDING"]
    confirmed = [p for p in closed if p.status == "CONFIRMED"]
    falsified = [p for p in closed if p.status == "FALSIFIED"]
    partial = [p for p in closed if p.status == "PARTIAL"]

    total_closed = len(closed)
    hit_rate = len(confirmed) / total_closed if total_closed > 0 else None

    return {
        "total_predictions": len(predictions),
        "pending": len([p for p in predictions if p.status == "PENDING"]),
        "closed": total_closed,
        "confirmed": len(confirmed),
        "falsified": len(falsified),
        "partial": len(partial),
        "advance_hit_rate": hit_rate,
        "target_hit_rate": 0.70,
        "target_date": "2035",
        "note": (
            "Hit rate is None until first predictions close. "
            "Registry opened 2026-02-28."
        ),
    }


def summary_text() -> str:
    """Plain text scorecard for reports and UI display."""
    sc = get_scorecard()
    rate = (
        f"{sc['advance_hit_rate']:.0%}"
        if sc["advance_hit_rate"] is not None
        else "N/A (no closed predictions yet)"
    )
    return (
        f"Prediction Registry - Corn's Grand Model\n"
        f"  Filed:     {sc['total_predictions']}\n"
        f"  Pending:   {sc['pending']}\n"
        f"  Closed:    {sc['closed']}\n"
        f"  Confirmed: {sc['confirmed']}\n"
        f"  Falsified: {sc['falsified']}\n"
        f"  Hit rate:  {rate}\n"
        f"  Target:    >=70% by {sc['target_date']}\n"
    )

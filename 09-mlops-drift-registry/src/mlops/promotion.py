"""Champion/challenger promotion gates.

A challenger is promoted only if, on the SAME recent labelled holdout:
  1. it beats the champion's AUC by at least ``min_gain`` (avoids churn from noise);
  2. its absolute AUC is at least ``min_auc`` (sanity floor);
  3. its Brier score (calibration) is not worse than the champion's by more than ``max_brier_regress``.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Gate:
    min_gain: float = 0.005
    min_auc: float = 0.60
    max_brier_regress: float = 0.01


@dataclass(frozen=True)
class Decision:
    promote: bool
    reasons: list[str]


def decide(champion: dict, challenger: dict, gate: Gate = Gate()) -> Decision:
    reasons: list[str] = []
    if challenger["auc"] < gate.min_auc:
        reasons.append(f"auc {challenger['auc']} below floor {gate.min_auc}")
    if challenger["auc"] - champion["auc"] < gate.min_gain:
        reasons.append(f"auc gain {challenger['auc'] - champion['auc']:.4f} < required {gate.min_gain}")
    if challenger["brier"] - champion["brier"] > gate.max_brier_regress:
        reasons.append("brier score regressed beyond tolerance")
    return Decision(promote=not reasons, reasons=reasons or ["all gates passed"])

#!/usr/bin/env python3
"""
BISAP Serial Tracker — Corrected 5-Component Score with Trajectory Analysis
Implements the true BISAP score (Wu et al. 2007): BUN>25 mg/dL, Impaired mental
status (GCS<15), SIRS>=2, Age>60, Pleural effusion. Adds mortality tiering and
serial escalation logic across the first 72 hours.

Zero-dependency. Author: Dr. Abu Suraih Sakhri. License: MIT.
"""
import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional


SIRS_CRITERIA = {
    "temperature_gt_38_or_lt_36": False,
    "hr_gt_90": False,
    "rr_gt_20_or_paco2_lt_32": False,
    "wbc_gt_12k_lt_4k_or_bands_gt_10pct": False,
}

# Published BISAP mortality by score (approx, pooled validation cohorts)
MORTALITY_TABLE = {
    0: {"mortality_pct": 0.0, "tier": "minimal"},
    1: {"mortality_pct": 1.9, "tier": "low"},
    2: {"mortality_pct": 2.8, "tier": "low"},
    3: {"mortality_pct": 5.3, "tier": "elevated"},
    4: {"mortality_pct": 11.5, "tier": "high"},
    5: {"mortality_pct": 25.0, "tier": "very_high"},
}


@dataclass
class BISAPComponents:
    hours_since_admission: float
    bun_mg_dl: Optional[float] = None          # > 25 scores 1
    gcs: Optional[int] = None                  # < 15 scores 1
    sirs_flags: Dict[str, bool] = field(default_factory=dict)
    age_years: Optional[float] = None          # > 60 scores 1
    pleural_effusion: bool = False             # imaging finding

    def score(self) -> Dict[str, Any]:
        components: Dict[str, bool] = {}
        detail = []

        bun_pos = self.bun_mg_dl is not None and self.bun_mg_dl > 25.0
        components["bun_gt_25"] = bun_pos

        mental_pos = self.gcs is not None and self.gcs < 15
        components["impaired_mental_status"] = mental_pos

        n_sirs = sum(1 for v in self.sirs_flags.values() if v)
        sirs_pos = n_sirs >= 2
        components["sirs_ge_2"] = sirs_pos

        age_pos = self.age_years is not None and self.age_years > 60
        components["age_gt_60"] = age_pos

        components["pleural_effusion"] = bool(self.pleural_effusion)

        bisap = sum(components.values())
        row = MORTALITY_TABLE.get(bisap, MORTALITY_TABLE[5])
        return {
            "hours_since_admission": self.hours_since_admission,
            "components": {k: int(v) for k, v in components.items()},
            "component_detail": detail,
            "sirs_criteria_met": n_sirs,
            "bisap_score": bisap,
            "estimated_mortality_pct": row["mortality_pct"],
            "risk_tier": row["tier"],
        }


def serial_trajectory(scores: List[BISAPComponents]) -> Dict[str, Any]:
    """Analyze evolution across admission timepoints; generate escalation alerts."""
    if not scores:
        return {"error": "no timepoints supplied"}
    results = [s.score() for s in scores]
    alerts = []
    first, last = results[0], results[-1]

    for prev, curr in zip(results, results[1:]):
        if prev["bisap_score"] < 3 <= curr["bisap_score"] and curr["hours_since_admission"] <= 24:
            alerts.append({
                "severity": "CRITICAL_ACTION_REQUIRED",
                "title": f"BISAP rose to {curr['bisap_score']} within "
                         f"{curr['hours_since_admission']:.0f}h of admission",
                "recommendation": "Critical care consult; aggressive fluid resuscitation per IAP/APA",
            })
        if curr["components"].get("sirs_ge_2"):
            if curr["hours_since_admission"] >= 48:
                alerts.append({
                    "severity": "WARNING",
                    "title": "SIRS persisting beyond 48h",
                    "recommendation": "Screen for organ failure (Atlanta criteria); consider ICU transfer",
                })

    persistent_sirs = all(r["sirs_criteria_met"] >= 2 for r in results) and \
                      last["hours_since_admission"] - first["hours_since_admission"] >= 48
    peak = max(r["bisap_score"] for r in results)

    disposition = _disposition(last, peak)
    return {
        "tool": "bisap-pancreatitis-score/enriched-serial",
        "timepoints": [
            {k: r[k] for k in ("hours_since_admission", "bisap_score",
                               "estimated_mortality_pct", "risk_tier")}
            for r in results
        ],
        "score_trend": [r["bisap_score"] for r in results],
        "peak_score": peak,
        "persistent_sirs_48h": persistent_sirs,
        "escalation_alerts": alerts,
        "disposition_recommendation": disposition,
    }


def _disposition(latest: Dict[str, Any], peak: int) -> str:
    s = latest["bisap_score"]
    if s >= 4 or peak >= 5:
        return "ICU admission; monitor for persistent organ failure and necrosis"
    if s == 3:
        return "Step-down unit or high-acuity floor with q6h reassessment"
    if s == 2:
        return "Monitored ward bed; early enteral nutrition if tolerated"
    return "Standard ward care; consider early discharge pathway if afebrile and tolerating PO"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Corrected BISAP serial tracker demo")
    ap.add_argument("--bun", type=float, default=28)
    ap.add_argument("--gcs", type=int, default=15)
    ap.add_argument("--age", type=float, default=64)
    args = ap.parse_args()

    t0 = BISAPComponents(hours_since_admission=0, bun_mg_dl=args.bun, gcs=args.gcs,
                         sirs_flags={"hr_gt_90": True, "temperature_gt_38_or_lt_36": True},
                         age_years=args.age, pleural_effusion=False)
    t24 = BISAPComponents(hours_since_admission=24, bun_mg_dl=34, gcs=13,
                          sirs_flags={"hr_gt_90": True, "wbc_gt_12k_lt_4k_or_bands_gt_10pct": True,
                                      "rr_gt_20_or_paco2_lt_32": True},
                          age_years=args.age, pleural_effusion=True)
    t48 = BISAPComponents(hours_since_admission=48, bun_mg_dl=30, gcs=14,
                          sirs_flags={"hr_gt_90": True, "wbc_gt_12k_lt_4k_or_bands_gt_10pct": True},
                          age_years=args.age, pleural_effusion=True)
    print(json.dumps(t0.score(), indent=2))
    print(json.dumps(serial_trajectory([t0, t24, t48]), indent=2))

"""
Unit and Integration Tests for BISAP Pancreatitis Score.
Verifies criteria according to Wu et al., Gut 2008:
  - BUN > 25 mg/dL (8.9 mmol/L)
  - Impaired mental status (GCS < 15)
  - SIRS criteria (>=2 met)
  - Age > 60 years
  - Pleural effusion on imaging
"""
import os
import sys
import tempfile
import pytest
from pathlib import Path

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

import bisap
import cli
from serial_bisap_tracker import BISAPComponents, serial_trajectory


def test_zero_score():
    """All criteria negative -> BISAP 0, minimal risk (~0.1% mortality)."""
    patient = {
        "age": 45,
        "bun": 14.0,
        "gcs": 15,
        "temp": 37.0,
        "hr": 75,
        "rr": 16,
        "wbc": 7500,
        "pleural_effusion": False,
    }
    result = bisap.calculate_score(patient)
    assert result["score"] == 0
    assert result["tier"] == "minimal"
    assert result["mortality_pct"] == 0.1
    assert not any(result["components"].values())


def test_single_criterion_age():
    """Only age > 60 -> BISAP 1, low risk (~0.4% mortality)."""
    patient = {
        "age": 68,
        "bun": 15.0,
        "gcs": 15,
        "pleural_effusion": 0,
        "sirs_criteria_met": 0,
    }
    result = bisap.calculate_score(patient)
    assert result["score"] == 1
    assert result["tier"] == "low"
    assert result["mortality_pct"] == 0.4
    assert result["components"]["age_gt_60"] is True
    assert result["components"]["bun_gt_25"] is False


def test_bun_mmol_conversion():
    """BUN provided in mmol/L (> 8.9 mmol/L cutoff)."""
    patient_high = {"bun_mmol_l": 9.5}
    patient_low = {"bun_mmol_l": 7.2}
    assert bisap.calculate_score(patient_high)["components"]["bun_gt_25"] is True
    assert bisap.calculate_score(patient_low)["components"]["bun_gt_25"] is False


def test_sirs_criteria_evaluation():
    """Verify SIRS calculation from vitals and lab values."""
    # 2 criteria met: HR > 90 and WBC > 12000
    vitals_sirs = {
        "temp": 37.2,
        "hr": 105,
        "rr": 18,
        "wbc": 14500,
    }
    assert bisap.evaluate_sirs(vitals_sirs) == 2
    res = bisap.calculate_score(vitals_sirs)
    assert res["components"]["sirs_ge_2"] is True

    # 1 criterion met: only temp > 38C
    vitals_single = {
        "temp": 38.5,
        "hr": 80,
        "rr": 16,
        "wbc": 8000,
    }
    assert bisap.evaluate_sirs(vitals_single) == 1
    res_single = bisap.calculate_score(vitals_single)
    assert res_single["components"]["sirs_ge_2"] is False


def test_maximum_bisap_score_5():
    """All 5 BISAP criteria positive -> BISAP 5, very high risk (~9.5% mortality)."""
    patient = {
        "bun": 38.0,
        "gcs": 13,
        "temp": 38.8,
        "hr": 115,
        "rr": 24,
        "wbc": 18000,
        "age": 72,
        "pleural_effusion": True,
    }
    result = bisap.calculate_score(patient)
    assert result["score"] == 5
    assert result["tier"] == "very_high"
    assert result["mortality_pct"] == 9.5
    assert all(result["components"].values())


def test_cli_calc_command(capsys):
    """Test CLI calc command output formatting."""
    exit_code = cli.main([
        "calc",
        "--bun", "32",
        "--gcs", "14",
        "--sirs", "2",
        "--age", "65",
        "--pleural-effusion"
    ])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "BISAP Score:       5 / 5" in captured.out
    assert "Risk Tier:         VERY_HIGH" in captured.out
    assert "In-Hosp Mortality: 9.5%" in captured.out


def test_cli_batch_processing():
    """Test CLI batch CSV execution with temporary files."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as in_f:
        in_path = in_f.name
        in_f.write("patient_id,age,bun,gcs,temp,hr,rr,wbc,pleural_effusion\n")
        in_f.write("TEST-01,75,32.0,14,38.5,100,24,15000,1\n")
        in_f.write("TEST-02,30,12.0,15,36.8,70,16,6000,0\n")

    out_path = in_path + "_out.csv"
    try:
        ret = cli.main(["batch", "-i", in_path, "-o", out_path])
        assert ret == 0
        assert os.path.exists(out_path)

        with open(out_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            assert len(lines) == 3  # Header + 2 data rows
            header = lines[0]
            assert "bisap_score" in header
            assert "risk_tier" in header
            assert "mortality_pct" in header

            # TEST-01: 5 points
            assert "5,very_high,9.5" in lines[1]
            # TEST-02: 0 points
            assert "0,minimal,0.1" in lines[2]
    finally:
        if os.path.exists(in_path):
            os.remove(in_path)
        if os.path.exists(out_path):
            os.remove(out_path)


def test_serial_bisap_trajectory():
    """Test serial BISAP trajectory analyzer across 0, 24, and 48 hours."""
    t0 = BISAPComponents(
        hours_since_admission=0,
        bun_mg_dl=20.0,
        gcs=15,
        sirs_flags={"hr_gt_90": False},
        age_years=55,
        pleural_effusion=False,
    )
    t24 = BISAPComponents(
        hours_since_admission=24,
        bun_mg_dl=32.0,
        gcs=14,
        sirs_flags={"hr_gt_90": True, "temperature_gt_38_or_lt_36": True},
        age_years=55,
        pleural_effusion=True,
    )
    res = serial_trajectory([t0, t24])
    assert res["peak_score"] >= 3
    assert len(res["escalation_alerts"]) >= 1
    assert "ICU" in res["disposition_recommendation"] or "Step-down" in res["disposition_recommendation"]

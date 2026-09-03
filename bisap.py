#!/usr/bin/env python3
"""
BISAP Pancreatitis Severity Score
Bedside Index for Severity in Acute Pancreatitis (BISAP) Score (Wu et al., Gut 2008).
Evaluates 5 clinical parameters within the first 24 hours of hospital admission:
  B: BUN > 25 mg/dL (8.9 mmol/L)
  I: Impaired mental status (GCS < 15 or acute disorientation / somnolence / coma)
  S: SIRS criteria (>= 2 of: Temp <36C or >38C, HR >90, RR >20 or PaCO2 <32, WBC <4000 or >12000 or >10% bands)
  A: Age > 60 years
  P: Pleural effusion present on chest imaging (X-ray/CT/ultrasound)

Stdlib only.
"""
import argparse
import csv
import json
import sys
from typing import Dict, Any, List, Optional, Union

# Wu et al. Gut 2008 observed in-hospital mortality rates by BISAP score:
# 0: ~0.1% (minimal risk)
# 1: ~0.4% (low risk)
# 2: ~1.6% (moderate risk)
# 3: ~3.6% (elevated / severe risk)
# 4: ~7.6% (high risk)
# 5: ~9.5% (very high risk)
MORTALITY_TABLE = {
    0: {"mortality_pct": 0.1, "tier": "minimal", "recommendation": "Ward care; standard hydration and close observation."},
    1: {"mortality_pct": 0.4, "tier": "low", "recommendation": "Monitored ward; goal-directed hydration, serial abdominal checks."},
    2: {"mortality_pct": 1.6, "tier": "moderate", "recommendation": "High-acuity floor or step-down unit; serial BUN/Cr, continuous pulse oximetry."},
    3: {"mortality_pct": 3.6, "tier": "elevated", "recommendation": "High risk for organ failure; ICU/step-down consult, aggressive goal-directed resuscitation."},
    4: {"mortality_pct": 7.6, "tier": "high", "recommendation": "ICU admission; continuous organ failure monitoring (Atlanta criteria), invasive monitoring."},
    5: {"mortality_pct": 9.5, "tier": "very_high", "recommendation": "Immediate ICU resuscitation; multidisciplinary GI/critical care management, surveillance for necrosis/shock."},
}

FACTORS = [
    ("BUN > 25 mg/dL", "bun_gt_25", 1),
    ("Impaired Mental Status (GCS < 15)", "impaired_mental_status", 1),
    ("SIRS >= 2 Criteria", "sirs_ge_2", 1),
    ("Age > 60", "age_gt_60", 1),
    ("Pleural Effusion", "pleural_effusion", 1),
]


def _to_bool(val: Any) -> bool:
    """Helper to convert string/numeric flags to boolean."""
    if val is None:
        return False
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    s = str(val).strip().lower()
    return s in ("1", "true", "t", "yes", "y", "positive", "pos", "present")


def evaluate_sirs(data: Dict[str, Any]) -> int:
    """
    Evaluates SIRS criteria count (0-4):
    1. Temperature < 36 C (96.8 F) or > 38 C (100.4 F)
    2. Heart rate > 90 bpm
    3. Respiratory rate > 20 breaths/min or PaCO2 < 32 mmHg
    4. WBC count < 4,000/uL, > 12,000/uL, or > 10% bands
    """
    count = 0

    # Direct SIRS count or explicit flag provided
    if "sirs_criteria_met" in data and str(data["sirs_criteria_met"]).strip():
        try:
            return int(float(data["sirs_criteria_met"]))
        except (ValueError, TypeError):
            pass

    # 1. Temperature
    temp_flag = data.get("temp_sirs") or data.get("temperature_sirs")
    if temp_flag is not None:
        if _to_bool(temp_flag):
            count += 1
    else:
        temp = data.get("temperature") or data.get("temp") or data.get("temp_c")
        if temp is not None:
            try:
                t = float(temp)
                if t > 50.0:  # Assume Fahrenheit
                    t = (t - 32) * 5 / 9
                if t < 36.0 or t > 38.0:
                    count += 1
            except (ValueError, TypeError):
                pass

    # 2. Heart rate
    hr_flag = data.get("hr_sirs") or data.get("heart_rate_sirs")
    if hr_flag is not None:
        if _to_bool(hr_flag):
            count += 1
    else:
        hr = data.get("hr") or data.get("heart_rate") or data.get("pulse")
        if hr is not None:
            try:
                if float(hr) > 90.0:
                    count += 1
            except (ValueError, TypeError):
                pass

    # 3. Respiratory rate or PaCO2
    rr_flag = data.get("rr_sirs") or data.get("resp_rate_sirs")
    if rr_flag is not None:
        if _to_bool(rr_flag):
            count += 1
    else:
        rr = data.get("rr") or data.get("respiratory_rate") or data.get("resp_rate")
        paco2 = data.get("paco2")
        rr_met = False
        if rr is not None:
            try:
                if float(rr) > 20.0:
                    rr_met = True
            except (ValueError, TypeError):
                pass
        if not rr_met and paco2 is not None:
            try:
                if float(paco2) < 32.0:
                    rr_met = True
            except (ValueError, TypeError):
                pass
        if rr_met:
            count += 1

    # 4. WBC or bands
    wbc_flag = data.get("wbc_sirs")
    if wbc_flag is not None:
        if _to_bool(wbc_flag):
            count += 1
    else:
        wbc = data.get("wbc") or data.get("white_blood_cells")
        bands = data.get("bands") or data.get("band_cells")
        wbc_met = False
        if wbc is not None:
            try:
                w = float(wbc)
                # Handle cases where WBC is in thousands (e.g., 14.5 for 14,500)
                if w < 100:
                    w = w * 1000
                if w < 4000 or w > 12000:
                    wbc_met = True
            except (ValueError, TypeError):
                pass
        if not wbc_met and bands is not None:
            try:
                if float(bands) > 10.0:
                    wbc_met = True
            except (ValueError, TypeError):
                pass
        if wbc_met:
            count += 1

    return count


def calculate_score(present: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate 5-point BISAP score from input dictionary.
    Keys can be direct criteria booleans or numerical clinical values:
      - BUN: 'bun', 'bun_mg_dl', 'bun_gt_25'
      - Impaired mental status: 'gcs', 'impaired_mental_status', 'altered_mental_status', 'ams'
      - SIRS: 'sirs', 'sirs_ge_2', or vital/lab signs (temp, hr, rr, wbc, bands, paco2)
      - Age: 'age', 'age_years', 'age_gt_60'
      - Pleural effusion: 'pleural_effusion', 'effusion', 'cxr_effusion'
    """
    # Normalize keys to lower-case and strip whitespace
    clean_data = {str(k).strip().lower(): v for k, v in present.items()}

    components: Dict[str, bool] = {}
    detail: Dict[str, int] = {}

    # 1. BUN > 25 mg/dL (8.9 mmol/L)
    bun_flag = False
    if "bun_gt_25" in clean_data:
        bun_flag = _to_bool(clean_data["bun_gt_25"])
    elif "bun" in clean_data or "bun_mg_dl" in clean_data or "blood_urea_nitrogen" in clean_data:
        val = clean_data.get("bun") if "bun" in clean_data else (clean_data.get("bun_mg_dl") or clean_data.get("blood_urea_nitrogen"))
        try:
            bun_flag = float(val) > 25.0
        except (ValueError, TypeError):
            bun_flag = _to_bool(val)
    elif "bun_mmol_l" in clean_data:
        try:
            bun_flag = float(clean_data["bun_mmol_l"]) > 8.9
        except (ValueError, TypeError):
            pass
    components["bun_gt_25"] = bun_flag
    if bun_flag:
        detail["BUN > 25 mg/dL"] = 1

    # 2. Impaired mental status (GCS < 15 or clinical disorientation)
    mental_flag = False
    if "gcs" in clean_data and clean_data["gcs"] is not None and str(clean_data["gcs"]).strip() != "":
        try:
            mental_flag = float(clean_data["gcs"]) < 15
        except (ValueError, TypeError):
            mental_flag = _to_bool(clean_data["gcs"])
    elif "impaired_mental_status" in clean_data and clean_data["impaired_mental_status"] is not None:
        mental_flag = _to_bool(clean_data["impaired_mental_status"])
    elif "altered_mental_status" in clean_data or "ams" in clean_data:
        val = clean_data.get("altered_mental_status") if "altered_mental_status" in clean_data else clean_data.get("ams")
        mental_flag = _to_bool(val)
    components["impaired_mental_status"] = mental_flag
    if mental_flag:
        detail["Impaired Mental Status (GCS < 15)"] = 1

    # 3. SIRS (Systemic Inflammatory Response Syndrome) >= 2 criteria
    sirs_flag = False
    if "sirs" in clean_data and clean_data["sirs"] is not None and str(clean_data["sirs"]).strip() != "":
        s_val = clean_data["sirs"]
        try:
            sirs_flag = float(s_val) >= 2
        except (ValueError, TypeError):
            sirs_flag = _to_bool(s_val)
    elif "sirs_ge_2" in clean_data and clean_data["sirs_ge_2"] is not None and _to_bool(clean_data["sirs_ge_2"]):
        sirs_flag = True
    else:
        sirs_met_count = evaluate_sirs(clean_data)
        sirs_flag = sirs_met_count >= 2
    components["sirs_ge_2"] = sirs_flag
    if sirs_flag:
        detail["SIRS >= 2 Criteria"] = 1

    # 4. Age > 60 years
    age_flag = False
    if "age_gt_60" in clean_data:
        age_flag = _to_bool(clean_data["age_gt_60"])
    elif "age" in clean_data or "age_years" in clean_data:
        val = clean_data.get("age") if "age" in clean_data else clean_data.get("age_years")
        try:
            age_flag = float(val) > 60.0
        except (ValueError, TypeError):
            age_flag = _to_bool(val)
    components["age_gt_60"] = age_flag
    if age_flag:
        detail["Age > 60"] = 1

    # 5. Pleural Effusion present on chest imaging
    effusion_flag = False
    if "pleural_effusion" in clean_data:
        effusion_flag = _to_bool(clean_data["pleural_effusion"])
    elif "effusion" in clean_data:
        effusion_flag = _to_bool(clean_data["effusion"])
    elif "cxr_effusion" in clean_data:
        effusion_flag = _to_bool(clean_data["cxr_effusion"])
    components["pleural_effusion"] = effusion_flag
    if effusion_flag:
        detail["Pleural Effusion"] = 1

    score = sum(1 for v in components.values() if v)
    mortality_info = MORTALITY_TABLE.get(score, MORTALITY_TABLE[5])

    return {
        "score": score,
        "tier": mortality_info["tier"],
        "mortality_pct": mortality_info["mortality_pct"],
        "recommendation": mortality_info["recommendation"],
        "components": components,
        "detail": detail,
    }


def assess_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Assess a CSV dictionary row and return evaluation dict."""
    return calculate_score(row)


def process_csv(inp: str, out: str) -> List[Dict[str, Any]]:
    """Batch process a CSV input file and save enriched BISAP results to output."""
    with open(inp, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    results = []
    output_fieldnames = list(fieldnames)
    for col in ["bisap_score", "risk_tier", "mortality_pct", "recommendation", "components_met"]:
        if col not in output_fieldnames:
            output_fieldnames.append(col)

    for row in rows:
        res = assess_row(row)
        merged = dict(row)
        merged["bisap_score"] = res["score"]
        merged["risk_tier"] = res["tier"]
        merged["mortality_pct"] = res["mortality_pct"]
        merged["recommendation"] = res["recommendation"]
        merged["components_met"] = ";".join(res["detail"].keys()) if res["detail"] else "None"
        results.append(merged)

    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=output_fieldnames)
        writer.writeheader()
        writer.writerows(results)

    return results


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bisap",
        description="BISAP Pancreatitis Severity Score (Bedside Index for Severity in Acute Pancreatitis, Wu et al. 2008)"
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    # Single patient calculation
    s = sub.add_parser("single", help="Evaluate single patient record")
    s.add_argument("--bun", type=float, help="Blood Urea Nitrogen in mg/dL (threshold > 25)")
    s.add_argument("--gcs", type=int, help="Glasgow Coma Scale (threshold < 15)")
    s.add_argument("--impaired-mental-status", action="store_true", help="Presence of impaired mental status")
    s.add_argument("--sirs", type=int, help="Number of SIRS criteria met (threshold >= 2)")
    s.add_argument("--sirs-ge-2", action="store_true", help="Explicit SIRS >= 2 flag")
    s.add_argument("--age", type=float, help="Patient age in years (threshold > 60)")
    s.add_argument("--pleural-effusion", action="store_true", help="Pleural effusion present on imaging")
    s.add_argument("--temp", type=float, help="Body temperature in Celsius (<36 or >38)")
    s.add_argument("--hr", type=float, help="Heart rate in bpm (>90)")
    s.add_argument("--rr", type=float, help="Respiratory rate in breaths/min (>20)")
    s.add_argument("--wbc", type=float, help="White blood cell count /uL (<4000 or >12000)")
    s.add_argument("--json", type=str, help="Raw JSON dictionary containing patient clinical fields")

    # Batch CSV calculation
    b = sub.add_parser("batch", help="Batch process a CSV cohort file")
    b.add_argument("-i", "--input", required=True, help="Input CSV path")
    b.add_argument("-o", "--output", required=True, help="Output CSV path")

    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.cmd == "single":
        if args.json:
            present = json.loads(args.json)
        else:
            present = {k: v for k, v in vars(args).items() if v is not None and k not in ("cmd", "json")}
        res = calculate_score(present)
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "batch":
        res = process_csv(args.input, args.output)
        print(f"Processed {len(res)} patient records -> {args.output}")
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())

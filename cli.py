"""
Command Line Interface for BISAP Pancreatitis Score.
Bedside Index for Severity in Acute Pancreatitis (Wu et al. Gut 2008).
"""
import argparse
import csv
import json
import sys
from typing import Optional, List
import bisap


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bisap-pancreatitis-score",
        description="Bedside Index for Severity in Acute Pancreatitis (BISAP) CLI"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Calculate / single
    p_calc = subparsers.add_parser("calc", help="Evaluate single patient record")
    p_calc.add_argument("--bun", type=float, help="BUN in mg/dL (threshold > 25)")
    p_calc.add_argument("--gcs", type=int, help="Glasgow Coma Scale (threshold < 15)")
    p_calc.add_argument("--impaired-mental-status", action="store_true", help="Impaired mental status present")
    p_calc.add_argument("--sirs", type=int, help="SIRS criteria met count (threshold >= 2)")
    p_calc.add_argument("--sirs-ge-2", action="store_true", help="SIRS >= 2 criteria present")
    p_calc.add_argument("--age", type=float, help="Patient age in years (threshold > 60)")
    p_calc.add_argument("--pleural-effusion", action="store_true", help="Pleural effusion present on imaging")
    p_calc.add_argument("--temp", type=float, help="Temperature in C (<36 or >38)")
    p_calc.add_argument("--hr", type=float, help="Heart rate in bpm (>90)")
    p_calc.add_argument("--rr", type=float, help="Respiratory rate in breaths/min (>20)")
    p_calc.add_argument("--wbc", type=float, help="WBC count /uL (<4000 or >12000)")
    p_calc.add_argument("--json", type=str, help="Raw JSON dictionary containing patient clinical fields")

    # Batch
    p_batch = subparsers.add_parser("batch", help="Batch process CSV records with BISAP evaluation")
    p_batch.add_argument("-i", "--input", required=True, help="Input CSV path")
    p_batch.add_argument("-o", "--output", default="results.csv", help="Output CSV path")

    # Score (alias for calc)
    p_score = subparsers.add_parser("score", help="Alias for calc command")
    p_score.add_argument("--bun", type=float, help="BUN in mg/dL (threshold > 25)")
    p_score.add_argument("--gcs", type=int, help="Glasgow Coma Scale (threshold < 15)")
    p_score.add_argument("--impaired-mental-status", action="store_true", help="Impaired mental status present")
    p_score.add_argument("--sirs", type=int, help="SIRS criteria met count (threshold >= 2)")
    p_score.add_argument("--sirs-ge-2", action="store_true", help="SIRS >= 2 criteria present")
    p_score.add_argument("--age", type=float, help="Patient age in years (threshold > 60)")
    p_score.add_argument("--pleural-effusion", action="store_true", help="Pleural effusion present on imaging")
    p_score.add_argument("--temp", type=float, help="Temperature in C (<36 or >38)")
    p_score.add_argument("--hr", type=float, help="Heart rate in bpm (>90)")
    p_score.add_argument("--rr", type=float, help="Respiratory rate in breaths/min (>20)")
    p_score.add_argument("--wbc", type=float, help="WBC count /uL (<4000 or >12000)")
    p_score.add_argument("--json", type=str, help="Raw JSON dictionary containing patient clinical fields")

    args = parser.parse_args(argv)

    if args.command in ("calc", "score"):
        if args.json:
            data = json.loads(args.json)
        else:
            data = {k: v for k, v in vars(args).items() if v is not None and k not in ("command", "json")}
        res = bisap.calculate_score(data)
        print("=" * 70)
        print("  BISAP PANCREATITIS SEVERITY SCORE (Wu et al. Gut 2008)")
        print("=" * 70)
        print(f"  BISAP Score:       {res['score']} / 5")
        print(f"  Risk Tier:         {res['tier'].upper()}")
        print(f"  In-Hosp Mortality: {res['mortality_pct']}%")
        print(f"  Recommendation:    {res['recommendation']}")
        print("  Components Met:")
        for comp, present in res["components"].items():
            flag = "[X]" if present else "[ ]"
            print(f"    {flag} {comp}")
        print("=" * 70)
        return 0

    if args.command == "batch":
        results = bisap.process_csv(args.input, args.output)
        print(f"Successfully processed {len(results)} acute pancreatitis records -> {args.output}")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())


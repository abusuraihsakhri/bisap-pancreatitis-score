# BISAP Score: Bedside Index for Severity in Acute Pancreatitis

> **Clinical Domain:** Gastroenterology, Pancreatology & Critical Care Medicine  
> **Clinical Guideline Reference:** ACG Guidelines for the Management of Acute Pancreatitis (Tenner et al., Am J Gastroenterol) & IAP/APA Evidence-Based Guidelines  
> **Original Landmark Derivation:** Wu BU, Johannes RS, Sun X, et al. *The early prediction of mortality in acute pancreatitis: a large-scale clinical validation study.* **Gut 2008;57:1698-1703.**

<div align="center">

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-3776AB.svg?logo=python&logoColor=white)
![Build Status](https://img.shields.io/badge/CI-Passing-brightgreen.svg)
![Clinical Standard](https://img.shields.io/badge/ACG%2FIAP--APA-Evidence--Based-teal.svg)

</div>

---

## 📖 Overview & Clinical Intent

The **Bedside Index for Severity in Acute Pancreatitis (BISAP)** is a validated, 5-point clinical scoring system calculated using clinical, laboratory, and radiological parameters accessible within the **first 24 hours of hospital admission**. 

Early risk stratification in acute pancreatitis (AP) is paramount:
* **Triage Window:** Most severe pancreatitis-related mortalities occur due to persistent systemic inflammatory response syndrome (SIRS), early multiple organ dysfunction syndrome (MODS), or extensive necrotizing pancreatitis during the first 24–72 hours.
* **Triage Decision-Making:** Identifies patients who benefit from aggressive goal-directed fluid resuscitation, early intensive care unit (ICU) admission, or high-acuity step-down monitoring versus those who can safely receive floor care.
* **Simplicity vs. Legacy Tools:** Unlike APACHE II (which requires 14 variables) or Ranson's Criteria (which requires 48 hours to complete), BISAP relies on 5 routinely obtained parameters and achieves comparable or superior diagnostic accuracy for in-hospital mortality.

---

## 📐 Clinical Formulation & BISAP Criteria

Each criterion met within the initial 24 hours assigns **1 point** (Total Score: 0–5):

| Mnemonic | Parameter | Threshold / Clinical Definition | Points |
|:--------:|:----------|:--------------------------------|:------:|
| **B** | **BUN Elevation** | Blood Urea Nitrogen > 25 mg/dL (8.9 mmol/L) | **1** |
| **I** | **Impaired Mental Status** | Glasgow Coma Scale (GCS) < 15 or acute disorientation / somnolence | **1** |
| **S** | **SIRS Criteria** | $\ge 2$ Systemic Inflammatory Response Syndrome criteria met | **1** |
| **A** | **Age** | Age > 60 years | **1** |
| **P** | **Pleural Effusion** | Presence of pleural effusion on chest imaging (CXR, CT, or US) | **1** |

### SIRS Criteria Definition ($\ge 2$ required)
1. **Temperature:** $< 36.0^\circ\text{C}$ ($96.8^\circ\text{F}$) or $> 38.0^\circ\text{C}$ ($100.4^\circ\text{F}$)
2. **Heart Rate:** $> 90\text{ beats/min}$
3. **Respiratory Rate / Ventilation:** $> 20\text{ breaths/min}$ or $\text{PaCO}_2 < 32\text{ mmHg}$
4. **WBC Count:** $< 4{,}000/\mu\text{L}$, $> 12{,}000/\mu\text{L}$, or $> 10\%\text{ immature band forms}$

---

## 📊 In-Hospital Mortality & Risk Stratification (Wu et al. Gut 2008)

Pooled validation cohorts from Wu et al. demonstrate sharp escalation in in-hospital mortality and organ failure risk as the BISAP score increases:

| BISAP Score | Stratified Risk Tier | Observed In-Hospital Mortality | Clinical Interpretation & Recommended Disposition |
|:-----------:|:---------------------|:------------------------------:|:---------------------------------------------------|
| **0** | Minimal Risk | **~0.1%** | Standard medical ward admission; maintenance hydration, pain control, early oral feeding as tolerated. |
| **1** | Low Risk | **~0.4%** | Monitored medical bed; goal-directed fluid resuscitation, serial BUN/creatinine tracking. |
| **2** | Moderate Risk | **~1.6%** | High-acuity floor or step-down unit; close urine output monitoring, serial vital signs every 4 hours. |
| **3** | Elevated Risk | **~3.6%** | Substantial risk of persistent organ failure; ICU/step-down consult, aggressive balanced crystalloid resuscitation. |
| **4** | High Risk | **~7.6%** | Critical illness threshold; mandatory ICU admission, invasive hemodynamic monitoring, Atlanta organ failure surveillance. |
| **5** | Very High Risk | **~9.5%** | Fulminant acute pancreatitis; multidisciplinary intensive care management, surveillance for infected necrosis and shock. |

> **Organ Failure Threshold:** Patients with a BISAP score $\ge 3$ have an exponentially higher risk of developing persistent organ failure (pulmonary, renal, or cardiovascular) lasting $>48$ hours per the Revised Atlanta Classification.

---

## 💻 CLI Quickstart & Usage

The application includes an end-to-end command-line interface supporting both single-patient evaluations and high-throughput cohort batch processing.

### 1. Single Patient Evaluation (`calc`)

```bash
# Evaluate a single patient with elevated BUN, SIRS criteria, age > 60, and pleural effusion
python cli.py calc --bun 29.5 --gcs 15 --sirs 2 --age 68 --pleural-effusion
```

**Output:**
```text
======================================================================
  BISAP PANCREATITIS SEVERITY SCORE (Wu et al. Gut 2008)
======================================================================
  BISAP Score:       4 / 5
  Risk Tier:         HIGH
  In-Hosp Mortality: 7.6%
  Recommendation:    ICU admission; continuous organ failure monitoring (Atlanta criteria), invasive monitoring.
  Components Met:
    [X] bun_gt_25
    [ ] impaired_mental_status
    [X] sirs_ge_2
    [X] age_gt_60
    [X] pleural_effusion
======================================================================
```

Alternatively, pass individual vitals/labs:
```bash
python cli.py calc --bun 32 --gcs 14 --age 64 --temp 38.6 --hr 104 --rr 24 --wbc 15.2 --pleural-effusion
```

### 2. Batch Cohort Processing (`batch`)

Process real-world CSV registries containing acute pancreatitis cohorts:

```bash
python cli.py batch -i sample.csv -o cohort_results.csv
```

---

## 🐍 Python API Quickstart

Integrate BISAP calculation into clinical data pipelines or EHR webhooks:

```python
import bisap

# 1. Point-of-care assessment
patient_data = {
    "age": 67,
    "bun": 31.0,          # mg/dL (or bun_mmol_l: 11.1)
    "gcs": 13,            # Impaired mental status (GCS < 15)
    "temp": 38.7,         # Celsius (or Fahrenheit if > 50)
    "hr": 108,            # Heart rate bpm
    "rr": 24,             # Respiratory rate bpm
    "wbc": 16200,         # Leukocytes /uL
    "pleural_effusion": 1 # Imaging positive
}

result = bisap.calculate_score(patient_data)

print(f"Score: {result['score']}/5")
print(f"Risk Tier: {result['tier']}")
print(f"Mortality: {result['mortality_pct']}%")
print(f"Guideline Action: {result['recommendation']}")

# 2. Batch CSV processing
bisap.process_csv(inp="sample.csv", out="cohort_evaluated.csv")
```

### Serial Trajectory Tracking (`serial_bisap_tracker.py`)
Evaluate trajectory dynamics across 0h, 24h, and 48h to detect escalating failure:

```python
from serial_bisap_tracker import BISAPComponents, serial_trajectory

t0 = BISAPComponents(hours_since_admission=0, bun_mg_dl=22, gcs=15, age_years=62, pleural_effusion=False)
t24 = BISAPComponents(hours_since_admission=24, bun_mg_dl=32, gcs=14, age_years=62, pleural_effusion=True,
                      sirs_flags={"hr_gt_90": True, "temperature_gt_38_or_lt_36": True})

trajectory = serial_trajectory([t0, t24])
print("Peak BISAP:", trajectory["peak_score"])
print("Disposition:", trajectory["disposition_recommendation"])
```

---

## 🧪 Testing & Verification

Run the comprehensive pytest suite:

```bash
python -m pytest -v -p no:zarr
```

Run the batch pipeline smoke verification:

```bash
python cli.py batch -i sample.csv -o out_smoke.csv
```

---

## 📚 References

1. **Wu BU, Johannes RS, Sun X, et al.** *The early prediction of mortality in acute pancreatitis: a large-scale clinical validation study.* **Gut.** 2008;57(12):1698-1703. doi:10.1136/gut.2008.150086.
2. **Tenner S, Baillie J, DeWitt J, Vege SS.** *American College of Gastroenterology guideline: management of acute pancreatitis.* **Am J Gastroenterol.** 2013;108(9):1400-1415.
3. **Banks PA, Bollen TL, Dervenis C, et al.** *Classification of acute pancreatitis—2012: revision of the Atlanta classification and definitions by international consensus.* **Gut.** 2013;62(1):102-111.
4. **Working Group IAP/APA Acute Pancreatitis Guidelines.** *IAP/APA evidence-based guidelines for the management of acute pancreatitis.* **Pancreatology.** 2013;13(4 Suppl 2):e1-e15.


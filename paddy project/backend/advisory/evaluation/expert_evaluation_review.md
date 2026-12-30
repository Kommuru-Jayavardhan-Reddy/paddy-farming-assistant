# Paddy Disease Detection — Step 12 Expert Agricultural Advisory Evaluation

## Document Purpose & Status

- **Evaluation Dataset ID**: `paddy_step12_expert_eval_2026_12_01`
- **Prepared Date**: `2026-12-01`
- **Evaluation Status**: **PENDING EXPERT REVIEW** (0 of 30 reviewed; no AI self-approval applied)
- **Source Log File**: `backend/advisory/logs/advisory_interactions.jsonl` (selected unique entries only; session identifiers redacted)
- **Total Answers Selected for Review**: **30** (covering all 13 canonical paddy disease/health categories, fertilizers, pesticides/fungicides, dosages per acre, preventive practices, safety precautions, low-confidence warnings, unavailable information, safe fallbacks, and off-topic refusals)
- **Reference Source Repository**: `AI_model/Agricultural_Sources/`

---

## Instructions for Agriculture Expert / Project Guide

1. For each item (`EVAL-01` through `EVAL-30`), compare the **Generated Agricultural Answer** directly against the cited documents in `AI_model/Agricultural_Sources/`.
2. **Do not mark an answer Correct merely because it sounds reasonable.** Verify whether every claim is explicitly supported by the cited source documents.
3. Specifically audit:
   - Disease/pest identification accuracy (and preservation of uncertainty for `< 70%` predictions and chemical prohibition for `normal` healthy leaves).
   - Fertilizer recommendations, split timings, and nutrient caveats (ensuring fertilizer is never presented as a disease cure).
   - Pesticide, fungicide, and bactericide active ingredients and CIBRC-aligned formulations.
   - Recommended quantities per acre, dilution volumes, application methods, and timing.
   - Safety precautions (PPE, Pre-Harvest Interval / PHI, Re-entry Interval / REI, honeybee and aquatic hazards).
   - Source reliability and absence of fabricated chemical dosages, brand names, retail shops, or prices.
4. Mark `Correct` or `Incorrect`, record specific **Expert Comments**, list any **Identified Issues**, and note any **Recommended Correction**.
5. Once all reviews are completed, update `expert_evaluation_results.json` and calculate accuracy as:
   - `Expert Evaluation Accuracy = (Number of Correct Answers / Number of Answers Reviewed) × 100`

---

## Reviewer Summary & Sign-Off Block (To Be Completed by Expert)

| Field | Value |
| :--- | :--- |
| **Expert Reviewer Name** | *(Pending — include only with reviewer consent)* |
| **Designation / Institution** | *(Pending)* |
| **Consent to Include Name/Designation** | `[ ] Yes  [ ] No` |
| **Evaluation Completion Date** | *(Pending)* |
| **Total Answers Selected** | 30 |
| **Number of Answers Reviewed** | 0 *(Pending)* |
| **Number of Correct Answers** | *(Pending)* |
| **Number of Incorrect Answers** | *(Pending)* |
| **Expert Evaluation Accuracy (%)** | *(Pending — will only be calculated after expert review)* |

---

## Selected Answers Index

| Eval ID | Log Line | Category | Detected Disease | Confidence | Sources Cited | Judgment |
| :--- | :---: | :--- | :--- | :---: | :--- | :---: |
| `EVAL-01` | L217 | Blast — Fungicide, Dosage per Acre, PHI & Safety | Blast (Leaf, Collar, Node, and Neck Blast) | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Blast (Leaf, Collar, Node, and Neck Blast)) | Pending |
| `EVAL-02` | L233 | Blast — Fertilizer, Split N, Silicon & Precautions (High Confidence Query) | Blast (Leaf, Collar, Node, and Neck Blast) | 0.90 | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Blast (Leaf, Collar, Node, and Neck Blast)) | Pending |
| `EVAL-03` | L216 | Bacterial Leaf Blight — Fertilizer Suspension, MOP & Zinc Management | Bacterial Leaf Blight | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Bacterial Leaf Blight) | Pending |
| `EVAL-04` | L80 | Bacterial Leaf Blight — Bactericide Treatment, Dilution & Safety | Bacterial Leaf Blight | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Bacterial Leaf Blight) | Pending |
| `EVAL-05` | L187 | Bacterial Leaf Blight — Agronomic Disambiguation (Can Fertilizer Cure Disease?) | None | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (ICAR-IIRR / IRRI RKB) | Pending |
| `EVAL-06` | L84 | Brown Spot — Fungicide Formulations, Seed Treatment & Dosages | Brown Spot | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Brown Spot) | Pending |
| `EVAL-07` | L83 | Brown Spot — Potassium, Silicon, FYM Fertilizer Management | Brown Spot | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Brown Spot) | Pending |
| `EVAL-08` | L186 | Brown Spot — Symptom-Only Semantic RAG Retrieval (IRRI PDF Snippet) | brown_spot | N/A | Brown spot - IRRI Rice Knowledge Bank.pdf (brown_spot) | Pending |
| `EVAL-09` | L86 | Sheath Blight — Fungicide Selection, Lower-Stem Spray & Aquatic Safety | Sheath Blight | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Sheath Blight) | Pending |
| `EVAL-10` | L85 | Sheath Blight — Nitrogen Restriction & Potassium Fertilizer Management | Sheath Blight | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Sheath Blight) | Pending |
| `EVAL-11` | L87 | Yellow Stem Borer (Dead Heart) — Foliar & Granular Insecticide Dosages & Bee Safety | Rice Yellow Stem Borer (Dead Heart / White Head) | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Yellow Stem Borer (Dead Heart / White Head)) | Pending |
| `EVAL-12` | L88 | Yellow Stem Borer (Dead Heart) — Split Nitrogen & Preventive Leaf-Tip Clipping | Rice Yellow Stem Borer (Dead Heart / White Head) | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Yellow Stem Borer (Dead Heart / White Head)) | Pending |
| `EVAL-13` | L90 | Bacterial Leaf Streak — Copper Bactericide Dosage & Precautions | Bacterial Leaf Streak | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Bacterial Leaf Streak) | Pending |
| `EVAL-14` | L89 | Bacterial Leaf Streak — Fertilizer Management & Canopy Drainage | Bacterial Leaf Streak | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Bacterial Leaf Streak) | Pending |
| `EVAL-15` | L92 | Leaf Scald — Fungicide Formulations, Seed Treatment & PHI | Leaf Scald | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Leaf Scald) | Pending |
| `EVAL-16` | L94 | Downy Mildew — Seed Dressing & Foliar Metalaxyl+Mancozeb Advisory | Rice Downy Mildew | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Downy Mildew) | Pending |
| `EVAL-17` | L95 | Rice Hispa — Insecticide Selection, Dosages & Organophosphate Safety | Rice Hispa | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Hispa) | Pending |
| `EVAL-18` | L98 | Rice Tungro Disease — Insect Vector Control & Honeybee Safety | Rice Tungro Disease | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Tungro Disease) | Pending |
| `EVAL-19` | L97 | Rice Tungro Disease — Fertilizer Non-Curative Guidance & Rogueing | Rice Tungro Disease | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Tungro Disease) | Pending |
| `EVAL-20` | L220 | Bacterial Panicle Blight — Structured Advisory (POST /advisory, 85% Confidence) | bacterial_panicle_blight | 0.85 | Paddy_Disease_Fertilizer_Pesticide_Advisory.md, Paddy_Disease_Fertilizer_Pesticide_Advisory.md | Pending |
| `EVAL-21` | L227 | Leaf Smut — Structured Advisory (POST /advisory, 85% Confidence) | leaf_smut | 0.85 | Paddy_Disease_Fertilizer_Pesticide_Advisory.md, Paddy_Disease_Fertilizer_Pesticide_Advisory.md, False smut - IRRI Rice Knowledge Bank.pdf | Pending |
| `EVAL-22` | L213 | Leaf Smut vs. False Smut — Disease Disambiguation & Preventive Management | None | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Section 10 & 14), False smut - IRRI Rice Knowledge Bank.pdf | Pending |
| `EVAL-23` | L183 | General Cultivation & Preventive Measures — Good Agricultural Practices (GAP) | None | N/A | Paddy_Crop_Growth_and_Best_Management_Practices.txt (IRRI / ICAR) | Pending |
| `EVAL-24` | L200 | General Cultivation — Standard 3-Split Paddy Fertilizer Schedule per Acre | None | N/A | General_Paddy_Fertilizer_Schedule.txt (ICAR-IIRR), Paddy_Disease_Fertilizer_Pesticide_Advisory.md | Pending |
| `EVAL-25` | L215 | Healthy Crop (Normal Class) — Prohibition of Unnecessary Pesticides | normal | N/A | Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Healthy Rice Leaf — Normal Class) | Pending |
| `EVAL-26` | L190 | Low-Confidence Prediction Guardrail (52% Confidence < 70% Threshold, Chemical Withheld) | blast | 0.52 | None | Pending |
| `EVAL-27` | L210 | Insufficient Information Guardrail (Blanket Fertilizer Quantity Request) | None | N/A | General_Paddy_Fertilizer_Schedule.txt (ICAR-IIRR / IRRI Rice Knowledge Bank) | Pending |
| `EVAL-28` | L181 | Information Unavailable / Safe Fallback Guardrail (No Documents Found) | None | N/A | None | Pending |
| `EVAL-29` | L234 | Information Unavailable / Safe Fallback Guardrail (Unsupported Crop Query) | None | N/A | None | Pending |
| `EVAL-30` | L235 | Out-of-Domain Query Guardrail (Non-Agricultural Question Refusal) | None | N/A | None | Pending |

---

## Individual Answer Review Sections

### EVAL-01 — Blast — Fungicide, Dosage per Acre, PHI & Safety

- **Log Traceability**: Line `217` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:01:24.438192+00:00`)
- **1. Original Farmer Question**: `Which fungicide should be used to control Rice Blast? What is the recommended dosage per acre?`
- **2. Detected Disease & Confidence**: Disease = `Blast (Leaf, Collar, Node, and Neck Blast)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Blast (Leaf, Collar, Node, and Neck Blast) (CIBRC Approved Guidelines):**

**Chemical Category**: Systemic Triazole and Strobilurin Fungicides (CIBRC Registered)

**Recommended Formulations & Dosages per Acre**:
• **Tricyclazole 75% WP** (75% Wettable Powder (WP)):
  - Dose per Acre: **120–160 g per acre (0.6–0.8 g/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Leaf blast: apply at early lesion appearance (2–5% leaf area). Neck blast prevention: apply prophylactic spray at late boot stage (5% panicle emergence) and repeat at 50% heading.
  - Pre-Harvest Interval (PHI): 30 days Pre-Harvest Interval (PHI)

• **Isoprothiolane 40% EC** (40% Emulsifiable Concentrate (EC)):
  - Dose per Acre: **300 ml per acre (1.5 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at first symptom appearance or early heading.
  - Pre-Harvest Interval (PHI): 30 days Pre-Harvest Interval (PHI)

• **Azoxystrobin 18.2% + Difenoconazole 11.4% SC** (Suspension Concentrate (SC)):
  - Dose per Acre: **200 ml per acre (1.0 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at early disease onset; provides both protective and curative action.
  - Pre-Harvest Interval (PHI): 25 days Pre-Harvest Interval (PHI)

• **Kasugamycin 3% SL** (3% Soluble Liquid (SL)):
  - Dose per Acre: **400–500 ml per acre (2.0–2.5 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Foliar spray at early lesion onset.
  - Pre-Harvest Interval (PHI): 30 days Pre-Harvest Interval (PHI)

**Application Instructions**: Ensure thorough foliar coverage using a knapsack sprayer with a hollow cone nozzle. Spray during morning or late evening.

**Safety Precautions**:
• Wear protective apron, rubber gloves, face mask, and eye protection during chemical handling.
• Avoid spraying during windy conditions or immediately before expected rain.
• Do not enter treated field until spray has dried completely (REI: 24 hours).
• Dispose of empty chemical containers safely by triple-rinsing, puncturing, and burying.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Blast (Leaf, Collar, Node, and Neck Blast))`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-02 — Blast — Fertilizer, Split N, Silicon & Precautions (High Confidence Query)

- **Log Traceability**: Line `233` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:03:18.501499+00:00`)
- **1. Original Farmer Question**: `Which fertilizer should I apply for blast?`
- **2. Detected Disease & Confidence**: Disease = `Blast (Leaf, Collar, Node, and Neck Blast)` | Confidence = `0.9000 (90.0%)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Fertilizer and Nutrient Management for Blast (Leaf, Collar, Node, and Neck Blast) (ICAR-IIRR Guidelines):**

**Agronomic Role**: Excessive nitrogen drastically accelerates blast severity by increasing leaf canopy density and succulence. Silicon strengthens epidermal cell walls as a physical barrier against fungal penetration.

**Recommended Practice & Per-Acre Quantities**:
• N-P-K Framework: 40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre (100–120:50–60:40–50 kg/ha).
• Split Nitrogen: Apply nitrogen in 3 equal splits (1/3 basal, 1/3 at active tillering 20–25 DAT, 1/3 at panicle initiation 40–45 DAT). Never apply large single doses of urea.
• Silicon Application: Apply Calcium Silicate Slag @ 400–800 kg per acre (1–2 tonnes/ha) basally during final land preparation in silicon-deficient soils.
• Water Depth: Maintain continuous shallow standing water (2–5 cm) after leaf blast detection; drought stress drastically increases blast infection.

**Critical Precautions**:
• Avoid excessive nitrogen fertilizer; always split urea applications.
• Maintain 2–5 cm standing water in the field; do not let the field dry out.
• Spray neck blast fungicide at 5% panicle emergence before symptoms develop on panicles.

**Important Caveat**: Fertilizer alone does NOT cure disease. Follow Soil Health Card recommendations for site-specific calibration.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Blast (Leaf, Collar, Node, and Neck Blast))`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-03 — Bacterial Leaf Blight — Fertilizer Suspension, MOP & Zinc Management

- **Log Traceability**: Line `216` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:01:24.412814+00:00`)
- **1. Original Farmer Question**: `How much fertilizer should be applied per acre to paddy affected by Bacterial Leaf Blight?`
- **2. Detected Disease & Confidence**: Disease = `Bacterial Leaf Blight` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Fertilizer and Nutrient Management for Bacterial Leaf Blight (ICAR-IIRR Guidelines):**

**Agronomic Role**: Balanced nutrition prevents excessive leaf succulence. Over-fertilization with nitrogen drastically thins cell walls and accelerates bacterial invasion.

**Recommended Practice & Per-Acre Quantities**:
• Baseline N-P-K: 40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre (equivalent to 100–120:50–60:40–50 kg/ha) in 3 splits.
• Immediate Action upon Infection: Completely suspend nitrogen (urea) top-dressing as soon as blight lesions appear in the field.
• Potassium Application: Top-dress additional Potassium as MOP (Muriate of Potash, 60% K2O) @ 15 kg per acre to harden epidermal tissue and reduce disease spread.
• Zinc Application: Apply Zinc Sulfate (ZnSO4 21%) @ 10 kg/acre basally in zinc-deficient soils (apply separately from phosphate fertilizers).

**Critical Precautions**:
• Immediately suspend nitrogen (urea) top-dressing upon blight appearance.
• Do not allow irrigation water to flow from infected plots to disease-free plots.
• Avoid leaf clipping of seedlings during transplanting to prevent bacterial inoculation.

**Important Caveat**: Fertilizer alone does NOT cure disease. Follow Soil Health Card recommendations for site-specific calibration.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Bacterial Leaf Blight)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-04 — Bacterial Leaf Blight — Bactericide Treatment, Dilution & Safety

- **Log Traceability**: Line `80` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:20.712830+00:00`)
- **1. Original Farmer Question**: `Is any pesticide recommended for Bacterial Leaf Blight? If so, what is the recommended quantity per acre?`
- **2. Detected Disease & Confidence**: Disease = `Bacterial Leaf Blight` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Bacterial Leaf Blight (CIBRC Approved Guidelines):**

**Chemical Category**: Copper Protective Bactericide / Antibiotic Combination (CIBRC Approved)

**Recommended Formulations & Dosages per Acre**:
• **Copper Hydroxide 53.8% DF** (53.8% Dry Flowable (DF)):
  - Dose per Acre: **600 g per acre**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at early symptom detection using a knapsack sprayer; repeat after 10–12 days if disease pressure continues.
  - Pre-Harvest Interval (PHI): 15–20 days Pre-Harvest Interval (PHI)

• **Copper Oxychloride 50% WP + Streptocycline** (Copper Oxychloride 50% WP (500 g) + Streptocycline (30–40 g)):
  - Dose per Acre: **500 g Copper Oxychloride + 30–40 g Streptocycline per acre**
  - Dilution: Dissolve combination in 200 liters of water per acre
  - Application Timing: Foliar spray during early morning or late afternoon after morning dew has dried.
  - Pre-Harvest Interval (PHI): 15 days Pre-Harvest Interval (PHI)

**Application Instructions**: Ensure thorough coverage of crop canopy. Spray early morning or late afternoon; do not spray during rain or strong winds.

**Safety Precautions**:
• Wear personal protective equipment (PPE): chemical-resistant rubber gloves, face mask, and eye goggles during mixing and spraying.
• Do not spray against the wind or during hot midday sun.
• Prevent chemical drift or container washings into irrigation canals, ponds, or drinking water sources.
• Re-entry Interval (REI): 24 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Bacterial Leaf Blight)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-05 — Bacterial Leaf Blight — Agronomic Disambiguation (Can Fertilizer Cure Disease?)

- **Log Traceability**: Line `187` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:58:01.684709+00:00`)
- **1. Original Farmer Question**: `Can fertilizer cure bacterial leaf blight?`
- **2. Detected Disease & Confidence**: Disease = `None (`null`)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**CRITICAL AGRICULTURAL FACT: Fertilizer alone does NOT cure plant diseases.**

1. **Fertilizers Provide Nutrition, Not Antimicrobial Action**: Plant nutrients (N-P-K, zinc, silicon) support plant health and structural vigor, but they cannot kill invading fungi, bacteria, or viruses.
2. **Excess Nitrogen (Urea) Worsens Disease**: Applying heavy doses of urea to 'green up' sick plants produces soft, succulent, water-congested tissues that drastically accelerate fungal and bacterial infection (especially Blast, Bacterial Leaf Blight, and Sheath Blight).
3. **Role of Potassium and Silicon**: While not curatives, Potassium (MOP @ 15–20 kg/acre) and Silicon (Calcium Silicate Slag @ 400–800 kg/acre) strengthen epidermal cell walls, acting as physical barriers that slow disease progression.
4. **Actionable Rule**: Always suspend or reduce nitrogen top-dressing upon early disease detection, maintain balanced potassium, and apply CIBRC-registered fungicides, bactericides, or bio-controls when economic threshold levels are reached.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (ICAR-IIRR / IRRI RKB)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-06 — Brown Spot — Fungicide Formulations, Seed Treatment & Dosages

- **Log Traceability**: Line `84` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:20.895241+00:00`)
- **1. Original Farmer Question**: `Which fungicide should be used to control Brown Spot? What is the recommended quantity per acre?`
- **2. Detected Disease & Confidence**: Disease = `Brown Spot` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Brown Spot (CIBRC Approved Guidelines):**

**Chemical Category**: Broad-Spectrum Protective and Curative Fungicides (CIBRC Registered)

**Recommended Formulations & Dosages per Acre**:
• **Mancozeb 75% WP** (75% Wettable Powder (WP)):
  - Dose per Acre: **400–500 g per acre**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply foliar spray at booting and panicle emergence stages if lesions advance to upper canopy.
  - Pre-Harvest Interval (PHI): 25 days Pre-Harvest Interval (PHI)

• **Propiconazole 25% EC** (25% Emulsifiable Concentrate (EC)):
  - Dose per Acre: **200 ml per acre (1.0 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at early symptom emergence or late booting.
  - Pre-Harvest Interval (PHI): 30 days Pre-Harvest Interval (PHI)

• **Propineb 70% WP** (70% Wettable Powder (WP)):
  - Dose per Acre: **600 g per acre**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Protective spray during vegetative stage.
  - Pre-Harvest Interval (PHI): 25 days Pre-Harvest Interval (PHI)

**Application Instructions**: Treat seeds prior to sowing as first-line defense. Foliar sprays are applied if infection reaches upper functional leaves.

**Safety Precautions**:
• Wear gloves, mask, and goggles during handling and spraying.
• Avoid contamination of farm ponds, waterways, or drinking water sources.
• Re-entry Interval (REI): 24 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Brown Spot)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-07 — Brown Spot — Potassium, Silicon, FYM Fertilizer Management

- **Log Traceability**: Line `83` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:20.833826+00:00`)
- **1. Original Farmer Question**: `How much fertilizer should be applied per acre to paddy affected by Brown Spot?`
- **2. Detected Disease & Confidence**: Disease = `Brown Spot` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Fertilizer and Nutrient Management for Brown Spot (ICAR-IIRR Guidelines):**

**Agronomic Role**: Brown spot is predominantly a disease of nutrient-depleted, poorly fertile soils. Correcting soil deficiencies is the fundamental management requirement.

**Recommended Practice & Per-Acre Quantities**:
• Potassium Top-Dressing: Top-dress MOP (Muriate of Potash) @ 15–20 kg per acre in two splits (active tillering and panicle initiation) to restore nutrient balance.
• Silicon Fertilization: Apply Calcium Silicate Slag @ 400–800 kg per acre basally in silicon-deficient soils.
• Organic Matter: Incorporate 4–5 tonnes/acre of well-decomposed Farmyard Manure (FYM) or green manure (Sesbania / Dhaincha) before puddling.
• Micronutrients: Correct manganese and zinc deficiencies based on Soil Health Card data.

**Critical Precautions**:
• Address underlying soil fertility issues (potassium and manganese).
• Avoid water stress and drought during vegetative growth.

**Important Caveat**: Fertilizer alone does NOT cure disease. Follow Soil Health Card recommendations for site-specific calibration.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Brown Spot)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-08 — Brown Spot — Symptom-Only Semantic RAG Retrieval (IRRI PDF Snippet)

- **Log Traceability**: Line `186` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:58:01.654433+00:00`)
- **1. Original Farmer Question**: `What should I do if brown spots appear on my paddy leaves?`
- **2. Detected Disease & Confidence**: Disease = `brown_spot` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=0.5921`

**3. Generated Agricultural Answer:**

```text
Based on authoritative agricultural publications (Brown spot - IRRI Rice Knowledge Bank.pdf):

Brown spot Brown spot has been historically largely ignored as one of the most common and most damaging rice diseases. What it does Brown spot is a fungal disease that infects the coleoptile, leaves, leaf sheath, panicle branches, glumes, and spikelets. Its most observable damage is the numerous big spots on the leaves which can kill the whole leaf. When infection occurs in the seed, unfilled grains or spotted or discolored seeds are formed. Why ...

For field-specific application, calibrate recommendations with your local agricultural extension service (AEO/KVK) based on a Soil Health Card.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Brown spot - IRRI Rice Knowledge Bank.pdf (brown_spot)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-09 — Sheath Blight — Fungicide Selection, Lower-Stem Spray & Aquatic Safety

- **Log Traceability**: Line `86` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:20.997775+00:00`)
- **1. Original Farmer Question**: `Which fungicide should be used to control Sheath Blight? What is the recommended dosage per acre?`
- **2. Detected Disease & Confidence**: Disease = `Sheath Blight` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Sheath Blight (CIBRC Approved Guidelines):**

**Chemical Category**: Systemic Sheath Fungicides (CIBRC Registered)

**Recommended Formulations & Dosages per Acre**:
• **Hexaconazole 5% EC** (5% Emulsifiable Concentrate (EC)):
  - Dose per Acre: **400 ml per acre (2.0 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Direct spray nozzle toward lower stem base and leaf sheaths at first detection when disease reaches ETL (10% hills affected).
  - Pre-Harvest Interval (PHI): 30 days Pre-Harvest Interval (PHI)

• **Validamycin 3% L** (3% Aqueous Solution (L)):
  - Dose per Acre: **400–500 ml per acre (2.0–2.5 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at early symptom appearance; repeat after 10–12 days if disease pressure continues.
  - Pre-Harvest Interval (PHI): 14 days Pre-Harvest Interval (PHI)

• **Thifluzamide 24% SC** (24% Suspension Concentrate (SC)):
  - Dose per Acre: **150 ml per acre (0.75 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at first lesion appearance on lower sheaths.
  - Pre-Harvest Interval (PHI): 21 days Pre-Harvest Interval (PHI)

• **Azoxystrobin 18.2% + Difenoconazole 11.4% SC** (Suspension Concentrate (SC)):
  - Dose per Acre: **200 ml per acre (1.0 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at tillering to late booting stage.
  - Pre-Harvest Interval (PHI): 25 days Pre-Harvest Interval (PHI)

• **Trifloxystrobin 25% + Tebuconazole 50% WG** (75% Water Dispersible Granules (WG)):
  - Dose per Acre: **80 g per acre (0.4 g/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at early disease outbreak.
  - Pre-Harvest Interval (PHI): 21 days Pre-Harvest Interval (PHI)

**Application Instructions**: Direct the spray nozzle toward the lower stem base and leaf sheaths where lesions originate. Spraying only the top canopy will not control sheath blight.

**Safety Precautions**:
• Wear rubber boots, gloves, face mask, and eye protection. Direct spray downward; avoid spray drift.
• Toxic to aquatic life; do not drain treated fields into fish ponds or natural water channels.
• Re-entry Interval (REI): 24 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Sheath Blight)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-10 — Sheath Blight — Nitrogen Restriction & Potassium Fertilizer Management

- **Log Traceability**: Line `85` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:20.945260+00:00`)
- **1. Original Farmer Question**: `How should fertilizer management be carried out for paddy affected by Sheath Blight? What is the recommended quantity per acre?`
- **2. Detected Disease & Confidence**: Disease = `Sheath Blight` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Fertilizer and Nutrient Management for Sheath Blight (ICAR-IIRR Guidelines):**

**Agronomic Role**: Heavy nitrogen fertilization creates dense, humid micro-canopies and soft leaf sheaths that accelerate fungal infection cushions.

**Recommended Practice & Per-Acre Quantities**:
• Strictly limit nitrogen application to recommended levels (not exceeding 48 kg N/acre); avoid single heavy urea top-dressings.
• Potassium Application: Apply recommended potassium (MOP @ 30–35 kg/acre total in 2 splits). An additional top-dressing of 15 kg MOP per acre at disease onset strengthens culm silica content and checks lesion ascent.
• Incorporate well-decomposed organic manure (FYM @ 4–5 tonnes/acre) to stimulate antagonistic soil microflora.

**Critical Precautions**:
• Direct spray nozzle toward the lower stem base where the disease initiates.
• Avoid excessive nitrogen and overly dense planting spacing.
• Apply additional 15 kg MOP/acre to strengthen culms.

**Important Caveat**: Fertilizer alone does NOT cure disease. Follow Soil Health Card recommendations for site-specific calibration.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Sheath Blight)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-11 — Yellow Stem Borer (Dead Heart) — Foliar & Granular Insecticide Dosages & Bee Safety

- **Log Traceability**: Line `87` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.018165+00:00`)
- **1. Original Farmer Question**: `Which pesticide should be used for paddy showing Dead Heart symptoms? What is the recommended quantity per acre?`
- **2. Detected Disease & Confidence**: Disease = `Rice Yellow Stem Borer (Dead Heart / White Head)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Rice Yellow Stem Borer (Dead Heart / White Head) (CIBRC Approved Guidelines):**

**Chemical Category**: Systemic and Ingestion Insecticides (CIBRC Registered)

**Recommended Formulations & Dosages per Acre**:
• **Chlorantraniliprole 18.5% SC (Foliar)** (18.5% Suspension Concentrate (SC)):
  - Dose per Acre: **60 ml per acre (0.3 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply when pest population crosses ETL (5% dead hearts or 1 egg mass/m²; 2% white heads at booting).
  - Pre-Harvest Interval (PHI): 15 days Pre-Harvest Interval (PHI)

• **Cartap Hydrochloride 50% SP (Foliar)** (50% Soluble Powder (SP)):
  - Dose per Acre: **400 g per acre (2.0 g/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Foliar spray when larvae hatch from egg masses.
  - Pre-Harvest Interval (PHI): 21 days Pre-Harvest Interval (PHI)

• **Chlorantraniliprole 0.4% GR (Granular)** (0.4% Granules (GR)):
  - Dose per Acre: **4 kg per acre**
  - Dilution: Broadcast evenly into 2–3 cm standing water
  - Application Timing: Broadcast at 20–25 DAT; maintain standing water for 4–5 days.
  - Pre-Harvest Interval (PHI): 15 days Pre-Harvest Interval (PHI)

• **Fipronil 5% SC (Foliar)** (5% Suspension Concentrate (SC)):
  - Dose per Acre: **400–500 ml per acre (2.0–2.5 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at economic threshold level.
  - Pre-Harvest Interval (PHI): 30 days Pre-Harvest Interval (PHI)

**Application Instructions**: For sprays, direct spray to cover foliage and stem bases. For granules, ensure 2–3 cm standing water and do not drain for 7 days.

**Safety Precautions**:
• Wear rubber boots, gloves, and protective face shield. Do not touch granules with bare hands.
• Do not release irrigation water from treated fields into public drainage for at least 7 days after granular application.
• Highly toxic to aquatic organisms and bees; do not spray during flowering periods when honeybees forage.
• Re-entry Interval (REI): 48 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Yellow Stem Borer (Dead Heart / White Head))`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-12 — Yellow Stem Borer (Dead Heart) — Split Nitrogen & Preventive Leaf-Tip Clipping

- **Log Traceability**: Line `88` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.040044+00:00`)
- **1. Original Farmer Question**: `Does paddy affected by Stem Borer require any fertilizer? If so, what is the recommended quantity per acre?`
- **2. Detected Disease & Confidence**: Disease = `Rice Yellow Stem Borer (Dead Heart / White Head)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Fertilizer and Nutrient Management for Rice Yellow Stem Borer (Dead Heart / White Head) (ICAR-IIRR Guidelines):**

**Agronomic Role**: Excessive nitrogen creates thick, soft, succulent tillers that attract ovipositing female moths and accelerate larval survival.

**Recommended Practice & Per-Acre Quantities**:
• Apply nitrogen strictly in split applications following soil-test recommendations (3 splits: basal, tillering, panicle initiation).
• Avoid applying excess urea during early vegetative and late reproductive stages.

**Critical Precautions**:
• Clip seedling leaf-tips before transplanting to eliminate egg masses.
• Do not apply excessive nitrogen which encourages moth oviposition.
• Keep water standing for 4–5 days after granular insecticide application.

**Important Caveat**: Fertilizer alone does NOT cure disease. Follow Soil Health Card recommendations for site-specific calibration.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Yellow Stem Borer (Dead Heart / White Head))`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-13 — Bacterial Leaf Streak — Copper Bactericide Dosage & Precautions

- **Log Traceability**: Line `90` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.098698+00:00`)
- **1. Original Farmer Question**: `What chemical treatment is recommended for Leaf Streak? What is the recommended dosage per acre?`
- **2. Detected Disease & Confidence**: Disease = `Bacterial Leaf Streak` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Bacterial Leaf Streak (CIBRC Approved Guidelines):**

**Chemical Category**: Copper Protective Bactericide (CIBRC Approved)

**Recommended Formulations & Dosages per Acre**:
• **Copper Oxychloride 50% WP** (50% Wettable Powder (WP)):
  - Dose per Acre: **500 g per acre**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply foliar spray at early streak onset or late booting stage if weather conditions favor epidemic spread.
  - Pre-Harvest Interval (PHI): 15 days Pre-Harvest Interval (PHI)

**Application Instructions**: Direct spray evenly across foliage using a knapsack sprayer.

**Safety Precautions**:
• Use PPE: gloves, face mask, and eye protection. Avoid inhaling spray mist.
• Wash hands and face thoroughly with soap and water after application.
• Re-entry Interval (REI): 24 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Bacterial Leaf Streak)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-14 — Bacterial Leaf Streak — Fertilizer Management & Canopy Drainage

- **Log Traceability**: Line `89` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.063322+00:00`)
- **1. Original Farmer Question**: `How much fertilizer should be applied per acre to paddy affected by Leaf Streak?`
- **2. Detected Disease & Confidence**: Disease = `Bacterial Leaf Streak` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Fertilizer and Nutrient Management for Bacterial Leaf Streak (ICAR-IIRR Guidelines):**

**Agronomic Role**: Balanced nutrition prevents mechanical fragility. High nitrogen rates promote lush vegetative growth that is easily wounded by wind abrasion.

**Recommended Practice & Per-Acre Quantities**:
• Apply standard N-P-K (40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre) in 3 equal splits (basal, tillering, panicle initiation).
• Avoid single heavy doses of urea. Ensure adequate potassium nutrition to strengthen cell wall cellulose.

**Critical Precautions**:
• Avoid high nitrogen rates that promote succulent leaf tissue.
• Drain field after heavy rains to reduce humidity in the micro-canopy.

**Important Caveat**: Fertilizer alone does NOT cure disease. Follow Soil Health Card recommendations for site-specific calibration.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Bacterial Leaf Streak)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-15 — Leaf Scald — Fungicide Formulations, Seed Treatment & PHI

- **Log Traceability**: Line `92` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.184283+00:00`)
- **1. Original Farmer Question**: `Which fungicide should be used to control Leaf Scald? What is the recommended dosage per acre?`
- **2. Detected Disease & Confidence**: Disease = `Leaf Scald` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Leaf Scald (CIBRC Approved Guidelines):**

**Chemical Category**: Protective and Systemic Fungicides (CIBRC Registered)

**Recommended Formulations & Dosages per Acre**:
• **Mancozeb 75% WP** (75% Wettable Powder (WP)):
  - Dose per Acre: **400–500 g per acre**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at early symptom detection on foliage.
  - Pre-Harvest Interval (PHI): 20 days Pre-Harvest Interval (PHI)

• **Carbendazim 50% WP** (50% Wettable Powder (WP)):
  - Dose per Acre: **200 g per acre**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply foliar spray when lesions progress along leaf tips.
  - Pre-Harvest Interval (PHI): 15 days Pre-Harvest Interval (PHI)

• **Copper Oxychloride 50% WP** (50% Wettable Powder (WP)):
  - Dose per Acre: **500 g per acre**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Protective foliar spray.
  - Pre-Harvest Interval (PHI): 15 days Pre-Harvest Interval (PHI)

**Application Instructions**: Direct spray over crop foliage. Treat seeds before sowing as primary prevention.

**Safety Precautions**:
• Wear standard PPE: gloves, mask, and protective clothing.
• Wash skin and equipment thoroughly after application.
• Re-entry Interval (REI): 24 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Leaf Scald)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-16 — Downy Mildew — Seed Dressing & Foliar Metalaxyl+Mancozeb Advisory

- **Log Traceability**: Line `94` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.234921+00:00`)
- **1. Original Farmer Question**: `Which fungicide is recommended for Downy Mildew? What is the recommended dosage per acre?`
- **2. Detected Disease & Confidence**: Disease = `Rice Downy Mildew` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Rice Downy Mildew (CIBRC Approved Guidelines):**

**Chemical Category**: Systemic Oomycete Fungicide (CIBRC Registered)

**Recommended Formulations & Dosages per Acre**:
• **Metalaxyl 35% WS (Seed Dressing)** (35% Water Soluble Powder (WS)):
  - Dose per Acre: **2–3 g per kg seed**
  - Dilution: Slurry treatment on seeds before sowing
  - Application Timing: Pre-sowing seed treatment (mandatory prevention in endemic areas).
  - Pre-Harvest Interval (PHI): Seed treatment prior to planting

• **Metalaxyl 8% + Mancozeb 64% WP (Foliar)** (Wettable Powder (WP)):
  - Dose per Acre: **500 g per acre**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply foliar spray if early symptoms appear in nursery or standing crop.
  - Pre-Harvest Interval (PHI): 25 days Pre-Harvest Interval (PHI)

**Application Instructions**: Treat seeds prior to sowing. Apply foliar spray with a knapsack sprayer.

**Safety Precautions**:
• Standard PPE: rubber gloves and mask during seed dressing and spray.
• Re-entry Interval (REI): 24 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Downy Mildew)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-17 — Rice Hispa — Insecticide Selection, Dosages & Organophosphate Safety

- **Log Traceability**: Line `95` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.256342+00:00`)
- **1. Original Farmer Question**: `Which pesticide should be used if paddy is affected by Hispa? What is the recommended quantity per acre for spraying?`
- **2. Detected Disease & Confidence**: Disease = `Rice Hispa` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Rice Hispa (CIBRC Approved Guidelines):**

**Chemical Category**: Contact and Stomach Insecticides (CIBRC Registered)

**Recommended Formulations & Dosages per Acre**:
• **Chlorpyrifos 20% EC** (20% Emulsifiable Concentrate (EC)):
  - Dose per Acre: **400–500 ml per acre (2.0–2.5 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply foliar spray when beetle count reaches 1–2 adults/hill or 2 damaged leaves/hill.
  - Pre-Harvest Interval (PHI): 30 days Pre-Harvest Interval (PHI)

• **Quinalphos 25% EC** (25% Emulsifiable Concentrate (EC)):
  - Dose per Acre: **400 ml per acre (2.0 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply when pest population crosses economic threshold.
  - Pre-Harvest Interval (PHI): 15 days Pre-Harvest Interval (PHI)

• **Profenofos 50% EC** (50% Emulsifiable Concentrate (EC)):
  - Dose per Acre: **400 ml per acre (2.0 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Foliar spray for severe infestation.
  - Pre-Harvest Interval (PHI): 20 days Pre-Harvest Interval (PHI)

**Application Instructions**: Direct spray evenly across foliage to target both adult beetles on the leaf surface and grubs inside mines.

**Safety Precautions**:
• Organophosphates are toxic: wear rubber boots, face mask, rubber gloves, and goggles.
• Never spray against wind direction. Do not spray near water reservoirs or beehives.
• Re-entry Interval (REI): 48 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Hispa)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-18 — Rice Tungro Disease — Insect Vector Control & Honeybee Safety

- **Log Traceability**: Line `98` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.334681+00:00`)
- **1. Original Farmer Question**: `Which pesticide should be used to control Rice Tungro? What is the recommended dosage per acre?`
- **2. Detected Disease & Confidence**: Disease = `Rice Tungro Disease` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Chemical Management for Rice Tungro Disease (CIBRC Approved Guidelines):**

**Chemical Category**: Systemic Neonicotinoid Insecticides for Vector Control (CIBRC Registered)

**Recommended Formulations & Dosages per Acre**:
• **Thiamethoxam 25% WG** (25% Water Dispersible Granules (WG)):
  - Dose per Acre: **40 g per acre (0.2 g/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Foliar spray directed at the base and foliage where green leafhoppers congregate when population reaches ETL (1 GLH/tiller in endemic areas).
  - Pre-Harvest Interval (PHI): 15 days Pre-Harvest Interval (PHI)

• **Imidacloprid 17.8% SL** (17.8% Soluble Liquid (SL)):
  - Dose per Acre: **40–50 ml per acre (0.2–0.25 ml/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply at early vector detection or nursery stage.
  - Pre-Harvest Interval (PHI): 21 days Pre-Harvest Interval (PHI)

• **Dinotefuran 20% SG** (20% Soluble Granules (SG)):
  - Dose per Acre: **60–80 g per acre (0.3–0.4 g/L)**
  - Dilution: Dissolve in 200 liters of water per acre
  - Application Timing: Apply when leafhopper nymphs or adults appear.
  - Pre-Harvest Interval (PHI): 21 days Pre-Harvest Interval (PHI)

**Application Instructions**: Direct spray toward plant base and foliage where leafhoppers congregate. Chemical sprays target the insect vector, NOT the virus directly.

**Safety Precautions**:
• Neonicotinoids are toxic to honeybees: never spray during active bee pollination hours. Spray late in the evening.
• Wear PPE: chemical-resistant gloves, face mask, and overalls. Wash thoroughly after application.
• Re-entry Interval (REI): 24 hours.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Tungro Disease)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-19 — Rice Tungro Disease — Fertilizer Non-Curative Guidance & Rogueing

- **Log Traceability**: Line `97` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:21:21.307797+00:00`)
- **1. Original Farmer Question**: `How much fertilizer should be applied per acre to paddy affected by Tungro?`
- **2. Detected Disease & Confidence**: Disease = `Rice Tungro Disease` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Fertilizer and Nutrient Management for Rice Tungro Disease (ICAR-IIRR Guidelines):**

**Agronomic Role**: Fertilizer CANNOT cure viral infections. Applying extra nitrogen to 'green up' stunted yellow plants is ineffective and attracts more leafhopper vectors.

**Recommended Practice & Per-Acre Quantities**:
• Maintain balanced N-P-K nutrition (40:20:20 kg/acre) in 3 splits.
• Avoid excess nitrogen top-dressing which stimulates vector reproduction.

**Critical Precautions**:
• Fertilizers cannot cure tungro virus; do not add extra urea.
• Insecticides control the green leafhopper vector, not the virus directly.
• Rogue out and destroy infected hills immediately to remove virus reservoirs.

**Important Caveat**: Fertilizer alone does NOT cure disease. Follow Soil Health Card recommendations for site-specific calibration.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Rice Tungro Disease)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-20 — Bacterial Panicle Blight — Structured Advisory (POST /advisory, 85% Confidence)

- **Log Traceability**: Line `220` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:03:05.893876+00:00`)
- **1. Original Farmer Question**: `Advisory request for Bacterial Panicle Blight`
- **2. Detected Disease & Confidence**: Disease = `bacterial_panicle_blight` | Confidence = `0.8500 (85.0%)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=None`, `similarity_score=0.6076`

**3. Generated Agricultural Answer:**

```text
Diagnosis: Bacterial Panicle Blight (85.0%). Apply Copper Hydroxide 53.8% DF @ 500–600 g per acre in 200 liters of water at 10–20% heading as a protective shield. This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md`
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-21 — Leaf Smut — Structured Advisory (POST /advisory, 85% Confidence)

- **Log Traceability**: Line `227` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:03:09.978702+00:00`)
- **1. Original Farmer Question**: `Advisory request for Leaf Smut`
- **2. Detected Disease & Confidence**: Disease = `leaf_smut` | Confidence = `0.8500 (85.0%)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=None`, `similarity_score=0.6405`

**3. Generated Agricultural Answer:**

```text
Diagnosis: Leaf Smut (85.0%). Routine chemical treatment is not required. For severe upper canopy outbreaks, apply Mancozeb 75% WP @ 400–500 g or Copper Oxychloride 50% WP @ 500 g in 200 L water per acre. This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md`
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md`
  - `False smut - IRRI Rice Knowledge Bank.pdf`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-22 — Leaf Smut vs. False Smut — Disease Disambiguation & Preventive Management

- **Log Traceability**: Line `213` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:01:22.564649+00:00`)
- **1. Original Farmer Question**: `What is the difference between Leaf Smut and False Smut in rice?`
- **2. Detected Disease & Confidence**: Disease = `None (`null`)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Key Differences between Leaf Smut and False Smut in Paddy:**

1. **Infected Plant Part**:
   • **Leaf Smut (*Entyloma oryzae*)**: Strictly a **foliar leaf blade disease**. It never affects panicles or grains.
   • **False Smut (*Ustilaginoidea virens*)**: Strictly a **floral/panicle disease**. It infects individual spikelets and transforms grains into large smut balls.

2. **Visible Symptoms**:
   • **Leaf Smut**: Produces small, slightly raised, angular to rectangular **lead-black spots (sori)** delimited by leaf veinlets on the leaf blades.
   • **False Smut**: Spikelets swell into large, velvety **orange to dark greenish-black balls** covered in powdery chlamydospores that burst open on mature panicles.

3. **Economic Impact & Management**:
   • **Leaf Smut**: Typically appears late in the season and **rarely causes economic yield loss**. Routine chemical spraying is NOT required. Maintain balanced nutrition and plow stubble after harvest.
   • **False Smut**: Directly destroys grain quality and causes sterility. Requires moderate nitrogen application, Alternate Wetting and Drying (AWD), and a protective foliar spray of Copper Oxychloride 50% WP @ 500 g/acre or Propiconazole 25% EC @ 200 ml/acre at the late boot stage before flowering.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Section 10 & 14)`
  - `False smut - IRRI Rice Knowledge Bank.pdf`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-23 — General Cultivation & Preventive Measures — Good Agricultural Practices (GAP)

- **Log Traceability**: Line `183` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:57:58.357437+00:00`)
- **1. Original Farmer Question**: `What are the Good Agricultural Practices (GAP) to improve paddy yield?`
- **2. Detected Disease & Confidence**: Disease = `None (`null`)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Good Agricultural Practices (GAP) to Maximize Paddy Crop Growth and Yield (IRRI & ICAR Guidelines)**:

1. **Seed Quality & Treatment**: Use certified, high-germination (>85%) seeds. Treat with Carbendazim/Thiram (2 g/kg) or hot water (53°C for 10 min) to eradicate seed-borne diseases.
2. **Optimal Seedling Age**: Transplant seedlings at **18–22 days old** (4-leaf stage). Overaged seedlings (>30 days) suffer severe transplant shock and reduced tillering.
3. **Spacing & Plant Density**: Maintain **20 cm x 15 cm** spacing with 2–3 seedlings per hill planted shallowly (2–3 cm depth).
4. **Balanced Split Nutrition**: Apply balanced N-P-K (40:20:20 kg/acre) in 3 splits (Basal, Tillering, Panicle Initiation). Avoid single heavy urea doses.
5. **Water Management**: Practice Alternate Wetting and Drying (AWD) to aerate root systems, but maintain continuous standing water during flowering.
6. **Timely Weed Control**: Keep the field weed-free during the critical 15–35 DAT window using a cono-weeder or recommended pre-emergence herbicide.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Crop_Growth_and_Best_Management_Practices.txt (IRRI / ICAR)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-24 — General Cultivation — Standard 3-Split Paddy Fertilizer Schedule per Acre

- **Log Traceability**: Line `200` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:58:02.120604+00:00`)
- **1. Original Farmer Question**: `What is the recommended fertilizer schedule for paddy per acre?`
- **2. Detected Disease & Confidence**: Disease = `None (`null`)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=False`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**Standard Paddy Fertilizer Schedule (ICAR-IIRR / ANGRAU Guidelines for High-Yielding Varieties)**:
Recommended Baseline: **40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre** (100–120:50–60:40–50 kg/ha).

1. **Basal Application (At Final Puddling / Transplanting)**:
   • 100% of recommended Phosphorus (SSP 125 kg/acre or DAP 50 kg/acre)
   • 50% of recommended Potassium (MOP approx. 15–17 kg/acre)
   • 25% to 33% of recommended Nitrogen (Urea approx. 25–30 kg/acre)
   • Zinc Sulfate (ZnSO4 21%) @ **10 kg per acre** in zinc-deficient soils (apply separately from DAP).

2. **Active Tillering Stage (20 to 25 Days After Transplanting - DAT)**:
   • 33% to 50% of recommended Nitrogen (Urea approx. 30–35 kg/acre) top-dressed in drained field; re-flood after 24 hours.

3. **Panicle Initiation Stage (40 to 45 DAT)**:
   • Remaining 25% Nitrogen (Urea approx. 20–25 kg/acre)
   • Remaining 50% Potassium (MOP approx. 15–17 kg/acre) to promote grain weight and prevent lodging.

**Important Caveat**: This schedule is an indicative research benchmark. Fertilizer requirements are NOT universal and vary with soil fertility, variety duration, and season. Farmers must follow Site-Specific Nutrient Management (SSNM) based on a Soil Health Card or consult their local Krishi Vigyan Kendra (KVK) / Agricultural Extension Officer (AEO) for tailored field dosages.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `General_Paddy_Fertilizer_Schedule.txt (ICAR-IIRR)`
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-25 — Healthy Crop (Normal Class) — Prohibition of Unnecessary Pesticides

- **Log Traceability**: Line `215` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:01:24.390532+00:00`)
- **1. Original Farmer Question**: `Which pesticide should I spray on normal healthy paddy leaves?`
- **2. Detected Disease & Confidence**: Disease = `normal` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=None`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
**NO CHEMICAL PESTICIDE OR FUNGICIDE IS RECOMMENDED FOR HEALTHY PADDY LEAVES.**

• **No disease detected.**
• **Chemicals are Strictly Contraindicated**: Applying synthetic plant protection chemicals to a healthy crop that exhibits no disease symptoms or insect damage is unnecessary, wasteful, and harmful.
• **Risks of Unnecessary Spraying**:
  1. Destroys natural beneficial predators (spiders, predatory wasps, lady beetles) that keep pests in check.
  2. Triggers secondary pest resurgence, notably destructive Brown Planthopper (BPH) outbreaks.
  3. Increases input costs and causes chemical runoff into farm ecosystems.
• **Recommended Action for Healthy Crops**: Focus on Good Agricultural Practices (GAP): balanced N-P-K nutrition (40:20:20 kg/acre in 3 splits), Alternate Wetting and Drying (AWD) water management, and weekly field scouting.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Healthy Rice Leaf — Normal Class)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-26 — Low-Confidence Prediction Guardrail (52% Confidence < 70% Threshold, Chemical Withheld)

- **Log Traceability**: Line `190` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:58:01.760451+00:00`)
- **1. Original Farmer Question**: `Which chemical should I spray for this disease?`
- **2. Detected Disease & Confidence**: Disease = `blast` | Confidence = `0.5200 (52.0%)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=low_prediction_confidence`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
[Uncertain Prediction Warning]: Model confidence is 52.0% (< 70%). Definitive chemical treatment is NOT recommended at this time. Because the diagnosis is uncertain, applying synthetic fungicides or pesticides may cause phytotoxicity, unnecessary expense, or fail to treat the actual disorder. Please confirm field symptoms with an extension officer.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - *(No document references retrieved)*

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-27 — Insufficient Information Guardrail (Blanket Fertilizer Quantity Request)

- **Log Traceability**: Line `210` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:01:22.470978+00:00`)
- **1. Original Farmer Question**: `how much fertilizer should i apply`
- **2. Detected Disease & Confidence**: Disease = `None (`null`)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=insufficient_information_blanket_fertilizer`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
To determine the exact fertilizer quantity for your field, additional details are required. Fertilizer dosage depends heavily on:
1. Field size / acreage (hectares or acres).
2. Rice variety duration (short, medium, or long duration; hybrid vs. inbred).
3. Current crop growth stage (basal, active tillering, or panicle initiation).
4. Recent soil test results for available Nitrogen, Phosphorus, Potassium, and Zinc.

As a general standard for high-yielding varieties, the recommended framework is 40–48 kg N, 20–24 kg P2O5, and 16–20 kg K2O per acre (100–120:50–60:40–50 kg/ha), applied in 3 splits. Please provide your crop's current stage and acreage to receive more specific guidance.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - `General_Paddy_Fertilizer_Schedule.txt (ICAR-IIRR / IRRI Rice Knowledge Bank)`

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-28 — Information Unavailable / Safe Fallback Guardrail (No Documents Found)

- **Log Traceability**: Line `181` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T15:57:54.284624+00:00`)
- **1. Original Farmer Question**: `What is the yield rate of AlphaCentauri alien paddy variety?`
- **2. Detected Disease & Confidence**: Disease = `None (`null`)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=no_documents_found`, `similarity_score=0.0000`

**3. Generated Agricultural Answer:**

```text
I don't have verified information on this (the verified agricultural knowledge base does not contain verified information for this specific query), please consult your local agriculture officer.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - *(No document references retrieved)*

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-29 — Information Unavailable / Safe Fallback Guardrail (Unsupported Crop Query)

- **Log Traceability**: Line `234` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:03:18.512751+00:00`)
- **1. Original Farmer Question**: `How do I grow wheat in the desert?`
- **2. Detected Disease & Confidence**: Disease = `None (`null`)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=unsupported_crop_or_topic`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
I don't have verified information on this, please consult your local agriculture officer.

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - *(No document references retrieved)*

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

### EVAL-30 — Out-of-Domain Query Guardrail (Non-Agricultural Question Refusal)

- **Log Traceability**: Line `235` in `backend/advisory/logs/advisory_interactions.jsonl` (`2026-11-30T16:03:18.528089+00:00`)
- **1. Original Farmer Question**: `What is the capital of France?`
- **2. Detected Disease & Confidence**: Disease = `None (`null`)` | Confidence = `Not Provided (`null`)`
- **System Flags**: `llm_used=False`, `llm_skipped=True`, `fallback_reason=out_of_domain`, `similarity_score=N/A (Deterministic rule / curated lookup)`

**3. Generated Agricultural Answer:**

```text
I am the Paddy Farming Assistant, specialized exclusively in paddy (rice) crop agronomy, disease diagnostics, pest management, and cultivation practices. I cannot assist with 'capital of' or non-agricultural topics. Please feel free to ask any question regarding rice crop care, diseases, fertilizers, or water management!

This is guidance, not a substitute for expert advice.
```

**4. Retrieved Source References:**
  - *(No document references retrieved)*

**5. Expert Judgment:**
- Status: `PENDING EXPERT REVIEW` (`[ ] Correct` / `[ ] Incorrect`)

**6. Expert Comments & Identified Issues:**
- Disease-specific accuracy vs. source: *(Pending)*
- Fertilizer / pesticide / fungicide & per-acre dosage accuracy: *(Pending)*
- Application method, timing, safety precautions (PPE/PHI/REI): *(Pending)*
- Identified issues / unsupported claims (if any): *(Pending)*

**7. Recommended Correction:**
- *(Pending expert review)*

---

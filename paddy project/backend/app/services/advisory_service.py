"""
Paddy Farming Assistant - Agricultural Advisory Service (Step 9)
Generates structured disease advisories from model predictions.
Integrates directly with the ChromaDB Knowledge Base while adhering to strict
uncertainty thresholds, verified ICAR-IIRR / CIBRC dosages, and safe agricultural practices.
"""

import logging
from typing import Dict, Any, List, Optional, Union
from pathlib import Path

from app import config
from app.services.prediction import get_prediction_for_advisory
from app.services.knowledge_base import (
    KnowledgeBaseService,
    retrieve_disease_knowledge,
    normalize_disease_name,
    DISEASE_DISPLAY_NAMES,
)
from app.services.advisory_logger import log_advisory_interaction


logger = logging.getLogger(__name__)

CONFIDENCE_CERTAINTY_THRESHOLD = 0.70  # 70% certainty threshold per project specifications

# ==============================================================================
# VERIFIED DISEASE-WISE ADVISORY KNOWLEDGE BASE (ICAR-IIRR, CIBRC, ANGRAU, IRRI)
# ==============================================================================
DISEASE_ADVISORY_DATA: Dict[str, Dict[str, Any]] = {
    "bacterial_leaf_blight": {
        "display_name": "Bacterial Leaf Blight",
        "causal_organism": "Xanthomonas oryzae pv. oryzae (Bacterium)",
        "summary": "Bacterial Leaf Blight causes wavy, water-soaked to yellow-orange lesions progressing down leaf blades with bacterial ooze beads. In severe systemic infections during early tillering (kresek phase), whole hills wilt and die.",
        "fertilizer_management": {
            "role_and_purpose": "Balanced nutrition prevents excessive leaf succulence. Over-fertilization with nitrogen drastically thins cell walls and accelerates bacterial invasion.",
            "recommended_practice": [
                "Baseline N-P-K: 40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre (equivalent to 100–120:50–60:40–50 kg/ha) in 3 splits.",
                "Immediate Action upon Infection: Completely suspend nitrogen (urea) top-dressing as soon as blight lesions appear in the field.",
                "Potassium Application: Top-dress additional Potassium as MOP (Muriate of Potash, 60% K2O) @ 15 kg per acre to harden epidermal tissue and reduce disease spread.",
                "Zinc Application: Apply Zinc Sulfate (ZnSO4 21%) @ 10 kg/acre basally in zinc-deficient soils (apply separately from phosphate fertilizers).",
            ],
        },
        "chemical_management": {
            "category": "Copper Protective Bactericide / Antibiotic Combination (CIBRC Approved)",
            "recommended_products": [
                {
                    "name": "Copper Hydroxide 53.8% DF",
                    "formulation": "53.8% Dry Flowable (DF)",
                    "dose_per_acre": "600 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at early symptom detection using a knapsack sprayer; repeat after 10–12 days if disease pressure continues.",
                    "phi": "15–20 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Copper Oxychloride 50% WP + Streptocycline",
                    "formulation": "Copper Oxychloride 50% WP (500 g) + Streptocycline (30–40 g)",
                    "dose_per_acre": "500 g Copper Oxychloride + 30–40 g Streptocycline per acre",
                    "dilution": "Dissolve combination in 200 liters of water per acre",
                    "timing": "Foliar spray during early morning or late afternoon after morning dew has dried.",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Ensure thorough coverage of crop canopy. Spray early morning or late afternoon; do not spray during rain or strong winds.",
        },
        "non_chemical_management": [
            "Resistant Varieties: Cultivate resistant varieties such as Improved Samba Mahsuri (RP Bio-226), DRR Dhan 40, or Swarna-Sub1 BLB lines.",
            "Water Management: Immediately drain standing water from infected fields for 2–3 days to lower canopy humidity. Never run irrigation water from an infected field into a healthy field.",
            "Field Sanitation: Plow under stubble and straw thoroughly after harvest; eradicate volunteer rice seedlings and weed hosts (Leersia hexandra, Cyperus). Do not clip seedling leaf tips in the nursery if BLB is present.",
        ],
        "safety_precautions": [
            "Wear personal protective equipment (PPE): chemical-resistant rubber gloves, face mask, and eye goggles during mixing and spraying.",
            "Do not spray against the wind or during hot midday sun.",
            "Prevent chemical drift or container washings into irrigation canals, ponds, or drinking water sources.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Immediately suspend nitrogen (urea) top-dressing upon blight appearance.",
            "Do not allow irrigation water to flow from infected plots to disease-free plots.",
            "Avoid leaf clipping of seedlings during transplanting to prevent bacterial inoculation.",
        ],
        "prevention": [
            "Plant certified resistant varieties (Improved Samba Mahsuri / RP Bio-226, DRR Dhan 40).",
            "Maintain balanced N-P-K fertilization and apply additional potassium (15 kg MOP/acre).",
            "Plow under rice stubbles immediately after harvest to eradicate bacterial reservoirs.",
        ],
        "treatment_summary": "Suspend urea top-dressing. Drain standing water for 2–3 days. Apply Copper Hydroxide 53.8% DF @ 600 g/acre or Copper Oxychloride 50% WP @ 500 g + Streptocycline @ 30–40 g in 200 L water per acre.",
        "sources": [
            "ICAR-IIRR Hyderabad: Rice Production Technology & Disease Management Package",
            "CIBRC: Major Uses of Pesticides Registered under the Insecticides Act, 1968 for Rice",
            "ANGRAU/PJTSAU: Vyavasaya Panchangam (Rice Plant Protection)",
        ],
    },

    "bacterial_leaf_streak": {
        "display_name": "Bacterial Leaf Streak",
        "causal_organism": "Xanthomonas oryzae pv. oryzicola (Bacterium)",
        "summary": "Bacterial Leaf Streak produces narrow, interveinal brownish translucent streaks with yellow bacterial beads under humid conditions, coalescing into brown blotches that turn grayish-white upon drying.",
        "fertilizer_management": {
            "role_and_purpose": "Balanced nutrition prevents mechanical fragility. High nitrogen rates promote lush vegetative growth that is easily wounded by wind abrasion.",
            "recommended_practice": [
                "Apply standard N-P-K (40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre) in 3 equal splits (basal, tillering, panicle initiation).",
                "Avoid single heavy doses of urea. Ensure adequate potassium nutrition to strengthen cell wall cellulose.",
            ],
        },
        "chemical_management": {
            "category": "Copper Protective Bactericide (CIBRC Approved)",
            "recommended_products": [
                {
                    "name": "Copper Oxychloride 50% WP",
                    "formulation": "50% Wettable Powder (WP)",
                    "dose_per_acre": "500 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply foliar spray at early streak onset or late booting stage if weather conditions favor epidemic spread.",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Direct spray evenly across foliage using a knapsack sprayer.",
        },
        "non_chemical_management": [
            "Seed Treatment: Hot water seed treatment at 53°C–54°C for 10–12 minutes (pre-soak in cold water for 8 hours) to eradicate seed-borne bacterial inoculum.",
            "Field Sanitation: Remove alternate grassy weed hosts along field bunds; plow under stubble after harvest.",
            "Surface Drainage: Ensure good surface drainage during stormy weather.",
        ],
        "safety_precautions": [
            "Use PPE: gloves, face mask, and eye protection. Avoid inhaling spray mist.",
            "Wash hands and face thoroughly with soap and water after application.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Avoid high nitrogen rates that promote succulent leaf tissue.",
            "Drain field after heavy rains to reduce humidity in the micro-canopy.",
        ],
        "prevention": [
            "Treat seeds with hot water (53°C–54°C for 10–12 min) before sowing.",
            "Plow under rice stubbles and remove grassy weeds along bunds.",
        ],
        "treatment_summary": "Apply Copper Oxychloride 50% WP @ 500 g per acre in 200 liters of water at early disease onset.",
        "sources": [
            "IRRI Rice Knowledge Bank: Bacterial Leaf Streak Fact Sheet",
            "ICAR-IIRR Hyderabad: Package of Practices for Rice",
            "CIBRC: Approved Pesticides for Rice",
        ],
    },

    "bacterial_panicle_blight": {
        "display_name": "Bacterial Panicle Blight",
        "causal_organism": "Burkholderia glumae / Burkholderia gladioli (Bacterium)",
        "summary": "Bacterial Panicle Blight infects developing florets during heading and flowering, turning florets brown/straw-colored while branches remain green, resulting in erect, chaffy, aborted panicles with reddish-brown basal grain discoloration.",
        "fertilizer_management": {
            "role_and_purpose": "High nitrogen at late booting promotes floret susceptibility during heat waves.",
            "recommended_practice": [
                "Strictly avoid excessive nitrogen top-dressing at the boot leaf stage. Follow split N application.",
                "Ensure balanced potassium application at panicle initiation (MOP @ 15 kg/acre) to improve grain filling.",
            ],
        },
        "chemical_management": {
            "category": "Copper Bactericide / Seed Protectant",
            "recommended_products": [
                {
                    "name": "Copper Hydroxide 53.8% DF",
                    "formulation": "53.8% Dry Flowable (DF)",
                    "dose_per_acre": "500–600 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply protective foliar spray at 10% to 20% heading stage. Note: Chemical sprays applied after grains have developed are ineffective because the bacterium colonizes the floret interior during pollination.",
                    "phi": "20 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Apply protective spray early in heading. Do not spray during peak midday flowering hours when bees forage.",
        },
        "non_chemical_management": [
            "Certified Seed Selection: Use certified pathogen-free seed from healthy crops.",
            "Planting Calibration: Adjust sowing and transplanting dates so that heading does not coincide with peak heat waves (>25°C night temperatures).",
            "Resistant Cultivars: Screen and plant cultivars with lower floret blighting susceptibility.",
        ],
        "safety_precautions": [
            "Standard PPE: full-sleeved shirt, gloves, mask, and goggles.",
            "Never spray when bees are actively foraging on flowering panicles.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Do not apply excess urea at boot leaf stage.",
            "Chemical applications after grain maturity are completely ineffective.",
        ],
        "prevention": [
            "Use certified pathogen-free seeds.",
            "Adjust planting schedule to avoid heading during peak heat waves.",
        ],
        "treatment_summary": "Apply Copper Hydroxide 53.8% DF @ 500–600 g per acre in 200 liters of water at 10–20% heading as a protective shield.",
        "sources": [
            "IRRI Rice Knowledge Bank: Grain Rot & Bacterial Panicle Blight Fact Sheet",
            "ICAR-IIRR: Technical Bulletin on Emergent Rice Panicle Diseases",
        ],
    },

    "blast": {
        "display_name": "Blast (Leaf, Collar, Node, and Neck Blast)",
        "causal_organism": "Magnaporthe oryzae (anamorph Pyricularia oryzae) (Fungus)",
        "summary": "Rice Blast produces characteristic spindle-shaped (eye-shaped/diamond-shaped) lesions with pointed ends, gray-white centers, and reddish-brown borders on leaves. Neck infection causes rotting at the panicle base, leading to complete grain sterility and broken panicles.",
        "fertilizer_management": {
            "role_and_purpose": "Excessive nitrogen drastically accelerates blast severity by increasing leaf canopy density and succulence. Silicon strengthens epidermal cell walls as a physical barrier against fungal penetration.",
            "recommended_practice": [
                "N-P-K Framework: 40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre (100–120:50–60:40–50 kg/ha).",
                "Split Nitrogen: Apply nitrogen in 3 equal splits (1/3 basal, 1/3 at active tillering 20–25 DAT, 1/3 at panicle initiation 40–45 DAT). Never apply large single doses of urea.",
                "Silicon Application: Apply Calcium Silicate Slag @ 400–800 kg per acre (1–2 tonnes/ha) basally during final land preparation in silicon-deficient soils.",
                "Water Depth: Maintain continuous shallow standing water (2–5 cm) after leaf blast detection; drought stress drastically increases blast infection.",
            ],
        },
        "chemical_management": {
            "category": "Systemic Triazole and Strobilurin Fungicides (CIBRC Registered)",
            "recommended_products": [
                {
                    "name": "Tricyclazole 75% WP",
                    "formulation": "75% Wettable Powder (WP)",
                    "dose_per_acre": "120–160 g per acre (0.6–0.8 g/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Leaf blast: apply at early lesion appearance (2–5% leaf area). Neck blast prevention: apply prophylactic spray at late boot stage (5% panicle emergence) and repeat at 50% heading.",
                    "phi": "30 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Isoprothiolane 40% EC",
                    "formulation": "40% Emulsifiable Concentrate (EC)",
                    "dose_per_acre": "300 ml per acre (1.5 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at first symptom appearance or early heading.",
                    "phi": "30 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Azoxystrobin 18.2% + Difenoconazole 11.4% SC",
                    "formulation": "Suspension Concentrate (SC)",
                    "dose_per_acre": "200 ml per acre (1.0 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at early disease onset; provides both protective and curative action.",
                    "phi": "25 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Kasugamycin 3% SL",
                    "formulation": "3% Soluble Liquid (SL)",
                    "dose_per_acre": "400–500 ml per acre (2.0–2.5 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Foliar spray at early lesion onset.",
                    "phi": "30 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Ensure thorough foliar coverage using a knapsack sprayer with a hollow cone nozzle. Spray during morning or late evening.",
        },
        "non_chemical_management": [
            "Resistant Cultivars: Plant blast-resistant varieties suited to your region (e.g., Swarna, MTU 1010, IR 64, RNR 15048 / Telangana Sona).",
            "Seed Treatment: Treat seeds with Tricyclazole 75% WP @ 2 g/kg seed or Carbendazim 50% WP @ 2 g/kg seed before nursery sowing.",
            "Cultural Practices: Avoid late planting; early sowing with the onset of monsoon reduces epidemic risk. Maintain field sanitation and eradicate volunteer seedlings.",
        ],
        "safety_precautions": [
            "Wear protective apron, rubber gloves, face mask, and eye protection during chemical handling.",
            "Avoid spraying during windy conditions or immediately before expected rain.",
            "Do not enter treated field until spray has dried completely (REI: 24 hours).",
            "Dispose of empty chemical containers safely by triple-rinsing, puncturing, and burying.",
        ],
        "precautions": [
            "Avoid excessive nitrogen fertilizer; always split urea applications.",
            "Maintain 2–5 cm standing water in the field; do not let the field dry out.",
            "Spray neck blast fungicide at 5% panicle emergence before symptoms develop on panicles.",
        ],
        "prevention": [
            "Grow blast-resistant varieties (Swarna, MTU 1010, RNR 15048).",
            "Treat seeds with Tricyclazole 75% WP @ 2 g/kg seed.",
            "Apply Calcium Silicate Slag @ 400–800 kg/acre in silicon-deficient soils.",
        ],
        "treatment_summary": "Spray Tricyclazole 75% WP @ 120–160 g/acre or Azoxystrobin + Difenoconazole @ 200 ml/acre in 200 L water at early lesion onset and repeat at heading.",
        "sources": [
            "ICAR-IIRR Hyderabad: Package of Practices for Rice Plant Protection",
            "CIBRC: Major Uses of Fungicides Registered on Rice",
            "PJTSAU / ANGRAU: Vyavasaya Panchangam (Rice Blast Management)",
            "IRRI Rice Knowledge Bank: Blast Fact Sheet",
        ],
    },

    "brown_spot": {
        "display_name": "Brown Spot",
        "causal_organism": "Bipolaris oryzae (syn. Helminthosporium oryzae) (Fungus)",
        "summary": "Brown Spot causes circular to oval (sesame seed-shaped) lesions with light brown/grayish centers, dark reddish-brown margins, and yellow halos. In severe cases it causes seedling blight and discolored pecky rice grains.",
        "fertilizer_management": {
            "role_and_purpose": "Brown spot is predominantly a disease of nutrient-depleted, poorly fertile soils. Correcting soil deficiencies is the fundamental management requirement.",
            "recommended_practice": [
                "Potassium Top-Dressing: Top-dress MOP (Muriate of Potash) @ 15–20 kg per acre in two splits (active tillering and panicle initiation) to restore nutrient balance.",
                "Silicon Fertilization: Apply Calcium Silicate Slag @ 400–800 kg per acre basally in silicon-deficient soils.",
                "Organic Matter: Incorporate 4–5 tonnes/acre of well-decomposed Farmyard Manure (FYM) or green manure (Sesbania / Dhaincha) before puddling.",
                "Micronutrients: Correct manganese and zinc deficiencies based on Soil Health Card data.",
            ],
        },
        "chemical_management": {
            "category": "Broad-Spectrum Protective and Curative Fungicides (CIBRC Registered)",
            "recommended_products": [
                {
                    "name": "Mancozeb 75% WP",
                    "formulation": "75% Wettable Powder (WP)",
                    "dose_per_acre": "400–500 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply foliar spray at booting and panicle emergence stages if lesions advance to upper canopy.",
                    "phi": "25 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Propiconazole 25% EC",
                    "formulation": "25% Emulsifiable Concentrate (EC)",
                    "dose_per_acre": "200 ml per acre (1.0 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at early symptom emergence or late booting.",
                    "phi": "30 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Propineb 70% WP",
                    "formulation": "70% Wettable Powder (WP)",
                    "dose_per_acre": "600 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Protective spray during vegetative stage.",
                    "phi": "25 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Treat seeds prior to sowing as first-line defense. Foliar sprays are applied if infection reaches upper functional leaves.",
        },
        "non_chemical_management": [
            "Seed Soaking: Hot water seed treatment (53°C–54°C for 10–12 minutes after 8 hours of cold water pre-soaking).",
            "Soil Testing: Obtain a Soil Health Card to identify and correct hidden nutrient deficiencies (especially K and Si).",
            "Water Management: Avoid drought stress and water stagnation.",
        ],
        "safety_precautions": [
            "Wear gloves, mask, and goggles during handling and spraying.",
            "Avoid contamination of farm ponds, waterways, or drinking water sources.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Address underlying soil fertility issues (potassium and manganese).",
            "Avoid water stress and drought during vegetative growth.",
        ],
        "prevention": [
            "Treat seeds with Carbendazim 50% WP @ 2 g/kg seed or hot water (53°C–54°C).",
            "Apply 15–20 kg MOP/acre and 400–800 kg Calcium Silicate Slag/acre.",
            "Incorporate 4–5 tonnes/acre FYM during land preparation.",
        ],
        "treatment_summary": "Correct potassium deficiency with 15–20 kg MOP/acre. Apply Mancozeb 75% WP @ 400–500 g or Propiconazole 25% EC @ 200 ml in 200 L water per acre at booting.",
        "sources": [
            "IRRI Rice Knowledge Bank: Brown Spot Fact Sheet",
            "ICAR-IIRR: Compendium of Rice Diseases & Nutrient Disorders",
            "CIBRC: List of Approved Pesticides for Paddy",
        ],
    },

    "dead_heart": {
        "display_name": "Rice Yellow Stem Borer (Dead Heart / White Head)",
        "causal_organism": "Scirpophaga incertulas (Insect: Lepidoptera)",
        "summary": "Yellow Stem Borer larvae bore into rice stems. In vegetative stages, the central leaf whorl dries and dies, forming a pullable 'Dead Heart'. In reproductive stages, larval boring severs the panicle base, producing erect, empty, bleached 'White Heads'.",
        "fertilizer_management": {
            "role_and_purpose": "Excessive nitrogen creates thick, soft, succulent tillers that attract ovipositing female moths and accelerate larval survival.",
            "recommended_practice": [
                "Apply nitrogen strictly in split applications following soil-test recommendations (3 splits: basal, tillering, panicle initiation).",
                "Avoid applying excess urea during early vegetative and late reproductive stages.",
            ],
        },
        "chemical_management": {
            "category": "Systemic and Ingestion Insecticides (CIBRC Registered)",
            "recommended_products": [
                {
                    "name": "Chlorantraniliprole 18.5% SC (Foliar)",
                    "formulation": "18.5% Suspension Concentrate (SC)",
                    "dose_per_acre": "60 ml per acre (0.3 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply when pest population crosses ETL (5% dead hearts or 1 egg mass/m²; 2% white heads at booting).",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Cartap Hydrochloride 50% SP (Foliar)",
                    "formulation": "50% Soluble Powder (SP)",
                    "dose_per_acre": "400 g per acre (2.0 g/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Foliar spray when larvae hatch from egg masses.",
                    "phi": "21 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Chlorantraniliprole 0.4% GR (Granular)",
                    "formulation": "0.4% Granules (GR)",
                    "dose_per_acre": "4 kg per acre",
                    "dilution": "Broadcast evenly into 2–3 cm standing water",
                    "timing": "Broadcast at 20–25 DAT; maintain standing water for 4–5 days.",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Fipronil 5% SC (Foliar)",
                    "formulation": "5% Suspension Concentrate (SC)",
                    "dose_per_acre": "400–500 ml per acre (2.0–2.5 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at economic threshold level.",
                    "phi": "30 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "For sprays, direct spray to cover foliage and stem bases. For granules, ensure 2–3 cm standing water and do not drain for 7 days.",
        },
        "non_chemical_management": [
            "Seedling Tip Clipping: Clip the top 2–3 cm of seedling leaves before transplanting to remove and destroy stem borer egg masses (destroys >70% of nursery-carried eggs).",
            "Pheromone Trapping: Install female sex pheromone traps (Scirpo-lure) @ 5–8 traps per acre for monitoring and mass trapping male moths.",
            "Biological Control: Release egg parasitoid Trichogramma japonicum @ 40,000–50,000 parasitized eggs per acre starting 15–20 DAT at weekly intervals (3–4 releases).",
            "Stubble Management: Harvest crop at ground level; plow and submerge field stubble immediately after harvest to drown diapausing larvae.",
        ],
        "safety_precautions": [
            "Wear rubber boots, gloves, and protective face shield. Do not touch granules with bare hands.",
            "Do not release irrigation water from treated fields into public drainage for at least 7 days after granular application.",
            "Highly toxic to aquatic organisms and bees; do not spray during flowering periods when honeybees forage.",
            "Re-entry Interval (REI): 48 hours.",
        ],
        "precautions": [
            "Clip seedling leaf-tips before transplanting to eliminate egg masses.",
            "Do not apply excessive nitrogen which encourages moth oviposition.",
            "Keep water standing for 4–5 days after granular insecticide application.",
        ],
        "prevention": [
            "Install pheromone traps @ 5–8 traps/acre.",
            "Release Trichogramma japonicum @ 40,000–50,000 eggs/acre.",
            "Harvest at ground level and plow stubble to destroy diapausing larvae.",
        ],
        "treatment_summary": "Apply Chlorantraniliprole 18.5% SC @ 60 ml/acre or Cartap Hydrochloride 50% SP @ 400 g/acre in 200 L water, or broadcast Chlorantraniliprole 0.4% GR @ 4 kg/acre in standing water.",
        "sources": [
            "CIBRC: Approved Insecticides for Paddy / Rice Yellow Stem Borer",
            "ICAR-IIRR: Integrated Pest Management (IPM) in Rice",
            "PJTSAU / ANGRAU: Vyavasaya Panchangam (Stem Borer Management)",
        ],
    },

    "downy_mildew": {
        "display_name": "Rice Downy Mildew",
        "causal_organism": "Sclerophthora macrospora (Oomycete pathogen)",
        "summary": "Downy Mildew causes severe stunting, abnormal tillering, pale green/yellow chlorotic flecks, and leaf curling. At heading, panicles proliferate abnormally into leafy structures ('Crazy Top').",
        "fertilizer_management": {
            "role_and_purpose": "Balanced fertilization; avoid excess nitrogen in low-lying, poorly drained fields.",
            "recommended_practice": [
                "Follow balanced N-P-K (40:20:20 kg/acre) based on Soil Health Card.",
                "Ensure phosphorus is applied basally for root vigor and disease resistance.",
            ],
        },
        "chemical_management": {
            "category": "Systemic Oomycete Fungicide (CIBRC Registered)",
            "recommended_products": [
                {
                    "name": "Metalaxyl 35% WS (Seed Dressing)",
                    "formulation": "35% Water Soluble Powder (WS)",
                    "dose_per_acre": "2–3 g per kg seed",
                    "dilution": "Slurry treatment on seeds before sowing",
                    "timing": "Pre-sowing seed treatment (mandatory prevention in endemic areas).",
                    "phi": "Seed treatment prior to planting",
                },
                {
                    "name": "Metalaxyl 8% + Mancozeb 64% WP (Foliar)",
                    "formulation": "Wettable Powder (WP)",
                    "dose_per_acre": "500 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply foliar spray if early symptoms appear in nursery or standing crop.",
                    "phi": "25 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Treat seeds prior to sowing. Apply foliar spray with a knapsack sprayer.",
        },
        "non_chemical_management": [
            "Surface Drainage: Ensure rapid surface drainage from nursery beds and young transplanted fields; avoid prolonged submersion (>24 hours).",
            "Sanitation: Rogue out and burn distorted 'crazy top' seedlings immediately. Use certified seeds free of oospores.",
        ],
        "safety_precautions": [
            "Standard PPE: rubber gloves and mask during seed dressing and spray.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Avoid planting in low-lying areas prone to prolonged flooding.",
            "Ensure good drainage in nursery beds.",
        ],
        "prevention": [
            "Treat seeds with Metalaxyl 35% WS @ 2–3 g/kg seed before sowing.",
            "Ensure surface drainage to avoid prolonged water stagnation.",
        ],
        "treatment_summary": "Rogue out distorted crazy-top plants. Apply Metalaxyl 8% + Mancozeb 64% WP @ 500 g per acre in 200 liters of water.",
        "sources": [
            "IRRI Rice Knowledge Bank: Downy Mildew of Rice",
            "ICAR-IIRR: Manual on Rice Diseases",
        ],
    },

    "hispa": {
        "display_name": "Rice Hispa",
        "causal_organism": "Dicladispa armigera (Insect: Chrysomelidae)",
        "summary": "Both adults and grubs damage foliage: adult beetles scrape upper leaf epidermis in parallel white streaks, while grubs mine between epidermal layers producing blistered patches. Damaged leaves dry up giving a scorched appearance.",
        "fertilizer_management": {
            "role_and_purpose": "Avoid high nitrogen fertilization. Dense, lush leaf canopies encourage hispa colonization and egg laying.",
            "recommended_practice": [
                "Apply nitrogen in 3 split doses based on soil test calibration.",
                "Avoid excess urea top-dressings during hispa outbreak periods.",
            ],
        },
        "chemical_management": {
            "category": "Contact and Stomach Insecticides (CIBRC Registered)",
            "recommended_products": [
                {
                    "name": "Chlorpyrifos 20% EC",
                    "formulation": "20% Emulsifiable Concentrate (EC)",
                    "dose_per_acre": "400–500 ml per acre (2.0–2.5 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply foliar spray when beetle count reaches 1–2 adults/hill or 2 damaged leaves/hill.",
                    "phi": "30 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Quinalphos 25% EC",
                    "formulation": "25% Emulsifiable Concentrate (EC)",
                    "dose_per_acre": "400 ml per acre (2.0 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply when pest population crosses economic threshold.",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Profenofos 50% EC",
                    "formulation": "50% Emulsifiable Concentrate (EC)",
                    "dose_per_acre": "400 ml per acre (2.0 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Foliar spray for severe infestation.",
                    "phi": "20 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Direct spray evenly across foliage to target both adult beetles on the leaf surface and grubs inside mines.",
        },
        "non_chemical_management": [
            "Shoot Tip Clipping: Clip and bury shoot tips of nursery seedlings before transplanting (reduces grub population by 75–90%).",
            "Mechanical Sweeping: Use sweep nets in nurseries and early transplanted fields to capture and destroy adult beetles.",
            "Conservation of Natural Enemies: Conserve parasitic wasps (Trichomalopsis apanteloctena, Bracon spp.) and predatory reduviid bugs.",
        ],
        "safety_precautions": [
            "Organophosphates are toxic: wear rubber boots, face mask, rubber gloves, and goggles.",
            "Never spray against wind direction. Do not spray near water reservoirs or beehives.",
            "Re-entry Interval (REI): 48 hours.",
        ],
        "precautions": [
            "Clip seedling shoot tips before transplanting to destroy grubs and eggs.",
            "Do not over-fertilize with nitrogen.",
        ],
        "prevention": [
            "Clip nursery shoot tips before transplanting.",
            "Use sweep nets to mechanically capture adult beetles.",
            "Conserve natural parasitic wasps and spiders.",
        ],
        "treatment_summary": "Apply Chlorpyrifos 20% EC @ 400–500 ml/acre or Quinalphos 25% EC @ 400 ml/acre in 200 liters of water when beetles reach 1–2 per hill.",
        "sources": [
            "CIBRC: Registered Insecticides for Rice Hispa Control",
            "ICAR-IIRR / PJTSAU: Vyavasaya Panchangam (Rice Hispa Management)",
        ],
    },

    "leaf_scald": {
        "display_name": "Leaf Scald",
        "causal_organism": "Microdochium oryzae (syn. Monographella albescens) (Fungus)",
        "summary": "Leaf Scald produces oblong water-soaked lesions starting at leaf tips or margins, expanding into large zonate scald-like lesions with alternating light tan and dark brown wavy bands resembling scald marks.",
        "fertilizer_management": {
            "role_and_purpose": "High single doses of urea promote rapid foliar succulence. Balanced nutrition hardens leaf tissues.",
            "recommended_practice": [
                "Apply nitrogen strictly in split applications (basal, tillering, panicle initiation).",
                "Ensure balanced application of recommended phosphorus and potassium.",
            ],
        },
        "chemical_management": {
            "category": "Protective and Systemic Fungicides (CIBRC Registered)",
            "recommended_products": [
                {
                    "name": "Mancozeb 75% WP",
                    "formulation": "75% Wettable Powder (WP)",
                    "dose_per_acre": "400–500 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at early symptom detection on foliage.",
                    "phi": "20 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Carbendazim 50% WP",
                    "formulation": "50% Wettable Powder (WP)",
                    "dose_per_acre": "200 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply foliar spray when lesions progress along leaf tips.",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Copper Oxychloride 50% WP",
                    "formulation": "50% Wettable Powder (WP)",
                    "dose_per_acre": "500 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Protective foliar spray.",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Direct spray over crop foliage. Treat seeds before sowing as primary prevention.",
        },
        "non_chemical_management": [
            "Clean Cultivation: Remove grassy weed hosts along field bunds and irrigation channels.",
            "Sanitation: Plow under crop residues and stubbles after harvest to destroy fungal perithecia.",
            "Seed Treatment: Treat seeds with Carbendazim 50% WP @ 2 g/kg seed before nursery sowing.",
        ],
        "safety_precautions": [
            "Wear standard PPE: gloves, mask, and protective clothing.",
            "Wash skin and equipment thoroughly after application.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Avoid high single doses of nitrogen fertilizer.",
            "Remove alternate grassy weeds from field bunds.",
        ],
        "prevention": [
            "Treat seeds with Carbendazim 50% WP @ 2 g/kg seed.",
            "Plow under rice stubbles to eradicate overwintering fungal structures.",
        ],
        "treatment_summary": "Spray Mancozeb 75% WP @ 400–500 g/acre or Carbendazim 50% WP @ 200 g/acre in 200 liters of water at early lesion onset.",
        "sources": [
            "IRRI Rice Knowledge Bank: Leaf Scald Fact Sheet",
            "ICAR-IIRR: Rice Disease Diagnostic Guide",
        ],
    },

    "leaf_smut": {
        "display_name": "Leaf Smut",
        "causal_organism": "Entyloma oryzae (Fungus)",
        "summary": "Leaf Smut produces small, slightly raised, angular to rectangular lead-black spots (sori) strictly delimited by leaf veinlets on leaf blades. Note: Leaf Smut is strictly a foliar disease, distinct from False Smut (Ustilaginoidea virens) which transforms grains into large velvety smut balls.",
        "fertilizer_management": {
            "role_and_purpose": "Balanced fertilization. Excessive nitrogen favors leaf spotting.",
            "recommended_practice": [
                "Avoid excessive nitrogen top-dressing. Follow 3-split schedule.",
                "Ensure recommended potassium is applied to promote leaf cuticle strength.",
            ],
        },
        "chemical_management": {
            "category": "Protective Foliar Fungicides (When Justified)",
            "recommended_products": [
                {
                    "name": "Mancozeb 75% WP",
                    "formulation": "75% Wettable Powder (WP)",
                    "dose_per_acre": "400–500 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Under normal conditions, Leaf Smut appears late in the season and rarely causes economic yield loss, so routine chemical spray is NOT required. In severe outbreaks threatening upper canopy during panicle emergence, apply as protective foliar spray.",
                    "phi": "20 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Copper Oxychloride 50% WP",
                    "formulation": "50% Wettable Powder (WP)",
                    "dose_per_acre": "500 g per acre",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Protective spray in severe infestations.",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Leaf Smut rarely warrants chemical spray. Only spray if severe premature leaf drying threatens flag leaves.",
        },
        "non_chemical_management": [
            "Field Sanitation: Plow under rice stubble and infected straw after harvest to eradicate overwintering teliospores.",
            "Crop Care: Maintain balanced crop nutrition; avoid late plantings.",
        ],
        "safety_precautions": [
            "Follow standard PPE measures: gloves, mask, and goggles.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Do not confuse Leaf Smut (foliar black spots) with False Smut (panicle smut balls).",
            "Routine chemical spraying is rarely needed as Leaf Smut rarely causes economic yield loss.",
        ],
        "prevention": [
            "Maintain balanced N-P-K fertilization and good field sanitation.",
            "Plow under rice stubbles after harvest to destroy teliospores.",
        ],
        "treatment_summary": "Routine chemical treatment is not required. For severe upper canopy outbreaks, apply Mancozeb 75% WP @ 400–500 g or Copper Oxychloride 50% WP @ 500 g in 200 L water per acre.",
        "sources": [
            "ICAR-IIRR: Compendium of Rice Diseases",
            "State Agricultural Universities (ANGRAU / TNAU): Package of Practices for Rice",
        ],
    },

    "normal": {
        "display_name": "Healthy Rice Leaf (Normal Class)",
        "causal_organism": "None (Healthy Rice Plant)",
        "summary": "No disease detected. The leaf specimen exhibits healthy, normal characteristics with uniform green pigmentation, sturdy upright architecture, and complete absence of fungal lesions, bacterial streaks, insect feeding, or viral chlorosis.",
        "fertilizer_management": {
            "role_and_purpose": "General crop nutrition to maximize tillering, panicle emergence, and grain filling according to crop stage.",
            "recommended_practice": [
                "Basal Application (At Final Puddling / Transplanting): Apply 100% of recommended Phosphorus (SSP 125 kg/acre or DAP 50 kg/acre), 50% Potassium (MOP 15–17 kg/acre), 25% to 33% Nitrogen (Urea 25–30 kg/acre), and Zinc Sulfate (ZnSO4 21%) @ 10 kg/acre (apply separately from DAP).",
                "Active Tillering Stage (20 to 25 DAT): Top-dress 33% to 50% of recommended Nitrogen (Urea 30–35 kg/acre) in a drained field; re-flood after 24 hours.",
                "Panicle Initiation Stage (40 to 45 DAT): Top-dress remaining 25% Nitrogen (Urea 20–25 kg/acre) and remaining 50% Potassium (MOP 15–17 kg/acre) to promote grain weight and prevent lodging.",
            ],
        },
        "chemical_management": {
            "category": "Strictly Contraindicated",
            "recommended_products": [],
            "application_instructions": "No chemical fungicides, bactericides, or synthetic insecticides are recommended or permitted for healthy rice leaves. Chemical application is contraindicated and harmful.",
        },
        "non_chemical_management": [
            "Practice Alternate Wetting and Drying (AWD) water management to aerate root zones and prevent soil toxicity.",
            "Maintain regular weekly field scouting to catch early threshold levels before pests multiply.",
            "Keep field levees and irrigation bunds clean of grassy weeds.",
        ],
        "safety_precautions": [
            "Avoid unverified or prophylactic agrochemical applications merely because the crop looks green.",
            "Applying synthetic chemicals to healthy plants increases production costs, harms beneficial insect predators (spiders, dragonflies), and induces pest resurgence.",
        ],
        "precautions": [
            "No chemical fungicide or pesticide treatments are required or recommended for healthy rice leaves.",
            "Do not apply synthetic plant protection chemicals merely because a crop looks green.",
            "Calibrate fertilizer applications with a Soil Health Card (soil test report) or local KVK guidance.",
        ],
        "prevention": [
            "Maintain balanced N-P-K fertilization according to crop growth stage (avoid single heavy urea doses).",
            "Practice Alternate Wetting and Drying (AWD) water management to aerate the root zone.",
            "Conduct routine weekly field scouting to detect early signs of pest or fungal infection.",
        ],
        "treatment_summary": "No chemical treatment recommended for healthy rice plants.",
        "sources": [
            "ICAR-IIRR: General Fertilizer Schedule and GAP for Lowland Rice",
            "ANGRAU/PJTSAU: Vyavasaya Panchangam (Rice Agronomy)",
            "IRRI Rice Knowledge Bank: Good Agricultural Practices (GAP)",
        ],
    },

    "sheath_blight": {
        "display_name": "Sheath Blight",
        "causal_organism": "Rhizoctonia solani (Fungus)",
        "summary": "Sheath Blight produces oval or elliptical greenish-gray water-soaked spots with irregular brown margins on lower leaf sheaths near water level. Lesions coalesce into snake-skin patterns moving up to the flag leaves and panicles, causing lodging and tiller drying.",
        "fertilizer_management": {
            "role_and_purpose": "Heavy nitrogen fertilization creates dense, humid micro-canopies and soft leaf sheaths that accelerate fungal infection cushions.",
            "recommended_practice": [
                "Strictly limit nitrogen application to recommended levels (not exceeding 48 kg N/acre); avoid single heavy urea top-dressings.",
                "Potassium Application: Apply recommended potassium (MOP @ 30–35 kg/acre total in 2 splits). An additional top-dressing of 15 kg MOP per acre at disease onset strengthens culm silica content and checks lesion ascent.",
                "Incorporate well-decomposed organic manure (FYM @ 4–5 tonnes/acre) to stimulate antagonistic soil microflora.",
            ],
        },
        "chemical_management": {
            "category": "Systemic Sheath Fungicides (CIBRC Registered)",
            "recommended_products": [
                {
                    "name": "Hexaconazole 5% EC",
                    "formulation": "5% Emulsifiable Concentrate (EC)",
                    "dose_per_acre": "400 ml per acre (2.0 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Direct spray nozzle toward lower stem base and leaf sheaths at first detection when disease reaches ETL (10% hills affected).",
                    "phi": "30 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Validamycin 3% L",
                    "formulation": "3% Aqueous Solution (L)",
                    "dose_per_acre": "400–500 ml per acre (2.0–2.5 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at early symptom appearance; repeat after 10–12 days if disease pressure continues.",
                    "phi": "14 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Thifluzamide 24% SC",
                    "formulation": "24% Suspension Concentrate (SC)",
                    "dose_per_acre": "150 ml per acre (0.75 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at first lesion appearance on lower sheaths.",
                    "phi": "21 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Azoxystrobin 18.2% + Difenoconazole 11.4% SC",
                    "formulation": "Suspension Concentrate (SC)",
                    "dose_per_acre": "200 ml per acre (1.0 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at tillering to late booting stage.",
                    "phi": "25 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Trifloxystrobin 25% + Tebuconazole 50% WG",
                    "formulation": "75% Water Dispersible Granules (WG)",
                    "dose_per_acre": "80 g per acre (0.4 g/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at early disease outbreak.",
                    "phi": "21 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Direct the spray nozzle toward the lower stem base and leaf sheaths where lesions originate. Spraying only the top canopy will not control sheath blight.",
        },
        "non_chemical_management": [
            "Crop Spacing: Maintain wider hill spacing (20 cm × 15 cm) with 2–3 seedlings per hill to facilitate air circulation and lower canopy humidity.",
            "Weed Management: Remove wild host grasses (Echinochloa colona, Cyperus) on field bunds and levees where sclerotia survive.",
            "Water Management: Practice Alternate Wetting and Drying (AWD); drain the field periodically to expose lower sheaths to sunlight.",
            "Varietal Status: There are no completely immune rice varieties; plant moderately tolerant varieties.",
        ],
        "safety_precautions": [
            "Wear rubber boots, gloves, face mask, and eye protection. Direct spray downward; avoid spray drift.",
            "Toxic to aquatic life; do not drain treated fields into fish ponds or natural water channels.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Direct spray nozzle toward the lower stem base where the disease initiates.",
            "Avoid excessive nitrogen and overly dense planting spacing.",
            "Apply additional 15 kg MOP/acre to strengthen culms.",
        ],
        "prevention": [
            "Adopt 20 cm × 15 cm spacing with 2–3 seedlings per hill.",
            "Remove weed hosts (Echinochloa, Cyperus) along field bunds.",
            "Drain field periodically using AWD to reduce lower canopy moisture.",
        ],
        "treatment_summary": "Direct spray to lower stem base using Hexaconazole 5% EC @ 400 ml/acre, Validamycin 3% L @ 400–500 ml/acre, or Thifluzamide 24% SC @ 150 ml/acre in 200 L water.",
        "sources": [
            "CIBRC: Registered Fungicides for Sheath Blight in Paddy",
            "ICAR-IIRR Hyderabad: Package of Practices for Rice (Sheath Blight)",
            "PJTSAU / ANGRAU: Vyavasaya Panchangam (Rice Plant Protection)",
        ],
    },

    "tungro": {
        "display_name": "Rice Tungro Disease",
        "causal_organism": "Rice Tungro Spherical Virus (RTSV) & Rice Tungro Bacilliform Virus (RTBV) (Vector: Green Leafhopper - Nephotettix virescens)",
        "summary": "Rice Tungro is a viral disease transmitted by Green Leafhoppers (GLH). Leaves display vibrant orange-yellow discoloration starting from tips, severe plant stunting, reduced tillering, delayed flowering, and sterile panicles in patchy field clusters.",
        "fertilizer_management": {
            "role_and_purpose": "Fertilizer CANNOT cure viral infections. Applying extra nitrogen to 'green up' stunted yellow plants is ineffective and attracts more leafhopper vectors.",
            "recommended_practice": [
                "Maintain balanced N-P-K nutrition (40:20:20 kg/acre) in 3 splits.",
                "Avoid excess nitrogen top-dressing which stimulates vector reproduction.",
            ],
        },
        "chemical_management": {
            "category": "Systemic Neonicotinoid Insecticides for Vector Control (CIBRC Registered)",
            "recommended_products": [
                {
                    "name": "Thiamethoxam 25% WG",
                    "formulation": "25% Water Dispersible Granules (WG)",
                    "dose_per_acre": "40 g per acre (0.2 g/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Foliar spray directed at the base and foliage where green leafhoppers congregate when population reaches ETL (1 GLH/tiller in endemic areas).",
                    "phi": "15 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Imidacloprid 17.8% SL",
                    "formulation": "17.8% Soluble Liquid (SL)",
                    "dose_per_acre": "40–50 ml per acre (0.2–0.25 ml/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply at early vector detection or nursery stage.",
                    "phi": "21 days Pre-Harvest Interval (PHI)",
                },
                {
                    "name": "Dinotefuran 20% SG",
                    "formulation": "20% Soluble Granules (SG)",
                    "dose_per_acre": "60–80 g per acre (0.3–0.4 g/L)",
                    "dilution": "Dissolve in 200 liters of water per acre",
                    "timing": "Apply when leafhopper nymphs or adults appear.",
                    "phi": "21 days Pre-Harvest Interval (PHI)",
                },
            ],
            "application_instructions": "Direct spray toward plant base and foliage where leafhoppers congregate. Chemical sprays target the insect vector, NOT the virus directly.",
        },
        "non_chemical_management": [
            "Rogueing: Immediately uproot, remove, and bury severely infected yellowed hills to eliminate the virus reservoir.",
            "Synchronous Community Planting: Practice synchronous planting across adjacent farms within 2–3 weeks to break the continuous breeding cycle of the vector.",
            "Resistant Varieties: Plant tungro-tolerant or GLH-resistant cultivars (e.g., Vikramarya, IET 9994, Bharani, Suraksha).",
            "Sanitation: Plow under crop stubbles and volunteer rice immediately after harvest to destroy diapausing leafhopper eggs and viral reservoirs.",
        ],
        "safety_precautions": [
            "Neonicotinoids are toxic to honeybees: never spray during active bee pollination hours. Spray late in the evening.",
            "Wear PPE: chemical-resistant gloves, face mask, and overalls. Wash thoroughly after application.",
            "Re-entry Interval (REI): 24 hours.",
        ],
        "precautions": [
            "Fertilizers cannot cure tungro virus; do not add extra urea.",
            "Insecticides control the green leafhopper vector, not the virus directly.",
            "Rogue out and destroy infected hills immediately to remove virus reservoirs.",
        ],
        "prevention": [
            "Grow tungro-resistant varieties (Vikramarya, Bharani, Suraksha).",
            "Practice synchronous community planting within a 2–3 week window.",
            "Plow under infected rice stubbles immediately after harvest.",
        ],
        "treatment_summary": "Rogue out infected hills. Control Green Leafhopper vector by spraying Thiamethoxam 25% WG @ 40 g/acre or Imidacloprid 17.8% SL @ 40–50 ml/acre in 200 L water.",
        "sources": [
            "CIBRC: Approved Insecticides for Green Leafhopper / Tungro Vector Management in Rice",
            "ICAR-IIRR: Tungro Disease Diagnostic and Vector Control Manual",
            "IRRI Rice Knowledge Bank: Tungro Fact Sheet",
        ],
    },
}


class AdvisoryService:
    """
    Dedicated service for generating agronomic disease advisories
    grounded strictly in the authoritative IRRI/ICAR/CIBRC knowledge base.
    """

    _instance: Optional["AdvisoryService"] = None

    @classmethod
    def get_instance(cls) -> "AdvisoryService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def generate_advisory(
        self,
        prediction_input: Union[Dict[str, Any], bytes, str, Path],
        top_k: int = 3,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generates an agronomic disease advisory from a prediction dictionary,
        prediction ID, or image input.

        Args:
            prediction_input: Prediction dictionary (with disease and confidence) or image bytes.
            top_k: Number of knowledge chunks to retrieve.
            session_id: Optional session ID for audit logging.

        Returns:
            Dict containing structured advisory covering fertilizer, chemical,
            non-chemical management, safety precautions, confidence rating, and source citations.
        """
        # 1. Resolve prediction details using existing Step 7 integration helper
        pred = get_prediction_for_advisory(prediction_input)
        raw_disease = pred.get("disease_name") or pred.get("disease") or "unknown"
        canonical_disease = normalize_disease_name(raw_disease)
        confidence = float(pred.get("confidence", 0.0))
        top_3 = pred.get("top_3_predictions", [])
        is_healthy = bool(pred.get("is_healthy", canonical_disease == "normal"))

        display_name = DISEASE_DISPLAY_NAMES.get(canonical_disease, raw_disease.replace("_", " ").title())
        conf_percentage = round(confidence * 100.0, 1)

        # 2. Retrieve authoritative disease knowledge from ChromaDB
        kb_result = retrieve_disease_knowledge(
            question=f"What are the fertilizer, fungicide, pesticide, and management recommendations for {display_name}?",
            disease_name=canonical_disease if canonical_disease != "unknown" else None,
            top_k=top_k,
        )
        chunks = kb_result.get("chunks", [])

        # 3. Determine Certainty and Confidence Status
        is_low_confidence = confidence < CONFIDENCE_CERTAINTY_THRESHOLD

        uncertainty_warning: Optional[str] = None
        if is_low_confidence:
            uncertainty_warning = (
                f"Prediction confidence is {conf_percentage}%, which is below the 70% certainty threshold. "
                "Because the diagnosis is uncertain, definitive chemical treatments must NOT be applied immediately. "
                "Monitor the field closely for additional symptoms, review the alternative diagnoses below, "
                "or consult a local agricultural extension officer (AEO/KVK) before chemical intervention."
            )

        # Retrieve disease advisory record (fallback to normal if healthy, or template)
        disease_data = DISEASE_ADVISORY_DATA.get(canonical_disease, {})
        if not disease_data and is_healthy:
            disease_data = DISEASE_ADVISORY_DATA.get("normal", {})

        # 4. Handle "normal" (Healthy Rice Leaf) Class
        if canonical_disease == "normal" or is_healthy:
            normal_data = DISEASE_ADVISORY_DATA["normal"]
            res = {
                "status": "success",
                "diagnosis_status": "No disease detected",
                "disease": "normal",
                "disease_name": normal_data["display_name"],
                "confidence": confidence,
                "confidence_percentage": conf_percentage,
                "is_healthy": True,
                "low_confidence": is_low_confidence,
                "warning": uncertainty_warning,
                "top_3_predictions": top_3,
                "summary": normal_data["summary"],
                "fertilizer_management": normal_data["fertilizer_management"],
                "chemical_management": normal_data["chemical_management"],
                "non_chemical_management": normal_data["non_chemical_management"],
                "safety_precautions": normal_data["safety_precautions"],
                "precautions": normal_data["precautions"],
                "prevention": normal_data["prevention"],
                "treatment_recommendations": normal_data["treatment_summary"],
                "sources_consulted": [
                    {
                        "source_file": c.get("source_file"),
                        "disease": c.get("disease"),
                        "chunk_id": c.get("chunk_id"),
                        "similarity": c.get("similarity_score"),
                    }
                    for c in chunks
                ] if chunks else [
                    {"source_file": "Paddy_Disease_Fertilizer_Pesticide_Advisory.md", "disease": "normal"}
                ],
                "disclaimer": f"Agricultural advisory generated based on official ICAR-IIRR and IRRI documentation. {config.EXPERT_ADVICE_DISCLAIMER}",
            }
            log_advisory_interaction(
                session_id=session_id,
                question=f"Advisory request for {normal_data['display_name']}",
                final_response=f"Diagnosis: {normal_data['display_name']}. No disease detected. No chemicals recommended. {config.EXPERT_ADVICE_DISCLAIMER}",
                detected_disease="normal",
                prediction_confidence=confidence,
                retrieved_document_references=[c.get("source_file", "Paddy_Disease_Fertilizer_Pesticide_Advisory.md") for c in chunks] if chunks else ["Paddy_Disease_Fertilizer_Pesticide_Advisory.md"],
                retrieval_similarity_score=chunks[0].get("similarity_score") if chunks else None,
                llm_used=False,
                llm_skipped=True,
                has_chemical_or_fertilizer_info=False,
            )
            return res

        # 5. Extract structured guidance for diseased classes
        if not disease_data:
            # Fallback for unregistered or ambiguous category
            res = {
                "status": "success",
                "diagnosis_status": "Disease detected (Unregistered Class)",
                "disease": canonical_disease,
                "disease_name": display_name,
                "confidence": confidence,
                "confidence_percentage": conf_percentage,
                "is_healthy": False,
                "low_confidence": True,
                "warning": f"Disease category '{canonical_disease}' requires field extension verification.",
                "top_3_predictions": top_3,
                "summary": f"Diagnosis: {display_name}. Consult local Krishi Vigyan Kendra (KVK).",
                "fertilizer_management": {
                    "role_and_purpose": "Follow balanced N-P-K fertilization based on Soil Health Card.",
                    "recommended_practice": ["Apply balanced N-P-K in split doses; avoid excessive urea."]
                },
                "chemical_management": {
                    "category": "Withheld",
                    "recommended_products": [],
                    "application_instructions": "Consult an agricultural extension officer before applying chemicals."
                },
                "non_chemical_management": ["Practice field sanitation and crop monitoring."],
                "safety_precautions": ["Follow standard chemical handling safety procedures."],
                "precautions": ["Consult local agricultural extension for positive diagnosis."],
                "prevention": ["Plant certified disease-resistant varieties."],
                "treatment_recommendations": "Consult an extension officer for verified local recommendations.",
                "sources_consulted": [],
                "disclaimer": f"Do not apply unverified chemical dosages. {config.EXPERT_ADVICE_DISCLAIMER}",
            }
            log_advisory_interaction(
                session_id=session_id,
                question=f"Advisory request for {display_name}",
                final_response=f"Diagnosis: {display_name} (Unregistered). Consult KVK. {config.EXPERT_ADVICE_DISCLAIMER}",
                detected_disease=canonical_disease,
                prediction_confidence=confidence,
                retrieved_document_references=[],
                retrieval_similarity_score=None,
                llm_used=False,
                llm_skipped=True,
                fallback_reason="unregistered_disease_class",
                has_chemical_or_fertilizer_info=False,
            )
            return res

        fertilizer_mgmt = disease_data.get("fertilizer_management", {})
        chemical_mgmt = disease_data.get("chemical_management", {})
        non_chemical_mgmt = disease_data.get("non_chemical_management", [])
        safety_prec = disease_data.get("safety_precautions", [])
        precautions = disease_data.get("precautions", [])
        prevention = disease_data.get("prevention", [])
        treatment_summary = disease_data.get("treatment_summary", "")

        # 6. Override definitive chemical treatment if confidence is low (< 70%)
        if is_low_confidence:
            treatment_summary = (
                f"[Uncertain Prediction Warning]: Model confidence is {conf_percentage}% (< 70%). "
                "Definitive chemical treatment is NOT recommended at this time. "
                "Because the diagnosis is uncertain, applying synthetic fungicides or pesticides may cause phytotoxicity, "
                "unnecessary expense, or fail to treat the actual disorder. Please confirm field symptoms, review alternative "
                "diagnoses below, or consult an agricultural extension officer (AEO/KVK) before chemical intervention."
            )
            chemical_mgmt = {
                "category": "Withheld Due to Diagnosis Uncertainty",
                "recommended_products": [],
                "application_instructions": (
                    f"Definitive chemical treatments are withheld because prediction confidence is {conf_percentage}% "
                    "(< 70% threshold). Confirm field symptoms and consult an extension officer before chemical spraying."
                ),
            }

        res = {
            "status": "success",
            "diagnosis_status": "Disease detected" if not is_low_confidence else "Disease detected (Low Confidence Diagnosis)",
            "disease": canonical_disease,
            "disease_name": display_name,
            "confidence": confidence,
            "confidence_percentage": conf_percentage,
            "is_healthy": False,
            "low_confidence": is_low_confidence,
            "warning": uncertainty_warning,
            "top_3_predictions": top_3,
            "summary": disease_data.get("summary", f"Specimen diagnosed as {display_name} with {conf_percentage}% confidence."),
            "fertilizer_management": fertilizer_mgmt,
            "chemical_management": chemical_mgmt,
            "non_chemical_management": non_chemical_mgmt,
            "safety_precautions": safety_prec,
            "precautions": precautions,
            "prevention": prevention,
            "treatment_recommendations": treatment_summary,
            "sources_consulted": [
                {
                    "source_file": c.get("source_file"),
                    "disease": c.get("disease"),
                    "chunk_id": c.get("chunk_id"),
                    "similarity": c.get("similarity_score"),
                }
                for c in chunks
            ] if chunks else [
                {"source_file": "Paddy_Disease_Fertilizer_Pesticide_Advisory.md", "disease": canonical_disease}
            ],
            "disclaimer": f"Agricultural advisory generated based on official ICAR-IIRR, CIBRC, and IRRI documentation. Calibrate dosages with a Soil Health Card. {config.EXPERT_ADVICE_DISCLAIMER}",
        }
        log_advisory_interaction(
            session_id=session_id,
            question=f"Advisory request for {display_name}",
            final_response=f"Diagnosis: {display_name} ({conf_percentage}%). {treatment_summary} {config.EXPERT_ADVICE_DISCLAIMER}",
            detected_disease=canonical_disease,
            prediction_confidence=confidence,
            retrieved_document_references=[c.get("source_file", "Paddy_Disease_Fertilizer_Pesticide_Advisory.md") for c in chunks] if chunks else ["Paddy_Disease_Fertilizer_Pesticide_Advisory.md"],
            retrieval_similarity_score=chunks[0].get("similarity_score") if chunks else None,
            llm_used=False,
            llm_skipped=True,
            fallback_reason="low_confidence" if is_low_confidence else None,
            has_chemical_or_fertilizer_info=True,
        )
        return res


# Global helper function
def get_disease_advisory(
    prediction_input: Union[Dict[str, Any], bytes, str, Path],
    top_k: int = 3,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Step 9 & Step 10 Helper: Accepts prediction output or leaf image and returns
    a fully structured, grounded disease advisory.
    """
    service = AdvisoryService.get_instance()
    return service.generate_advisory(prediction_input, top_k=top_k, session_id=session_id)

    service = AdvisoryService.get_instance()
    return service.generate_advisory(prediction_input, top_k=top_k)

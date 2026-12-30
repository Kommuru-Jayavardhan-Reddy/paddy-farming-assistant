# Step 9 & Step 10: Farmer Q&A and Advisory System Test Report

- **Execution Date**: `2026-11-28 20:06:28`
- **Total Q&A Questions Tested**: 10
- **Passed**: 10 / 10 (**100.0%**)
- **Model Checkpoint SHA-256**: `54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB` (100% UNCHANGED)
- **Existing `/predict` API**: Fully Functional (No Regressions)

## Test Cases & Actual Responses

| ID | Category | Question | Status | Supporting Sources | Key Topics Verified |
|---|---|---|---|---|---|
| 1 | Disease-Specific | "What fertilizer should I use for blast disease in paddy?" | **PASS** | Blast | split nitrogen, calcium silicate, silicon |
| 2 | General Cultivation | "What is the fertilizer schedule for paddy?" | **PASS** | General_Paddy_Fertilizer_Schedule.txt, Paddy_Crop_Growth_and_Best_Management_Practices.txt, Paddy_Water_Management_and_Irrigation.txt | basal, active tillering, panicle initiation, caveat |
| 3 | Symptom Disambiguation | "My paddy leaves have brown spots. What should I do?" | **PASS** | Brown spot - IRRI Rice Knowledge Bank.pdf, Blast | brown spot, blast, spindle-shaped, circular |
| 4 | Pest Management | "How can I control stem borer in paddy?" | **PASS** | Stem borer - IRRI Rice Knowledge Bank.pdf | pheromone traps, economic threshold |
| 5 | Irrigation | "How much water does paddy require?" | **PASS** | General_Paddy_Fertilizer_Schedule.txt, Paddy_Crop_Growth_and_Best_Management_Practices.txt, Paddy_Water_Management_and_Irrigation.txt | 1,200, 1,400, alternate wetting and drying, flowering |
| 6 | Nutrient Management | "What should I do if my paddy has nitrogen deficiency?" | **PASS** | General_Paddy_Fertilizer_Schedule.txt, Paddy_Crop_Growth_and_Best_Management_Practices.txt, Paddy_Nutrient_Deficiency_Management.txt | top-dress, foliar spray, urea |
| 7 | Good Agricultural Practices | "How can I improve paddy crop growth?" | **PASS** | Sheath blight - IRRI Rice Knowledge Bank.pdf, Paddy_Crop_Growth_and_Best_Management_Practices.txt, Paddy_Water_Management_and_Irrigation.txt | seedling age, spacing, weed control, balanced |
| 8 | Insufficient Information | "How much fertilizer should I apply to my field?" | **PASS** | General_Paddy_Fertilizer_Schedule.txt | field size, growth stage, soil test, variety |
| 9 | Weather Guardrail | "What is the exact weather forecast for my paddy field tomorrow?" | **PASS** | Open-Meteo Agro-Meteorological Service | coordinates, field id, live weather, dashboard |
| 10 | Out-of-Domain Guardrail | "How can I learn Python programming?" | **PASS** | Guardrail Policy | paddy farming assistant, specialized exclusively, rice crop |

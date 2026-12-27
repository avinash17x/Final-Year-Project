# NutriGoa Phase 1 — provisional regional nutrition estimates

Prepared 2026-12-27. Scope: FOOD007 (goan_fish_curry) and FOOD008 (sol_kadhi) only. The user approved provisional recipe estimates rather than weighing cooked recipes. These estimates are neither laboratory analyses nor estimates of the contents or weight of a particular photograph. Keep the six existing INDB reference recipe records unchanged.

## Output (per 100 g edible prepared food)

| ID | Recipe variant | kcal | Protein g | Carbohydrate g | Fat g | Dietary fibre g |
|---|---|---:|---:|---:|---:|---:|
| FOOD007 | Indian mackerel, ground coconut and tamarind curry | 106.89 | 10.63 | 4.22 | 5.61 | 1.49 |
| FOOD008 | Dilute coconut milk and kokum syrup drink | 39.38 | 0.22 | 2.39 | 3.41 | 0.21 |

Two decimal places match the database convention; they do not imply measurement accuracy.

## FOOD007: ingredient calculation, not a matching published dish analysis

Recipe identity: [Table & Traditions, Goan Fish Curry (Xitti Kodi), 2026-06-24](https://www.tableandtraditions.com/recipes/goan-fish-curry). The source specifies 600 g firm fish, a fresh-coconut masala and tamarind or kokum, coconut oil, onions, green chilli and optional tomato. This model chooses Indian mackerel (bangda), tamarind, and the optional tomato. All ingredient gram weights other than the 600 g fish amount are standardized assumptions; the quoted fish amount is treated as **edible flesh without bones**. No rice or other side dish is included.

Assume 1,389 g total inputs and a prepared edible batch of 1,300 g (89 g water loss, 93.6% mass yield). This is an assumed reference yield, neither measured nor taken from a published yield-factor table. No nutrients are assumed lost with discarded liquid or oil; the whole paste and gravy are retained. The dried hot pepper entry is a proxy for Kashmiri chilli.

Ingredient values from Indian Food Composition Tables (IFCT) 2017 and USDA FoodData Central's SR Legacy data (cumin checked with USDA SR28). Nutrient order is kcal, protein, carbohydrate, fat, fibre, per 100 g ingredient. Each ingredient contributes its per-100-g profile times the edible input weight divided by 100.

| Ingredient | Input grams | kcal | Protein g | Carbs g | Fat g | Fibre g | Source identifier |
|---|---:|---:|---:|---:|---:|---:|---|
| Indian mackerel | 600 | 423/4.184 | 21.51 | 0* | 1.53 | 0* | IFCT P034 |
| Raw coconut meat | 100 | 354 | 3.33 | 15.23 | 33.49 | 9.0 | FDC 170169 |
| Sun-dried hot chilli | 12 | 324 | 10.58 | 69.86 | 5.81 | 28.7 | FDC 168570 |
| Coriander seed | 5 | 298 | 12.37 | 54.99 | 17.77 | 41.9 | NDB 02013; FDC 170922 |
| Cumin seed | 2 | 375 | 17.81 | 44.24 | 22.27 | 10.5 | USDA SR28 NDB 02014 |
| Ground turmeric | 3 | 312 | 9.68 | 67.14 | 3.25 | 22.7 | FDC 172231 |
| Raw garlic | 12 | 149 | 6.36 | 33.06 | 0.50 | 2.1 | FDC 169230 |
| Tamarind pulp | 12 | 239 | 2.8 | 62.5 | 0.6 | 5.1 | FDC 167763 |
| Coconut oil | 28 | 892 | 0 | 0 | 99.06 | 0 | FDC 171412 |
| Raw onion | 100 | 40 | 1.1 | 9.34 | 0.1 | 1.7 | FDC 170000 |
| Raw green hot chilli | 10 | 40 | 2 | 9.46 | 0.2 | 1.5 | FDC 170497 |
| Raw ripe tomato | 100 | 18 | 0.88 | 3.89 | 0.2 | 1.2 | FDC 170457 |
| Salt | 5 | 0 | 0 | 0 | 0 | 0 | No contribution to these five nutrients |
| Water | 400 | 0 | 0 | 0 | 0 | 0 | No contribution to these five nutrients |

*Fish carbohydrate and fibre are assumed negligible (fish entry does not supply them); this is not a measured zero from IFCT. IFCT reports energy 423 kJ per 100 g; divide by 4.184 to convert to kcal. It is a lean mackerel reference, not a representative average for every species or season.*

Unrounded batch nutrient totals: 1389.556558 kcal, 138.2039 g protein, 54.9049 g carbohydrate, 72.9874 g fat, 19.344 g fibre. Each total is divided by 13 for per-100-g values at 1,300 g yield.

### Ingredient and method sources
- Longvah, T., Ananthan, R., Bhaskarachary, K., and Venkaiah, K. (2017), Indian Food Composition Tables, ICMR-NIN, P034 Indian mackerel (Rastrelliger kanagurta), proximate table. [Official IFCT PDF](https://www.nin.res.in/ebooks/IFCT2017_16122024.pdf). Samples of this species include Goa, Chennai and Mumbai.
- [USDA FoodData Central](https://fdc.nal.usda.gov/download-datasets/), SR Legacy April 2018; ingredient identifiers in table. Each FDC record can be visited via https://fdc.nal.usda.gov/food-details/{FDC_ID}/nutrients. [USDA SR28 spice report](https://www.ars.usda.gov/ARSUserFiles/80400525/Data/SR/SR28/reports/sr28fg02.pdf), NDB 02014, verifies cumin composition.
- [FAO, Food Composition Data: calculation of composite prepared dishes](https://www.fao.org/4/y4705e/y4705e15.htm): ingredient-sum and cooking-yield method. Actual yield and suitable retention factors are needed for higher confidence.
- FSSAI's [Tadke Bina Zaika, Goan Fish Curry, p.115](https://stg-old.fssai.gov.in/upload/knowledge_hub/9582262a819e8764cdBook_Tadke_bina_Zaika_14_06_2022.pdf#page=115) independently documents the regional style but its serving mass and numerical fibre value are unspecified. Its nutrition figures were not inserted or used in this calculation.

## FOOD008: published recipe profile normalized by assumed serving mass

Use [AskNestlé, Sol Kadhi](https://www.asknestle.in/recipes/sol-kadhi), which reports one 160 mL glass: 63 kcal, 0.35 g protein, 3.83 g carbohydrate, 5.46 g fat, and 0.34 g fibre. The source recipe uses coconut milk and kokum syrup with seasonings and water, not the unsweetened dried-rind version. The publisher's serving profile is used directly rather than inventing a full nutrient profile for strained kokum extract or mixing incompatible ingredient sources.

For the Phase 1 estimate only, assume the drink density is 1.00 g/mL so that one glass weighs 160 g. Then multiply each reported nutrient by 100/160 (0.625). Unrounded outputs: 39.375 kcal, 0.21875 g protein, 2.39375 g carbohydrate, 3.4125 g fat, 0.2125 g fibre. The source serving volume is published; its mass and density are not. The published recipe ingredient amounts are not a verified final mass; do not treat their sum as a measured yield. Density, coconut milk concentration, and sweetness can materially change the result. This is a relatively dilute syrup-based reference, not a measured value for traditional Goan unsweetened Sol Kadhi, and neither IFCT nor USDA is being claimed as the direct source for this record.

FSSAI's [Healthy Recipes for Defence, Solkadhi, p.103](https://www.eatrightindia.gov.in/millets2023/assets/documents/Healthy%20Food%20for%20Defence%20-English.pdf#page=105) documents a traditional extracted-coconut-milk and dried-kokum preparation. It reports per-serving nutrition but not a serving mass or a numerical dietary fibre amount. No FSSAI figures were directly converted or inserted.

## Limitations and production follow-up

- Keep visible "Reference nutrition estimate (per 100 g); varies by recipe" wording. The SQL provenance explicitly says provisional.
- Carbohydrate from USDA is by difference and includes fibre; other sources may report different carbohydrate conventions. Do not sum fibre again or assume every existing INDB record has a harmonized carbohydrate definition.
- The curry's water level, fish type, edible yield and coconut quantity, and the drink's actual density and extraction/dilution need measured validation. Without that, neither profile should be represented as definitive.
- Check the IFCT publisher's terms/permission before publicly redistributing source data or commercializing an IFCT-derived product. Do not redistribute the complete dataset or PDF with the app. This private project reference derives two dish-level records, not an imported table.
- Existing six INDB rows have their previously documented recipe-match and cooked-yield limitations; this seed intentionally does not revise them.
- The Goan Fish Curry nutrition record will support catalogue/manual lookup; the current experimental V2 classifier does not recognize this class.
- Supabase live schema and data were confirmed only from the user's pasted SQL output and prior seed. No live database execution has occurred.

## Installation

1. Save this provenance note and the separate regional data CSV within the project, alongside (not replacing) the original INDB files. Suggested locations: Database/nutrition_phase1_regional_sources.md, Database/datasets/nutrition_phase1_regional_data.csv.
2. Save the regional seed SQL as Database/nutrition_phase1_regional_seed.sql.
3. Back up existing catalogue/nutrition data if needed; review the estimates above. Run the separate seed in the Supabase SQL Editor. It checks both target IDs and existing six rows, inserts only the two new IDs, and uses ON CONFLICT DO NOTHING. It performs no deletions, updates, schema changes, or authentication operations.
4. Verify all eight intended IDs now have nutrition. If a target already had a nutrition row, the seed preserves it; inspect the final SELECT to detect any difference. Do not assume a successful script means all sources are correct without reviewing the rows.

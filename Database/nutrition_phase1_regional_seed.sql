-- NutriGoa Phase 1: two PROVISIONAL regional recipe reference estimates.
-- Not laboratory measurements, not nutrition measured from a photograph.
-- Read nutrition_phase1_regional_sources.md before running.
-- FOOD007: mackerel/coconut/tamarind curry, modeled edible cooked yield 1300 g.
-- FOOD008: AskNestle's 160 mL coconut milk + kokum syrup recipe, assuming 160 g.
-- No schema, authentication, food catalogue, or existing nutrition changes.
BEGIN;

DO $$
BEGIN
    IF (
        SELECT COUNT(*)
        FROM public.foods
        WHERE is_active IS TRUE AND (food_id, model_label) IN (
            ('FOOD007', 'goan_fish_curry'),
            ('FOOD008', 'sol_kadhi')
        )
    ) <> 2 THEN
        RAISE EXCEPTION 'Expected active FOOD007/goan_fish_curry and FOOD008/sol_kadhi';
    END IF;

    IF (
        SELECT COUNT(*)
        FROM public.nutrition
        WHERE food_id IN ('FOOD001','FOOD002','FOOD003','FOOD004','FOOD005','FOOD006')
    ) <> 6 THEN
        RAISE EXCEPTION 'Expected six existing nutrition rows; review before inserting';
    END IF;
END $$;

INSERT INTO public.nutrition (
    food_id,
    calories_kcal_per_100g,
    protein_g_per_100g,
    carbohydrates_g_per_100g,
    fat_g_per_100g,
    fibre_g_per_100g,
    data_source,
    source_url
)
VALUES
    ('FOOD007', 106.89, 10.63, 4.22, 5.61, 1.49,
     'IFCT 2017 + USDA | mackerel coconut curry | provisional recipe estimate; assumed yield',
     'https://www.tableandtraditions.com/recipes/goan-fish-curry'),
    ('FOOD008', 39.38, 0.22, 2.39, 3.41, 0.21,
     'AskNestle | coconut milk and kokum syrup | provisional reference; density assumed',
     'https://www.asknestle.in/recipes/sol-kadhi')
ON CONFLICT (food_id) DO NOTHING
RETURNING food_id, calories_kcal_per_100g, protein_g_per_100g,
    carbohydrates_g_per_100g, fat_g_per_100g, fibre_g_per_100g, data_source;

COMMIT;

-- Read-only verification: existing and new rows.
SELECT f.food_id, f.model_label,
    n.calories_kcal_per_100g, n.protein_g_per_100g,
    n.carbohydrates_g_per_100g, n.fat_g_per_100g, n.fibre_g_per_100g,
    n.data_source
FROM public.foods AS f
LEFT JOIN public.nutrition AS n ON n.food_id = f.food_id
WHERE f.food_id IN ('FOOD001','FOOD002','FOOD003','FOOD004','FOOD005','FOOD006','FOOD007','FOOD008')
ORDER BY f.food_id;

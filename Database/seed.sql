-- NutriGoa Seed Data (Proposed 8-Dish Catalogue)
--
-- IMPORTANT (per context.md Section 7 & 11):
-- 1. Only insert verified, sourced nutrition records into public.nutrition.
-- 2. Do NOT insert illustrative/placeholder nutrition values as authoritative data.
-- 3. Confirm exact food_id, model_label, and preparation_description across
--    Database, Backend, Mobile, and ImageProcessing teams before production release.

INSERT INTO public.foods (
    food_id,
    food_name,
    model_label,
    category,
    description,
    preparation_description,
    is_active
)
VALUES
    (
        'FOOD001',
        'Poha',
        'poha',
        'Breakfast',
        'Light tempered flattened rice cooked with onions, mustard seeds, turmeric, and curry leaves.',
        'Prepared kanda poha (cooked with onions, light oil, peanuts, and spices), per 100 g edible portion.',
        TRUE
    ),
    (
        'FOOD002',
        'Upma',
        'upma',
        'Breakfast',
        'Savory roasted semolina porridge tempered with curry leaves, lentils, and vegetables.',
        'Cooked rava upma prepared with water, light tempering oil, and mixed vegetables, per 100 g.',
        TRUE
    ),
    (
        'FOOD003',
        'Idli',
        'idli',
        'Breakfast',
        'Soft steamed cakes made from a fermented rice and black gram batter.',
        'Plain steamed fermented rice-urad dal idli (without chutney or sambar), per 100 g.',
        TRUE
    ),
    (
        'FOOD004',
        'Dosa',
        'dosa',
        'Breakfast',
        'Crisp golden crepe prepared from fermented rice and lentil batter.',
        'Plain roasted sada dosa with minimal cooking oil, per 100 g.',
        TRUE
    ),
    (
        'FOOD005',
        'Rice',
        'rice',
        'Staple',
        'Plain steamed white rice, a daily foundational accompaniment across Goan and Indian meals.',
        'Cooked steamed white rice (boiled, drained, unsalted), per 100 g.',
        TRUE
    ),
    (
        'FOOD006',
        'Chapati',
        'chapati',
        'Staple',
        'Soft unleavened whole wheat flatbread cooked dry on a tawa.',
        'Whole wheat phulka/chapati cooked without added ghee, per 100 g.',
        TRUE
    ),
    (
        'FOOD007',
        'Goan Fish Curry',
        'goan_fish_curry',
        'Goan',
        'Coastal curry simmered with freshly ground coconut, Kashmiri chillies, tamarind, and local fish.',
        'Traditional Goan xitt-kodi style coconut fish curry (gravy and fish), per 100 g.',
        TRUE
    ),
    (
        'FOOD008',
        'Sol Kadhi',
        'sol_kadhi',
        'Goan',
        'Cooling blush-pink coastal digestive drink crafted from kokum extract and fresh coconut milk.',
        'Prepared kokum and coconut milk sol kadhi tempered with garlic, green chilli, and coriander, per 100 g.',
        TRUE
    )
ON CONFLICT (food_id) DO NOTHING;

-- Template for Database team (Avinash & Moreshwar):
-- Insert verified per-100g values from credible sources (e.g., IFCT / ICMR-NIN / USDA)
-- once confirmed, including data_source and source_url:
--
-- INSERT INTO public.nutrition (
--     food_id,
--     calories_kcal_per_100g,
--     protein_g_per_100g,
--     carbohydrates_g_per_100g,
--     fat_g_per_100g,
--     fibre_g_per_100g,
--     data_source,
--     source_url
-- ) VALUES (
--     'FOOD001',
--     0.00, 0.00, 0.00, 0.00, 0.00,
--     'Verified source name',
--     'https://example.org/reference'
-- );

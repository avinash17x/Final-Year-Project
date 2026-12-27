-- NutriGoa nutrition seed: six reference recipe estimates.
BEGIN;

DO $$
BEGIN
    IF (
        SELECT COUNT(*) FROM public.foods
        WHERE is_active = TRUE AND (food_id, model_label) IN (
            ('FOOD001', 'poha'),
            ('FOOD002', 'upma'),
            ('FOOD003', 'idli'),
            ('FOOD004', 'dosa'),
            ('FOOD005', 'rice'),
            ('FOOD006', 'chapati')
        )
    ) <> 6 THEN
        RAISE EXCEPTION 'Expected six active catalogue foods';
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
    ('FOOD001', 294.53, 6.09, 35.05, 14.14, 3.72, 'Anuvaad INDB 2024.11 | BFP044 Poha | reference recipe estimate', 'https://www.anuvaad.org.in/indian-nutrient-databank/'),
    ('FOOD002', 147.89, 3.30, 16.31, 7.49, 3.24, 'Anuvaad INDB 2024.11 | BFP039 Semolina upma (Suji/Rava upma) | reference recipe estimate', 'https://www.anuvaad.org.in/indian-nutrient-databank/'),
    ('FOOD003', 137.54, 4.64, 28.18, 0.33, 2.31, 'Anuvaad INDB 2024.11 | ASC144 Idli | reference recipe estimate', 'https://www.anuvaad.org.in/indian-nutrient-databank/'),
    ('FOOD004', 380.91, 10.34, 64.08, 8.43, 5.23, 'Anuvaad INDB 2024.11 | BFP148 Plain dosa | reference recipe estimate', 'https://www.anuvaad.org.in/indian-nutrient-databank/'),
    ('FOOD005', 117.19, 2.60, 25.72, 0.18, 1.25, 'Anuvaad INDB 2024.11 | ASC113 Boiled rice (Uble chawal) | reference recipe estimate', 'https://www.anuvaad.org.in/indian-nutrient-databank/'),
    ('FOOD006', 202.31, 5.88, 35.65, 3.56, 6.31, 'Anuvaad INDB 2024.11 | ASC096 Chapati/Roti | reference recipe estimate', 'https://www.anuvaad.org.in/indian-nutrient-databank/')
ON CONFLICT (food_id) DO NOTHING;

COMMIT;

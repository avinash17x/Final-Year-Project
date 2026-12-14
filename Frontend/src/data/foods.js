/**
 * Proposed initial food catalogue aligned with context.md (Section 5 & 7).
 * All nutrition values here are ILLUSTRATIVE DEMO DATA ONLY — not verified
 * authoritative nutrition records. They are visibly marked in the UI.
 */

export const FOOD_CATEGORIES = ['All', 'Breakfast', 'Staple', 'Goan'];

export const INITIAL_FOODS = [
  {
    food_id: 'FOOD001',
    food_name: 'Poha',
    model_label: 'poha',
    category: 'Breakfast',
    description: 'Light tempered flattened rice cooked with onions, mustard seeds, turmeric, and curry leaves.',
    preparation_description: 'Prepared kanda poha (cooked with onions, light oil, peanuts, and spices), per 100 g edible portion.',
    is_active: true,
    isIllustrativeDemo: true,
    accentTone: 'warm',
    nutrition: {
      calories_kcal_per_100g: 158,
      protein_g_per_100g: 3.1,
      carbohydrates_g_per_100g: 27.4,
      fat_g_per_100g: 4.1,
      fibre_g_per_100g: 1.9,
      data_source: 'Illustrative demo placeholder (pending verified DB seed)',
    },
  },
  {
    food_id: 'FOOD002',
    food_name: 'Upma',
    model_label: 'upma',
    category: 'Breakfast',
    description: 'Savory roasted semolina porridge tempered with curry leaves, lentils, and vegetables.',
    preparation_description: 'Cooked rava upma prepared with water, light tempering oil, and mixed vegetables, per 100 g.',
    is_active: true,
    isIllustrativeDemo: true,
    accentTone: 'sage',
    nutrition: {
      calories_kcal_per_100g: 132,
      protein_g_per_100g: 3.4,
      carbohydrates_g_per_100g: 21.8,
      fat_g_per_100g: 3.5,
      fibre_g_per_100g: 1.6,
      data_source: 'Illustrative demo placeholder (pending verified DB seed)',
    },
  },
  {
    food_id: 'FOOD003',
    food_name: 'Idli',
    model_label: 'idli',
    category: 'Breakfast',
    description: 'Soft steamed cakes made from a fermented rice and black gram batter.',
    preparation_description: 'Plain steamed fermented rice-urad dal idli (without chutney or sambar), per 100 g.',
    is_active: true,
    isIllustrativeDemo: true,
    accentTone: 'cream',
    nutrition: {
      calories_kcal_per_100g: 128,
      protein_g_per_100g: 4.2,
      carbohydrates_g_per_100g: 25.6,
      fat_g_per_100g: 0.8,
      fibre_g_per_100g: 1.4,
      data_source: 'Illustrative demo placeholder (pending verified DB seed)',
    },
  },
  {
    food_id: 'FOOD004',
    food_name: 'Dosa',
    model_label: 'dosa',
    category: 'Breakfast',
    description: 'Crisp golden crepe prepared from fermented rice and lentil batter.',
    preparation_description: 'Plain roasted sada dosa with minimal cooking oil, per 100 g.',
    is_active: true,
    isIllustrativeDemo: true,
    accentTone: 'warm',
    nutrition: {
      calories_kcal_per_100g: 168,
      protein_g_per_100g: 4.5,
      carbohydrates_g_per_100g: 29.0,
      fat_g_per_100g: 3.9,
      fibre_g_per_100g: 1.5,
      data_source: 'Illustrative demo placeholder (pending verified DB seed)',
    },
  },
  {
    food_id: 'FOOD005',
    food_name: 'Rice',
    model_label: 'rice',
    category: 'Staple',
    description: 'Plain steamed white rice, a daily foundational accompaniment across Goan and Indian meals.',
    preparation_description: 'Cooked steamed white rice (boiled, drained, unsalted), per 100 g.',
    is_active: true,
    isIllustrativeDemo: true,
    accentTone: 'cream',
    nutrition: {
      calories_kcal_per_100g: 130,
      protein_g_per_100g: 2.7,
      carbohydrates_g_per_100g: 28.2,
      fat_g_per_100g: 0.3,
      fibre_g_per_100g: 0.4,
      data_source: 'Illustrative demo placeholder (pending verified DB seed)',
    },
  },
  {
    food_id: 'FOOD006',
    food_name: 'Chapati',
    model_label: 'chapati',
    category: 'Staple',
    description: 'Soft unleavened whole wheat flatbread cooked dry on a tawa.',
    preparation_description: 'Whole wheat phulka/chapati cooked without added ghee, per 100 g.',
    is_active: true,
    isIllustrativeDemo: true,
    accentTone: 'warm',
    nutrition: {
      calories_kcal_per_100g: 245,
      protein_g_per_100g: 7.9,
      carbohydrates_g_per_100g: 45.8,
      fat_g_per_100g: 2.8,
      fibre_g_per_100g: 5.2,
      data_source: 'Illustrative demo placeholder (pending verified DB seed)',
    },
  },
  {
    food_id: 'FOOD007',
    food_name: 'Goan Fish Curry',
    model_label: 'goan_fish_curry',
    category: 'Goan',
    description: 'Coastal curry simmered with freshly ground coconut, Kashmiri chillies, tamarind, and local fish.',
    preparation_description: 'Traditional Goan xitt-kodi style coconut fish curry (gravy and fish), per 100 g.',
    is_active: true,
    isIllustrativeDemo: true,
    accentTone: 'coral',
    nutrition: {
      calories_kcal_per_100g: 146,
      protein_g_per_100g: 11.2,
      carbohydrates_g_per_100g: 4.8,
      fat_g_per_100g: 9.1,
      fibre_g_per_100g: 1.3,
      data_source: 'Illustrative demo placeholder (pending verified DB seed)',
    },
  },
  {
    food_id: 'FOOD008',
    food_name: 'Sol Kadhi',
    model_label: 'sol_kadhi',
    category: 'Goan',
    description: 'Cooling blush-pink coastal digestive drink crafted from kokum extract and fresh coconut milk.',
    preparation_description: 'Prepared kokum and coconut milk sol kadhi tempered with garlic, green chilli, and coriander, per 100 g.',
    is_active: true,
    isIllustrativeDemo: true,
    accentTone: 'coral',
    nutrition: {
      calories_kcal_per_100g: 72,
      protein_g_per_100g: 1.1,
      carbohydrates_g_per_100g: 3.4,
      fat_g_per_100g: 6.2,
      fibre_g_per_100g: 0.7,
      data_source: 'Illustrative demo placeholder (pending verified DB seed)',
    },
  },
];

export function findFoodById(foodId) {
  return INITIAL_FOODS.find((item) => item.food_id === foodId) || null;
}

export function findFoodByLabel(modelLabel) {
  return INITIAL_FOODS.find((item) => item.model_label === modelLabel) || null;
}

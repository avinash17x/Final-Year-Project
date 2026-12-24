export const DEFAULT_PORTION_GRAMS = 100;
export const MAX_PORTION_GRAMS = 5000;

export const PORTION_PRESETS = [50, 100, 150, 200];

export function parseNutrient(value) {
  if (
    typeof value !== 'number' &&
    typeof value !== 'string'
  ) {
    return null;
  }

  if (typeof value === 'string' && !value.trim()) {
    return null;
  }

  const numeric = Number(value);

  return Number.isFinite(numeric) && numeric >= 0
    ? numeric
    : null;
}

export function parsePortion(value) {
  if (
    typeof value !== 'number' &&
    typeof value !== 'string'
  ) {
    return null;
  }

  const text = String(value).trim();

  if (!/^\d+(\.\d+)?$/.test(text)) {
    return null;
  }

  const grams = Number(text);

  if (
    !Number.isFinite(grams) ||
    grams <= 0 ||
    grams > MAX_PORTION_GRAMS
  ) {
    return null;
  }

  return grams;
}

export function scaleNutrient(value, portionGrams) {
  const nutrient = parseNutrient(value);
  const grams = parsePortion(portionGrams);

  if (nutrient === null || grams === null) {
    return null;
  }

  return (nutrient * grams) / 100;
}

export function calculatePortionNutrition(
  nutrition,
  portionGrams
) {
  if (!nutrition || parsePortion(portionGrams) === null) {
    return null;
  }

  return {
    portion_grams: parsePortion(portionGrams),

    calories_kcal: scaleNutrient(
      nutrition.calories_kcal_per_100g,
      portionGrams
    ),

    protein_g: scaleNutrient(
      nutrition.protein_g_per_100g,
      portionGrams
    ),

    carbohydrates_g: scaleNutrient(
      nutrition.carbohydrates_g_per_100g,
      portionGrams
    ),

    fat_g: scaleNutrient(
      nutrition.fat_g_per_100g,
      portionGrams
    ),

    fibre_g: scaleNutrient(
      nutrition.fibre_g_per_100g,
      portionGrams
    ),
  };
}

export function formatNutrient(value, decimals = 1) {
  const numeric = parseNutrient(value);

  return numeric === null
    ? 'N/A'
    : numeric.toFixed(decimals);
}

export function formatCaloriesPer100g(nutrition) {
  const calories = parseNutrient(
    nutrition?.calories_kcal_per_100g
  );

  return calories === null
    ? 'Nutrition unavailable'
    : `~${Math.round(calories)} kcal / 100 g`;
}

export function getNutrientPercentage(value, maxRef) {
  const numeric = parseNutrient(value);

  if (
    numeric === null ||
    !Number.isFinite(maxRef) ||
    maxRef <= 0
  ) {
    return 0;
  }

  return Math.min(
    100,
    Math.max(0, (numeric / maxRef) * 100)
  );
}
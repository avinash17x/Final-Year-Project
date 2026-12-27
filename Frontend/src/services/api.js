
import AsyncStorage from '@react-native-async-storage/async-storage';
import { INITIAL_FOODS, findFoodById } from '../data/foods';

// ========================================
// CONFIGURATION
// ========================================

const SETTINGS_KEY = '@nutrigoa/api_settings';

export const DEFAULT_API_BASE_URL = 'http://192.168.31.47:8000';

export const REQUEST_TIMEOUT_MS = 12000;
export const RECOGNITION_TIMEOUT_MS = 30000;
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

// Retained for compatibility.
// Live recognition uses the backend low_confidence flag.
export const CONFIDENCE_THRESHOLD = 0.65;

export const ALLOWED_MIME_TYPES = [
  'image/jpeg',
  'image/jpg',
  'image/png',
  'image/webp',
];

const NUTRIENT_FIELDS = [
  'calories_kcal_per_100g',
  'protein_g_per_100g',
  'carbohydrates_g_per_100g',
  'fat_g_per_100g',
  'fibre_g_per_100g',
];

// ========================================
// GENERAL HELPERS
// ========================================

function normalizeApiUrl(baseUrl) {
  const clean =
    typeof baseUrl === 'string'
      ? baseUrl.trim().replace(/\/+$/, '')
      : '';

  return clean || DEFAULT_API_BASE_URL;
}

function isObject(value) {
  return (
    value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value)
  );
}

function isNonEmptyString(value) {
  return typeof value === 'string' && value.trim().length > 0;
}

function createRequestError(name, message) {
  const error = new Error(message);
  error.name = name;
  return error;
}

function extractErrorMessage(payload, fallback) {
  if (isNonEmptyString(payload?.detail)) {
    return payload.detail;
  }

  if (Array.isArray(payload?.detail)) {
    const messages = payload.detail
      .map((item) => item?.msg)
      .filter(isNonEmptyString);

    if (messages.length > 0) {
      return messages.join('. ');
    }
  }

  return fallback;
}

// ========================================
// API SETTINGS
// ========================================

export async function loadApiSettings() {
  try {
    const raw = await AsyncStorage.getItem(SETTINGS_KEY);

    if (!raw) {
      return {
        useDemoMode: true,
        baseUrl: DEFAULT_API_BASE_URL,
      };
    }

    const parsed = JSON.parse(raw);

    return {
      useDemoMode:
        typeof parsed?.useDemoMode === 'boolean'
          ? parsed.useDemoMode
          : true,

      baseUrl: normalizeApiUrl(parsed?.baseUrl),
    };
  } catch {
    return {
      useDemoMode: true,
      baseUrl: DEFAULT_API_BASE_URL,
    };
  }
}

export async function saveApiSettings(settings) {
  const clean = {
    useDemoMode: Boolean(settings.useDemoMode),
    baseUrl: normalizeApiUrl(settings.baseUrl),
  };

  await AsyncStorage.setItem(
    SETTINGS_KEY,
    JSON.stringify(clean)
  ).catch(() => { });

  return clean;
}

// ========================================
// IMAGE VALIDATION
// ========================================

function resolveImageMimeType(asset) {
  if (isNonEmptyString(asset?.mimeType)) {
    return asset.mimeType
      .toLowerCase()
      .split(';')[0]
      .trim();
  }

  const filename = String(
    asset?.fileName || asset?.uri || ''
  )
    .split('?')[0]
    .split('#')[0]
    .toLowerCase();

  if (filename.endsWith('.png')) {
    return 'image/png';
  }

  if (filename.endsWith('.webp')) {
    return 'image/webp';
  }

  if (
    filename.endsWith('.jpg') ||
    filename.endsWith('.jpeg')
  ) {
    return 'image/jpeg';
  }

  if (
    filename.endsWith('.heic') ||
    filename.endsWith('.heif') ||
    filename.endsWith('.gif') ||
    filename.endsWith('.bmp') ||
    filename.endsWith('.avif')
  ) {
    return 'unsupported';
  }

  // Some Android image pickers omit MIME metadata.
  // The backend still validates the binary signature.
  return 'image/jpeg';
}

function resolveImageFilename(asset, mimeType) {
  if (isNonEmptyString(asset.fileName)) {
    return asset.fileName;
  }

  const extensions = {
    'image/jpeg': 'jpg',
    'image/jpg': 'jpg',
    'image/png': 'png',
    'image/webp': 'webp',
  };

  const extension = extensions[mimeType] || 'jpg';

  return `dish_${Date.now()}.${extension}`;
}

export function validateSelectedImage(asset) {
  if (!asset || !isNonEmptyString(asset.uri)) {
    return {
      valid: false,
      message: 'No image URI was returned by the picker.',
    };
  }

  const mimeType = resolveImageMimeType(asset);

  if (!ALLOWED_MIME_TYPES.includes(mimeType)) {
    return {
      valid: false,
      message:
        'Unsupported image format. Please choose a JPEG, PNG, or WebP photo.',
    };
  }

  if (typeof asset.fileSize === 'number') {
    if (asset.fileSize <= 0) {
      return {
        valid: false,
        message: 'The selected image is empty.',
      };
    }

    if (asset.fileSize > MAX_IMAGE_BYTES) {
      return {
        valid: false,
        message:
          'Image exceeds 10 MB. Please choose a smaller photo.',
      };
    }
  }

  return {
    valid: true,
    mimeType,
  };
}

// ========================================
// REQUEST HANDLING
// ========================================

async function fetchWithTimeout(
  url,
  options = {},
  timeoutMs = REQUEST_TIMEOUT_MS,
  externalSignal,
  readJson = true
) {
  const controller = new AbortController();

  let abortReason = null;

  const onExternalAbort = () => {
    if (!abortReason) {
      abortReason = 'cancelled';
      controller.abort();
    }
  };

  if (externalSignal?.aborted) {
    throw createRequestError(
      'AbortError',
      'Request cancelled.'
    );
  }

  externalSignal?.addEventListener(
    'abort',
    onExternalAbort,
    { once: true }
  );

  const timer = setTimeout(() => {
    if (!abortReason) {
      abortReason = 'timeout';
      controller.abort();
    }
  }, timeoutMs);

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
    });

    let payload = null;

    if (readJson) {
      const raw = await response.text();

      try {
        payload = JSON.parse(raw);
      } catch {
        payload = null;
      }
    }

    if (abortReason) {
      throw createRequestError(
        abortReason === 'timeout'
          ? 'TimeoutError'
          : 'AbortError',
        'Request interrupted.'
      );
    }

    return {
      response,
      payload,
    };
  } catch (error) {
    if (abortReason === 'timeout') {
      throw createRequestError(
        'TimeoutError',
        'The server request timed out.'
      );
    }

    if (abortReason === 'cancelled') {
      throw createRequestError(
        'AbortError',
        'Request cancelled.'
      );
    }

    throw error;
  } finally {
    clearTimeout(timer);

    externalSignal?.removeEventListener?.(
      'abort',
      onExternalAbort
    );
  }
}

// ========================================
// RESPONSE VALIDATION
// ========================================

function isValidNutrition(nutrition) {
  if (!isObject(nutrition)) {
    return false;
  }

  if (nutrition.isIllustrativeDemo) {
    return false;
  }

  return NUTRIENT_FIELDS.every((field) => {
    const value = nutrition[field];

    return (
      typeof value === 'number' &&
      Number.isFinite(value) &&
      value >= 0
    );
  });
}

function isValidFood(food) {
  return (
    isObject(food) &&
    isNonEmptyString(food.food_id) &&
    isNonEmptyString(food.food_name) &&
    isNonEmptyString(food.model_label) &&
    isNonEmptyString(food.category)
  );
}

function isValidConfidence(confidence) {
  return (
    typeof confidence === 'number' &&
    Number.isFinite(confidence) &&
    confidence >= 0 &&
    confidence <= 1
  );
}

function normalizeLiveFood(food, nutrition) {
  return {
    food_id: food.food_id,
    food_name: food.food_name,
    model_label: food.model_label,
    category: food.category,

    description:
      typeof food.description === 'string'
        ? food.description
        : null,

    preparation_description:
      typeof food.preparation_description === 'string'
        ? food.preparation_description
        : null,

    is_active: food.is_active !== false,
    isIllustrativeDemo: false,
    nutrition,
  };
}

function createAnalysisOutcome(
  status,
  {
    isDemo = false,
    food = null,
    confidence = null,
    nutrition = null,
    message = null,
  } = {}
) {
  return {
    status,
    isDemo,
    food,
    confidence,
    nutrition,
    message,
  };
}

// ========================================
// BACKEND HEALTH CHECK
// ========================================

export async function checkBackendHealth(baseUrl) {
  const cleanBase = normalizeApiUrl(baseUrl);

  try {
    const { response } = await fetchWithTimeout(
      `${cleanBase}/`,
      { method: 'GET' },
      5000,
      undefined,
      false
    );

    if (!response.ok) {
      return {
        ok: false,
        message: `Server responded with HTTP ${response.status}.`,
      };
    }

    return {
      ok: true,
      message: 'Connected to NutriGoa API.',
    };
  } catch (error) {
    return {
      ok: false,
      message:
        error?.name === 'TimeoutError'
          ? 'Health check timed out. Check LAN IP and server status.'
          : 'Could not reach backend server. Ensure FastAPI is running on your LAN.',
    };
  }
}

// ========================================
// FOOD CATALOGUE
// ========================================

export async function getSupportedFoods({
  useDemoMode,
  baseUrl,
}) {
  if (useDemoMode) {
    return {
      foods: INITIAL_FOODS.filter(
        (food) => food.is_active !== false
      ),
      isDemo: true,
      error: null,
    };
  }

  const cleanBase = normalizeApiUrl(baseUrl);

  const failure = (message) => ({
    foods: [],
    isDemo: false,
    error: message,
  });

  try {
    const { response, payload } =
      await fetchWithTimeout(
        `${cleanBase}/api/foods`,
        {
          method: 'GET',
          headers: {
            Accept: 'application/json',
          },
        }
      );

    if (!response.ok) {
      return failure(
        `Could not load catalogue (HTTP ${response.status}).`
      );
    }

    const list = Array.isArray(payload)
      ? payload
      : payload?.foods;

    if (!Array.isArray(list)) {
      return failure(
        'Received an unexpected catalogue format from the server.'
      );
    }

    const foods = [];
    const seenIds = new Set();

    for (const item of list) {
      if (!isValidFood(item)) {
        return failure(
          'The server returned an invalid food record.'
        );
      }

      if (item.isIllustrativeDemo) {
        return failure(
          'Illustrative demo records cannot be used in Live Mode.'
        );
      }

      if (item.is_active === false) {
        continue;
      }

      if (seenIds.has(item.food_id)) {
        return failure(
          'The server returned duplicate food records.'
        );
      }

      if (
        item.nutrition !== null &&
        !isValidNutrition(item.nutrition)
      ) {
        return failure(
          `Invalid nutrition data received for ${item.food_name}.`
        );
      }

      seenIds.add(item.food_id);

      foods.push(
        normalizeLiveFood(item, item.nutrition)
      );
    }

    return {
      foods,
      isDemo: false,
      error: null,
    };
  } catch (error) {
    return failure(
      error?.name === 'TimeoutError'
        ? 'Catalogue request timed out. Please try again.'
        : 'Unable to reach the NutriGoa API. Check your network or switch to Demo Mode in Profile.'
    );
  }
}

// ========================================
// DEMO MODE
// ========================================

function waitForDemoPreview(signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(
        createRequestError(
          'AbortError',
          'Demo preview cancelled.'
        )
      );
      return;
    }

    const onAbort = () => {
      clearTimeout(timer);

      signal?.removeEventListener?.(
        'abort',
        onAbort
      );

      reject(
        createRequestError(
          'AbortError',
          'Demo preview cancelled.'
        )
      );
    };

    const timer = setTimeout(() => {
      signal?.removeEventListener?.(
        'abort',
        onAbort
      );

      resolve();
    }, 1200);

    signal?.addEventListener(
      'abort',
      onAbort,
      { once: true }
    );
  });
}

async function analyzeDemoImage({
  demoScenario,
  demoFoodId,
  signal,
}) {
  await waitForDemoPreview(signal);

  if (signal?.aborted) {
    return createAnalysisOutcome('cancelled', {
      isDemo: true,
    });
  }

  const activeFoods = INITIAL_FOODS.filter(
    (food) => food.is_active !== false
  );

  if (demoScenario === 'unknown') {
    return createAnalysisOutcome('unsupported', {
      isDemo: true,
      message:
        `Demo Preview: Simulating an unsupported dish outside the current ${activeFoods.length}-food catalogue.`,
    });
  }

  const requestedFood = findFoodById(demoFoodId);

  const sampleFood =
    requestedFood?.is_active !== false && requestedFood
      ? requestedFood
      : activeFoods[0];

  if (!sampleFood) {
    return createAnalysisOutcome('error', {
      isDemo: true,
      message: 'No demo food records are available.',
    });
  }

  const demoFood = {
    ...sampleFood,
    isIllustrativeDemo: true,
  };

  if (demoScenario === 'low_confidence') {
    return createAnalysisOutcome('low_confidence', {
      isDemo: true,

      food: {
        ...demoFood,
        nutrition: null,
      },

      confidence: null,
      nutrition: null,

      message:
        'Demo Preview: Simulating an uncertain prediction. Try retaking the photo or browse Supported Foods.',
    });
  }

  return createAnalysisOutcome(
    demoFood.nutrition
      ? 'recognized'
      : 'missing_nutrition',
    {
      isDemo: true,
      food: demoFood,
      confidence: null,
      nutrition: demoFood.nutrition || null,
    }
  );
}

// ========================================
// RECOGNITION ERROR HANDLING
// ========================================

function handleRecognitionHttpError(
  statusCode,
  payload
) {
  const detail =
    typeof payload?.detail === 'string'
      ? payload.detail
      : '';

  if ([400, 413, 415].includes(statusCode)) {
    return createAnalysisOutcome('invalid_image', {
      message: extractErrorMessage(
        payload,
        'The server rejected the selected image.'
      ),
    });
  }

  if (statusCode === 422) {
    const isUnsupported =
      detail ===
      'This dish could not be matched to a supported NutriGoa food.';

    return createAnalysisOutcome(
      isUnsupported ? 'unsupported' : 'invalid_image',
      {
        message: extractErrorMessage(
          payload,
          'The uploaded image could not be processed.'
        ),
      }
    );
  }

  if (
    statusCode === 404 &&
    detail.includes(
      'is not in the active supported food catalogue'
    )
  ) {
    return createAnalysisOutcome('unsupported', {
      message: detail,
    });
  }

  if (statusCode === 502) {
    return createAnalysisOutcome('error', {
      message:
        'The image recognition service could not process this photo. Please try again.',
    });
  }

  if (statusCode === 503) {
    return createAnalysisOutcome('error', {
      message:
        'The image recognition model is currently unavailable or not connected.',
    });
  }

  if (statusCode === 404) {
    return createAnalysisOutcome('error', {
      message:
        'The recognition API endpoint was not found. Check the backend URL and server version.',
    });
  }

  if (statusCode >= 500) {
    return createAnalysisOutcome('error', {
      message:
        `The NutriGoa server encountered an error (HTTP ${statusCode}). Please try again.`,
    });
  }

  return createAnalysisOutcome('error', {
    message: extractErrorMessage(
      payload,
      `Server returned an error (HTTP ${statusCode}).`
    ),
  });
}

// ========================================
// LIVE RECOGNITION RESPONSE
// ========================================

function processRecognitionResponse(payload) {
  const modelLabel =
    typeof payload?.model_label === 'string'
      ? payload.model_label.trim().toLowerCase()
      : typeof payload?.label === 'string'
        ? payload.label.trim().toLowerCase()
        : '';

  // Reject unsupported predictions before handling food or nutrition.
  if (
    payload?.decision === 'unsupported_food' ||
    ['other_food', 'unsupported_food', 'unsupported', 'unknown', 'non_food'].includes(modelLabel)
  ) {
    return createAnalysisOutcome('unsupported', {
      message: 'This dish could not be matched to a supported NutriGoa food.',
    });
  }

  // Preserve compatibility with older V1 responses.
  if (
    payload?.decision !== undefined &&
    !['candidate', 'low_confidence'].includes(payload.decision)
  ) {
    return createAnalysisOutcome('error', {
      message: 'Received an invalid recognition decision from the server.',
    });
  }

  if (
    !isValidFood(payload) ||
    !isValidConfidence(payload.confidence) ||
    typeof payload.low_confidence !== 'boolean' ||
    payload.isIllustrativeDemo ||
    payload.is_active === false
  ) {
    return createAnalysisOutcome('error', {
      message:
        'Received an invalid recognition response from the server.',
    });
  }

  // Backend confidence decision is authoritative.
  // Never fetch or display nutrition for uncertain scans.
  if (payload.low_confidence || payload.decision === 'low_confidence') {
    return createAnalysisOutcome('low_confidence', {
      food: normalizeLiveFood(payload, null),
      confidence: payload.confidence,
      nutrition: null,
      message:
        'The model is uncertain about this dish. Retake a clearer photo or browse Supported Foods.',
    });
  }

  // Explicit null means the backend found no nutrition record.
  if (payload.nutrition === null) {
    return createAnalysisOutcome('missing_nutrition', {
      food: normalizeLiveFood(payload, null),
      confidence: payload.confidence,
      nutrition: null,
      message:
        'Dish was recognized, but reference nutrition data is currently unavailable.',
    });
  }

  // Undefined, malformed or invalid nutrient values
  // are response errors, not missing database records.
  if (!isValidNutrition(payload.nutrition)) {
    return createAnalysisOutcome('error', {
      message:
        'The server returned invalid nutrition information.',
    });
  }

  return createAnalysisOutcome('recognized', {
    food: normalizeLiveFood(
      payload,
      payload.nutrition
    ),

    confidence: payload.confidence,
    nutrition: payload.nutrition,
  });
}

// ========================================
// MAIN IMAGE ANALYSIS SERVICE
// ========================================

export async function analyzeFoodImage(
  asset,
  {
    useDemoMode = true,
    baseUrl = DEFAULT_API_BASE_URL,
    demoScenario = 'recognized',
    demoFoodId = 'FOOD001',
    signal,
  } = {}
) {
  const validation = validateSelectedImage(asset);

  if (!validation.valid) {
    return createAnalysisOutcome('invalid_image', {
      isDemo: useDemoMode,
      message: validation.message,
    });
  }

  if (signal?.aborted) {
    return createAnalysisOutcome('cancelled', {
      isDemo: useDemoMode,
    });
  }

  try {
    if (useDemoMode) {
      return await analyzeDemoImage({
        demoScenario,
        demoFoodId,
        signal,
      });
    }

    const cleanBase = normalizeApiUrl(baseUrl);
    const mimeType = validation.mimeType;

    const filename = resolveImageFilename(
      asset,
      mimeType
    );

    const formData = new FormData();

    formData.append('image', {
      uri: asset.uri,
      name: filename,
      type: mimeType,
    });

    const { response, payload } =
      await fetchWithTimeout(
        `${cleanBase}/api/food/recognize`,
        {
          method: 'POST',
          body: formData,

          headers: {
            Accept: 'application/json',
          },
        },
        RECOGNITION_TIMEOUT_MS,
        signal
      );

    if (signal?.aborted) {
      return createAnalysisOutcome('cancelled');
    }

    if (!response.ok) {
      return handleRecognitionHttpError(
        response.status,
        payload
      );
    }

    return processRecognitionResponse(payload);
  } catch (error) {
    if (
      signal?.aborted ||
      error?.name === 'AbortError'
    ) {
      return createAnalysisOutcome('cancelled', {
        isDemo: useDemoMode,
        message: 'Analysis cancelled.',
      });
    }

    if (error?.name === 'TimeoutError') {
      return createAnalysisOutcome('error', {
        isDemo: useDemoMode,
        message:
          'Image analysis timed out. Check your connection and try again.',
      });
    }

    return createAnalysisOutcome('error', {
      isDemo: useDemoMode,
      message: useDemoMode
        ? 'Could not prepare the demo preview.'
        : 'Could not connect to the NutriGoa API. Verify the server and network connection.',
    });
  }
}

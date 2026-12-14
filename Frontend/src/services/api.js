import AsyncStorage from '@react-native-async-storage/async-storage';
import { INITIAL_FOODS, findFoodById } from '../data/foods';

const SETTINGS_KEY = '@nutrigoa/api_settings';

export const DEFAULT_API_BASE_URL = 'http://192.168.1.100:8000';
export const REQUEST_TIMEOUT_MS = 12000;
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024; // 10 MB client sanity guard
export const CONFIDENCE_THRESHOLD = 0.65;

export const ALLOWED_MIME_TYPES = [
  'image/jpeg',
  'image/jpg',
  'image/png',
  'image/webp',
];

export async function loadApiSettings() {
  try {
    const raw = await AsyncStorage.getItem(SETTINGS_KEY);
    if (!raw) {
      return { useDemoMode: true, baseUrl: DEFAULT_API_BASE_URL };
    }
    const parsed = JSON.parse(raw);
    return {
      useDemoMode: typeof parsed.useDemoMode === 'boolean' ? parsed.useDemoMode : true,
      baseUrl: typeof parsed.baseUrl === 'string' && parsed.baseUrl.trim()
        ? parsed.baseUrl.trim().replace(/\/+$/, '')
        : DEFAULT_API_BASE_URL,
    };
  } catch {
    return { useDemoMode: true, baseUrl: DEFAULT_API_BASE_URL };
  }
}

export async function saveApiSettings(settings) {
  const clean = {
    useDemoMode: Boolean(settings.useDemoMode),
    baseUrl: (settings.baseUrl || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, ''),
  };
  await AsyncStorage.setItem(SETTINGS_KEY, JSON.stringify(clean)).catch(() => {});
  return clean;
}

/**
 * Basic client-side image validation (for UX; backend still enforces authoritative checks).
 */
export function validateSelectedImage(asset) {
  if (!asset || !asset.uri) {
    return { valid: false, message: 'No image URI was returned by the picker.' };
  }
  if (asset.mimeType && !ALLOWED_MIME_TYPES.includes(asset.mimeType.toLowerCase())) {
    return {
      valid: false,
      message: 'Unsupported image format. Please choose a JPEG, PNG, or WebP photo.',
    };
  }
  if (typeof asset.fileSize === 'number' && asset.fileSize > MAX_IMAGE_BYTES) {
    return {
      valid: false,
      message: 'Image exceeds 10 MB. Please choose a smaller photo.',
    };
  }
  return { valid: true };
}

function fetchWithTimeout(url, options = {}, timeoutMs = REQUEST_TIMEOUT_MS, externalSignal) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      clearTimeout(timer);
      controller.abort();
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  return fetch(url, { ...options, signal: controller.signal }).finally(() => {
    clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener?.('abort', onExternalAbort);
    }
  });
}

export async function checkBackendHealth(baseUrl) {
  const cleanBase = (baseUrl || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, '');
  try {
    const res = await fetchWithTimeout(`${cleanBase}/`, { method: 'GET' }, 5000);
    if (!res.ok) {
      return { ok: false, message: `Server responded with HTTP ${res.status}.` };
    }
    return { ok: true, message: 'Connected to NutriGoa API.' };
  } catch (err) {
    if (err?.name === 'AbortError') {
      return { ok: false, message: 'Health check timed out. Check LAN IP and server status.' };
    }
    return { ok: false, message: 'Could not reach backend server. Ensure FastAPI is running on your LAN.' };
  }
}

export async function getSupportedFoods({ useDemoMode, baseUrl }) {
  if (useDemoMode) {
    return {
      foods: INITIAL_FOODS.filter((f) => f.is_active),
      isDemo: true,
      error: null,
    };
  }

  const cleanBase = (baseUrl || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, '');
  try {
    const res = await fetchWithTimeout(`${cleanBase}/api/foods`, { method: 'GET' });
    if (!res.ok) {
      return {
        foods: [],
        isDemo: false,
        error: `Could not load catalogue (HTTP ${res.status}).`,
      };
    }
    const data = await res.json();
    const list = Array.isArray(data) ? data : data?.foods;
    if (!Array.isArray(list)) {
      return {
        foods: [],
        isDemo: false,
        error: 'Received an unexpected catalogue format from the server.',
      };
    }
    return {
      foods: list.filter((item) => item && item.is_active !== false),
      isDemo: false,
      error: null,
    };
  } catch (err) {
    return {
      foods: [],
      isDemo: false,
      error:
        err?.name === 'AbortError'
          ? 'Catalogue request timed out.'
          : 'Unable to reach the NutriGoa API. Check your network or switch to Demo Mode in Profile.',
    };
  }
}

/**
 * Runs either honest Demo Mode preview or live FastAPI /api/food/recognize upload.
 * Demo Mode never fabricates a real ML confidence score.
 */
export async function analyzeFoodImage(
  asset,
  {
    useDemoMode = true,
    baseUrl = DEFAULT_API_BASE_URL,
    demoScenario = 'recognized', // 'recognized' | 'low_confidence' | 'unknown'
    demoFoodId = 'FOOD001',
    signal,
  } = {}
) {
  const validation = validateSelectedImage(asset);
  if (!validation.valid) {
    return { status: 'invalid_image', message: validation.message };
  }

  if (useDemoMode) {
    await new Promise((resolve, reject) => {
      const t = setTimeout(resolve, 1200);
      if (signal) {
        signal.addEventListener(
          'abort',
          () => {
            clearTimeout(t);
            reject(Object.assign(new Error('Aborted'), { name: 'AbortError' }));
          },
          { once: true }
        );
      }
    });

    if (demoScenario === 'low_confidence') {
      const sampleFood = findFoodById(demoFoodId) || INITIAL_FOODS[0];
      return {
        status: 'low_confidence',
        isDemo: true,
        food: sampleFood,
        confidence: null, // Confidence is unavailable in demo mode
        message:
          'Demo Preview: Simulating a low-confidence prediction. Try retaking the photo in clearer lighting or browse Supported Foods.',
      };
    }

    if (demoScenario === 'unknown') {
      return {
        status: 'unsupported',
        isDemo: true,
        food: null,
        confidence: null,
        message:
          'Demo Preview: Simulating an unsupported dish outside the current 8-food NutriGoa catalogue.',
      };
    }

    const demoFood = findFoodById(demoFoodId) || INITIAL_FOODS[0];
    return {
      status: 'recognized',
      isDemo: true,
      food: demoFood,
      confidence: null, // Honest: no fabricated confidence in demo mode
      nutrition: demoFood.nutrition,
    };
  }

  const cleanBase = (baseUrl || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, '');
  const formData = new FormData();
  const filename = asset.fileName || `dish_${Date.now()}.jpg`;
  const mimeType = asset.mimeType || 'image/jpeg';

  formData.append('image', {
    uri: asset.uri,
    name: filename,
    type: mimeType,
  });

  try {
    const res = await fetchWithTimeout(
      `${cleanBase}/api/food/recognize`,
      {
        method: 'POST',
        body: formData,
        headers: {
          Accept: 'application/json',
        },
      },
      REQUEST_TIMEOUT_MS,
      signal
    );

    let payload = null;
    try {
      payload = await res.json();
    } catch {
      payload = null;
    }

    if (!res.ok) {
      if (res.status === 422 || res.status === 404) {
        return {
          status: 'unsupported',
          isDemo: false,
          message:
            payload?.detail ||
            'This dish could not be matched to a supported NutriGoa food.',
        };
      }
      return {
        status: 'error',
        isDemo: false,
        message:
          payload?.detail || `Server returned an error (HTTP ${res.status}).`,
      };
    }

    if (!payload || !payload.food_id || !payload.food_name) {
      return {
        status: 'error',
        isDemo: false,
        message: 'Malformed recognition response from server.',
      };
    }

    const numericConfidence =
      typeof payload.confidence === 'number' &&
      payload.confidence >= 0 &&
      payload.confidence <= 1
        ? payload.confidence
        : null;

    if (numericConfidence !== null && numericConfidence < CONFIDENCE_THRESHOLD) {
      return {
        status: 'low_confidence',
        isDemo: false,
        food: {
          food_id: payload.food_id,
          food_name: payload.food_name,
          model_label: payload.model_label,
          category: payload.category || 'Supported',
          preparation_description: payload.preparation_description,
          isIllustrativeDemo: false,
        },
        confidence: numericConfidence,
        nutrition: payload.nutrition || null,
        message:
          'Model confidence is below the reliable threshold. Please confirm the dish or retake a clearer photo.',
      };
    }

    let nutrition = payload.nutrition || null;
    if (!nutrition) {
      // Fallback: query /api/foods/{food_id}/nutrition if not embedded
      try {
        const nRes = await fetchWithTimeout(
          `${cleanBase}/api/foods/${encodeURIComponent(payload.food_id)}/nutrition`,
          { method: 'GET' },
          8000,
          signal
        );
        if (nRes.ok) {
          nutrition = await nRes.json();
        }
      } catch {
        nutrition = null;
      }
    }

    return {
      status: nutrition ? 'recognized' : 'missing_nutrition',
      isDemo: false,
      food: {
        food_id: payload.food_id,
        food_name: payload.food_name,
        model_label: payload.model_label,
        category: payload.category || 'Supported',
        description: payload.description,
        preparation_description: payload.preparation_description,
        isIllustrativeDemo: false,
      },
      confidence: numericConfidence,
      nutrition,
      message: nutrition
        ? null
        : 'Dish was recognized, but verified per-100g nutrition data is currently missing in the database.',
    };
  } catch (err) {
    if (err?.name === 'AbortError') {
      return {
        status: 'cancelled',
        isDemo: false,
        message: 'Analysis was cancelled or timed out.',
      };
    }
    return {
      status: 'error',
      isDemo: false,
      message: 'Network error while uploading image. Verify server availability or use Demo Mode.',
    };
  }
}

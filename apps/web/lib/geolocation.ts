const DEFAULT_LAT = 25.03;
const DEFAULT_LNG = 121.56;
const STORAGE_KEY = "openvibe:device-location";

export type GeoCoordinates = {
  latitude: number;
  longitude: number;
};

type StoredGeoCoordinates = GeoCoordinates & {
  savedAt: number;
};

/**
 * Read previously saved device coordinates from local storage.
 *
 * Returns null when running on the server or when no cached value exists.
 */
export function readCachedCoordinates(): GeoCoordinates | null {
  if (typeof window === "undefined") {
    return null;
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return null;
    }

    const parsed = JSON.parse(raw) as StoredGeoCoordinates;
    if (
      typeof parsed.latitude !== "number" ||
      typeof parsed.longitude !== "number" ||
      !Number.isFinite(parsed.latitude) ||
      !Number.isFinite(parsed.longitude)
    ) {
      return null;
    }

    return { latitude: parsed.latitude, longitude: parsed.longitude };
  } catch {
    return null;
  }
}

/**
 * Persist device coordinates for reuse across page visits.
 */
export function saveCachedCoordinates(coordinates: GeoCoordinates): void {
  if (typeof window === "undefined") {
    return;
  }

  const payload: StoredGeoCoordinates = {
    latitude: coordinates.latitude,
    longitude: coordinates.longitude,
    savedAt: Date.now()
  };

  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
}

/**
 * Resolve current device coordinates via browser Geolocation API.
 *
 * Falls back to Taipei defaults when permission is denied or API is unavailable.
 */
export function getCurrentCoordinates(): Promise<GeoCoordinates> {
  return new Promise((resolve) => {
    if (!("geolocation" in navigator)) {
      resolve({ latitude: DEFAULT_LAT, longitude: DEFAULT_LNG });
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position: GeolocationPosition) => {
        resolve({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude
        });
      },
      () => {
        resolve({ latitude: DEFAULT_LAT, longitude: DEFAULT_LNG });
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 0 }
    );
  });
}

/**
 * Return cached coordinates when available; otherwise fetch once and cache.
 */
export async function getOrFetchCoordinates(): Promise<GeoCoordinates> {
  const cached = readCachedCoordinates();
  if (cached) {
    return cached;
  }

  const coordinates = await getCurrentCoordinates();
  saveCachedCoordinates(coordinates);
  return coordinates;
}

/**
 * Force a fresh geolocation lookup and refresh the cached value.
 */
export async function refreshCoordinates(): Promise<GeoCoordinates> {
  const coordinates = await getCurrentCoordinates();
  saveCachedCoordinates(coordinates);
  return coordinates;
}

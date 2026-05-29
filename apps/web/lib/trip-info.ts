import type { Poi } from "../types/poi";

const EARTH_RADIUS_KM = 6371;

export type TripInfo = {
  distanceKm: number;
  walkingMinutes: number;
  drivingMinutes: number;
  distanceSource: "google" | "straight_line";
  distanceLabel: string;
  walkingLabel: string;
  drivingLabel: string;
};

/**
 * Great-circle distance between two coordinates in kilometers.
 */
export function haversineDistanceKm(
  lat1: number,
  lng1: number,
  lat2: number,
  lng2: number
): number {
  const toRad = (deg: number): number => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return EARTH_RADIUS_KM * c;
}

function estimateWalkingMinutes(distanceKm: number): number {
  return Math.max(1, Math.round((distanceKm / 5) * 60));
}

function estimateDrivingMinutes(distanceKm: number): number {
  return Math.max(1, Math.round((distanceKm / 25) * 60));
}

/**
 * Resolve trip metrics from API fields or user/POI coordinates.
 */
export function resolveTripInfo(
  poi: Poi,
  userLatitude?: number,
  userLongitude?: number
): TripInfo | null {
  if (typeof poi.distance_km === "number") {
    const distanceKm = poi.distance_km;
    const walkingMinutes =
      poi.walking_time_minutes ?? estimateWalkingMinutes(distanceKm);
    const drivingMinutes =
      poi.driving_time_minutes ?? estimateDrivingMinutes(distanceKm);
    const distanceSource = poi.distance_source ?? "straight_line";
    return {
      distanceKm,
      walkingMinutes,
      drivingMinutes,
      distanceSource,
      distanceLabel: poi.distance_text?.trim() || formatDistance(distanceKm),
      walkingLabel:
        poi.walking_duration_text?.trim() || `步行約 ${walkingMinutes} 分`,
      drivingLabel:
        poi.driving_duration_text?.trim() || `開車約 ${drivingMinutes} 分`
    };
  }

  if (
    typeof userLatitude !== "number" ||
    typeof userLongitude !== "number" ||
    typeof poi.latitude !== "number" ||
    typeof poi.longitude !== "number"
  ) {
    return null;
  }

  const distanceKm = haversineDistanceKm(
    userLatitude,
    userLongitude,
    poi.latitude,
    poi.longitude
  );
  const roundedKm = Math.round(distanceKm * 100) / 100;
  return {
    distanceKm: roundedKm,
    walkingMinutes: estimateWalkingMinutes(roundedKm),
    drivingMinutes: estimateDrivingMinutes(roundedKm),
    distanceSource: "straight_line",
    distanceLabel: formatDistance(roundedKm),
    walkingLabel: `步行約 ${estimateWalkingMinutes(roundedKm)} 分`,
    drivingLabel: `開車約 ${estimateDrivingMinutes(roundedKm)} 分`
  };
}

/**
 * Footnote explaining how trip metrics were calculated.
 */
export function tripInfoDisclaimer(source: TripInfo["distanceSource"]): string {
  if (source === "google") {
    return "路程資訊由 Google Maps 路網計算，實際時間可能因交通狀況而變動。";
  }
  return "以上為直線距離預估，實際路程可能因路況與路線而有所不同。";
}

/**
 * Format distance for display in Traditional Chinese.
 */
export function formatDistance(distanceKm: number): string {
  if (distanceKm < 1) {
    return `約 ${Math.round(distanceKm * 1000)} 公尺`;
  }
  return `約 ${distanceKm.toFixed(1)} km`;
}

/**
 * Human-readable proximity label from straight-line distance.
 */
export function proximityLabel(distanceKm: number): string {
  if (distanceKm <= 2) {
    return "步行可達";
  }
  if (distanceKm <= 5) {
    return "附近推薦";
  }
  if (distanceKm <= 12) {
    return "稍遠但值得";
  }
  return "城市推薦";
}

/**
 * Build a Google Maps directions URL when origin and destination exist.
 */
export function buildDirectionsUrl(
  userLatitude: number,
  userLongitude: number,
  poi: Poi
): string | null {
  if (typeof poi.latitude !== "number" || typeof poi.longitude !== "number") {
    return null;
  }
  const origin = `${userLatitude},${userLongitude}`;
  const destination = `${poi.latitude},${poi.longitude}`;
  const params = new URLSearchParams({
    api: "1",
    origin,
    destination,
    travelmode: "walking"
  });
  return `https://www.google.com/maps/dir/?${params.toString()}`;
}

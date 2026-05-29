export type PoiCategory = "EATS" | "ENTERTAINMENT";

export interface Poi {
  id?: string;
  name: string;
  type: PoiCategory;
  confidence_score: number;
  reason: string;
  latitude?: number;
  longitude?: number;
  /** Straight-line distance from user location in km. */
  distance_km?: number;
  /** Estimated walking time (straight-line based). */
  walking_time_minutes?: number;
  /** Estimated urban driving time (straight-line based). */
  driving_time_minutes?: number;
  /** google = Google Distance Matrix; straight_line = Haversine fallback. */
  distance_source?: "google" | "straight_line";
  distance_text?: string;
  walking_duration_text?: string;
  driving_duration_text?: string;
}

export interface RecommendApiResponse {
  recommendations: Poi[];
  cached: boolean;
  execution_time_ms: number;
}

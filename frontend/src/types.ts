/**
 * The backend serializers must match these shapes.
*/

export type RiskLevel = "LOW" | "MODERATE" | "HIGH" | "SEVERE" | "NO_TRAVEL";
export type CheckpointInterval = 10 | 25 | 50;
export type WeatherCondition = "wind" | "rain" | "snow";

/** [longitude, latitude] */
export type LngLat = [number, number];

export interface Place {
  label: string;
  lat: number;
  lng: number;
}

// POST /api/plan types

export interface PlanRequest {
  origin: Place;
  destination: Place;
  departure: string; // ISO 8601 with timezone offset
  weight_lb: number;
  interval_mi: CheckpointInterval;
}

export interface CheckpointWeather {
  wind_mph: number;
  gust_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
}

export interface Checkpoint {
  index: number;
  mile: number;
  position: LngLat;
  eta: string; // ISO 8601
  weather: CheckpointWeather;
  risk: RiskLevel;
  drivers: WeatherCondition[]; // which condition(s) set the risk level
  load_adjusted: boolean; // true when the load rules raised the wind risk
}

export type RiskMiles = Record<RiskLevel, number>;

export interface RouteOption {
  id: string; // "A" | "B" | "C"
  rank: number; // 1 = recommended
  distance_mi: number;
  duration_s: number;
  departure: string;
  arrival: string;
  geometry: LngLat[]; // simplified route line
  checkpoints: Checkpoint[];
  risk_miles: RiskMiles;
  average_risk: number; // distance-weighted, 0 (Low) to 4 (No Travel)
  max_risk: RiskLevel;
  is_generated: boolean; // created via a detour waypoint because the provider returned < 3 routes
  via: string[];
}

export interface PlanResponse {
  routes: RouteOption[]; // sorted by rank
  recommended_route_id: string;
  recommendation_reason: string;
  warnings: string[];
}

// POST /api/heatmap types

export interface HeatmapRequest {
  departure: string;
  weight_lb: number;
  routes: LngLat[][];
}

export interface HeatmapResponse {
  start_hour: string; // ISO 8601, hour 0 of the slider
  hours: number; // 49 -> slider values 0..48
  cell_size_mi: number;
  cells: LngLat[]; // grid cell centres along the corridor
  // Indexed [hour][cell]: the slider swaps one array, no re-fetching.
  risk: number[][]; // RiskLevel as 0-4
  wind_mph: number[][];
  rain_in_hr: number[][];
  snow_in_hr: number[][];
}

// Error Types
export interface ApiError {
  detail: string;
}
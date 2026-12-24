export type Level = 0 | 1 | 2 | 3 | 4;
export type LonLat = [number, number];

export interface Place {
  label: string;
  lat: number;
  lon: number;
}

export interface TripRequest {
  origin: Place;
  destination: Place;
  /** Local time at the origin. Null means now. */
  departure: string | null;
  load_lb: number;
  interval_miles: number;
  include_rest: boolean;
}

export interface Checkpoint {
  mile: number;
  position: LonLat;
  eta: string;
  timezone: string;
  /** Null when the forecast is missing. */
  level: Level | null;
  cause: "wind" | "rain" | "snow" | null;
  raised_by_load: boolean;
  weather: {
    gust_mph: number | null;
    wind_mph: number | null;
    rain_in_hr: number | null;
    snow_in_hr: number | null;
  } | null;
}

export interface RestStop {
  kind: "break" | "sleep";
  mile: number;
  position: LonLat;
  starts: string;
  timezone: string;
  duration_seconds: number;
}

export interface Segment {
  level: Level | null;
  miles: number;
  coordinates: LonLat[];
}

export interface Route {
  id: string;
  roads: string[];
  distance_miles: number;
  driving_seconds: number;
  total_seconds: number;
  arrival: string;
  arrival_timezone: string;
  worst_level: Level | null;
  average_risk: number;
  /** Indexed by level. */
  miles_by_level: number[];
  unknown_miles: number;
  checkpoints: Checkpoint[];
  segments: Segment[];
  rest_stops: RestStop[];
  /** One position every 10 minutes from departure. */
  truck_positions: LonLat[];
  corridor: LonLat[];
}

export interface Plan {
  departure: string;
  timezone: string;
  load_lb: number;
  interval_miles: number;
  include_rest: boolean;
  routes: Route[];
  recommendation: {
    status: "recommended" | "do_not_travel" | "forecast_missing";
    route_id: string | null;
    reason: string;
  };
  notice: string | null;
}

export type HeatLayer = "risk" | "wind" | "rain" | "snow";

export interface HeatGrid {
  south: number;
  west: number;
  lat_step: number;
  lon_step: number;
  /** Row and column of each forecast point. */
  cells: [number, number][];
}

export interface Heatmap {
  departure: string;
  half_width_miles: number;
  grid: HeatGrid;
  /** For each layer: 49 hours, each with one value per grid cell. */
  layers: Record<HeatLayer, (number | null)[][]>;
}

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

const BASE = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}/api/${path}`, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("offline", "Can't reach the server. Check your connection and try again.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      body?.error?.code ?? "unknown",
      body?.error?.message ?? "The server had a problem. Try again.",
    );
  }
  return body as T;
}

function post<T>(path: string, data: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
    signal,
  });
}

export async function searchPlaces(query: string, signal?: AbortSignal): Promise<Place[]> {
  const { results } = await request<{ results: Place[] }>(`places?q=${encodeURIComponent(query)}`, {
    signal,
  });
  return results;
}

export const planTrip = (trip: TripRequest) => post<Plan>("plan", trip);

export const fetchHeatmap = (plan: Plan, signal?: AbortSignal) =>
  post<Heatmap>(
    "heatmap",
    {
      departure: plan.departure,
      load_lb: plan.load_lb,
      paths: plan.routes.map((route) => route.corridor),
    },
    signal,
  );

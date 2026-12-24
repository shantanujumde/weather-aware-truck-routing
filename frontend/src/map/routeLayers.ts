import type { FeatureCollection } from "geojson";
import type {
  ExpressionSpecification,
  FilterSpecification,
  GeoJSONSource,
  Map as MapLibreMap,
} from "maplibre-gl";
import type { LonLat, Plan, Route } from "../api";
import { riskLevel } from "../risk";

const LINES = "route-lines";
const POINTS = "route-points";
export const LINE_HIT_LAYER = "route-hit";
export const POINT_LAYERS = ["points-other", "points-selected"];

const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
const color: ExpressionSpecification = ["get", "color"];
const isSelected = (id: string): FilterSpecification => ["==", ["get", "route"], id];
const isOther = (id: string): FilterSpecification => ["!=", ["get", "route"], id];
const byZoom = (far: number, near: number): ExpressionSpecification => [
  "interpolate",
  ["linear"],
  ["zoom"],
  4,
  far,
  9,
  near,
];

export function addRouteLayers(map: MapLibreMap): void {
  map.addSource(LINES, { type: "geojson", data: EMPTY });
  map.addSource(POINTS, { type: "geojson", data: EMPTY });
  const round = { "line-cap": "round", "line-join": "round" } as const;

  const line = (id: string, paint: object, layout: object = round) =>
    map.addLayer({ id, type: "line", source: LINES, layout, paint });
  line("other-edge", { "line-color": "#ffffff", "line-width": 6 });
  line("other-line", { "line-color": color, "line-width": 3.5 });
  line("selected-edge", { "line-color": "#082a33", "line-width": 10 });
  line("selected-line", { "line-color": color, "line-width": 6 });
  line(LINE_HIT_LAYER, { "line-color": "#000000", "line-opacity": 0, "line-width": 22 });

  map.addLayer({
    id: "points-other",
    type: "circle",
    source: POINTS,
    paint: {
      "circle-radius": byZoom(2.2, 5),
      "circle-color": color,
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 1,
    },
  });
  map.addLayer({
    id: "points-selected",
    type: "circle",
    source: POINTS,
    paint: {
      "circle-radius": byZoom(4, 8),
      "circle-color": color,
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": byZoom(1.5, 2.5),
    },
  });
}

export function showRoutes(map: MapLibreMap, plan: Plan): void {
  map.getSource<GeoJSONSource>(LINES)?.setData({
    type: "FeatureCollection",
    features: plan.routes.flatMap((route) =>
      route.segments.map((segment) => ({
        type: "Feature" as const,
        properties: { route: route.id, color: riskLevel(segment.level).color },
        geometry: { type: "LineString" as const, coordinates: segment.coordinates },
      })),
    ),
  });
  map.getSource<GeoJSONSource>(POINTS)?.setData({
    type: "FeatureCollection",
    features: plan.routes.flatMap((route) =>
      route.checkpoints.map((checkpoint, index) => ({
        type: "Feature" as const,
        properties: { route: route.id, index, color: riskLevel(checkpoint.level).color },
        geometry: { type: "Point" as const, coordinates: checkpoint.position },
      })),
    ),
  });
}

export function highlightRoute(map: MapLibreMap, id: string): void {
  for (const layer of ["other-edge", "other-line", "points-other"]) {
    map.setFilter(layer, isOther(id));
  }
  for (const layer of ["selected-edge", "selected-line", "points-selected"]) {
    map.setFilter(layer, isSelected(id));
  }
}

/** Pick the point of a route that is furthest from the other routes, for its letter. */
export function labelPosition(route: Route, routes: Route[]): LonLat {
  const others = routes.filter((r) => r !== route).flatMap((r) => r.corridor);
  const middle = route.corridor[Math.floor(route.corridor.length / 2)];
  if (!others.length) return middle;
  let best = middle;
  let bestDistance = -1;
  for (const point of route.corridor) {
    let nearest = Infinity;
    for (const other of others) {
      nearest = Math.min(nearest, (point[0] - other[0]) ** 2 + (point[1] - other[1]) ** 2);
    }
    if (nearest > bestDistance) [best, bestDistance] = [point, nearest];
  }
  return best;
}

/** Truck position at a fractional hour, or the destination once it has arrived. */
export function truckAt(route: Route, hour: number): LonLat {
  const positions = route.truck_positions;
  const step = Math.min(hour * 6, positions.length - 1);
  const [a, b] = [positions[Math.floor(step)], positions[Math.ceil(step)]];
  const t = step % 1;
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}

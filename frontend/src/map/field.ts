import type { HeatGrid, LonLat } from "../api";

/**
 * Turns the scattered forecast grid into a smooth image.
 *
 * Everything that depends only on geography (which grid points surround a pixel, and how close
 * the pixel is to a route) is worked out once. Drawing an hour is then a short loop over pixels.
 */
const MILES_PER_DEGREE = 69;
/** The colour fades out over this distance at the edge of the corridor. */
const FADE_MILES = 10;

const toRadians = (degrees: number) => (degrees * Math.PI) / 180;
const mercatorY = (lat: number) => Math.log(Math.tan(Math.PI / 4 + toRadians(lat) / 2));
const latitudeOf = (y: number) => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) * (180 / Math.PI);
const smooth = (t: number) => t * t * (3 - 2 * t);

export interface Field {
  width: number;
  height: number;
  /** Corners for the map, clockwise from the top left. */
  corners: [LonLat, LonLat, LonLat, LonLat];
  /** Position in the image of each pixel inside the corridor. */
  pixels: Uint32Array;
  /** Four grid points and four weights for each of those pixels. -1 marks a missing point. */
  neighbours: Int16Array;
  weights: Float32Array;
  /** Edge fade from 0 to 1. */
  fade: Float32Array;
}

export function buildField(
  grid: HeatGrid,
  paths: LonLat[][],
  halfWidthMiles: number,
  maxSize = 360,
): Field {
  const all = paths.flat();
  const midLat = (Math.min(...all.map((p) => p[1])) + Math.max(...all.map((p) => p[1]))) / 2;
  const squeeze = Math.cos(toRadians(midLat));
  const latMargin = halfWidthMiles / MILES_PER_DEGREE;
  const lonMargin = latMargin / squeeze;
  const west = Math.min(...all.map((p) => p[0])) - lonMargin;
  const east = Math.max(...all.map((p) => p[0])) + lonMargin;
  const south = Math.min(...all.map((p) => p[1])) - latMargin;
  const north = Math.max(...all.map((p) => p[1])) + latMargin;

  const top = mercatorY(north);
  const bottom = mercatorY(south);
  const aspect = toRadians(east - west) / (top - bottom);
  const width = Math.round(aspect >= 1 ? maxSize : maxSize * aspect);
  const height = Math.round(aspect >= 1 ? maxSize / aspect : maxSize);

  const indexOf = new Map(grid.cells.map(([row, column], i) => [row * 10_000 + column, i]));
  const distance = distanceToPaths(paths, squeeze, halfWidthMiles);

  const pixels: number[] = [];
  const neighbours: number[] = [];
  const weights: number[] = [];
  const fade: number[] = [];

  for (let y = 0; y < height; y++) {
    const lat = latitudeOf(top - ((y + 0.5) / height) * (top - bottom));
    const row = (lat - grid.south) / grid.lat_step;
    const row0 = Math.floor(row);
    const rowShare = smooth(row - row0);
    for (let x = 0; x < width; x++) {
      const lon = west + ((x + 0.5) / width) * (east - west);
      const miles = distance(lon, lat);
      if (miles >= halfWidthMiles) continue;

      const column = (lon - grid.west) / grid.lon_step;
      const column0 = Math.floor(column);
      const columnShare = smooth(column - column0);
      const around = [0, 1, 10_000, 10_001].map(
        (offset) => indexOf.get(row0 * 10_000 + column0 + offset) ?? -1,
      );
      if (around.every((i) => i < 0)) continue;

      pixels.push(y * width + x);
      neighbours.push(...around);
      weights.push(
        (1 - rowShare) * (1 - columnShare),
        (1 - rowShare) * columnShare,
        rowShare * (1 - columnShare),
        rowShare * columnShare,
      );
      fade.push(smooth(Math.min((halfWidthMiles - miles) / FADE_MILES, 1)));
    }
  }

  return {
    width,
    height,
    corners: [
      [west, north],
      [east, north],
      [east, south],
      [west, south],
    ],
    pixels: Uint32Array.from(pixels),
    neighbours: Int16Array.from(neighbours),
    weights: Float32Array.from(weights),
    fade: Float32Array.from(fade),
  };
}

/** Return a function giving miles to the nearest path, or Infinity when beyond `limit`. */
function distanceToPaths(paths: LonLat[][], squeeze: number, limit: number) {
  // Path pieces are sorted into squares as wide as the limit, so each pixel checks only a few.
  const buckets = new Map<string, number[][]>();
  const toMiles = ([lon, lat]: LonLat) => [
    lon * squeeze * MILES_PER_DEGREE,
    lat * MILES_PER_DEGREE,
  ];
  for (const path of paths) {
    for (let i = 1; i < path.length; i++) {
      const [ax, ay] = toMiles(path[i - 1]);
      const [bx, by] = toMiles(path[i]);
      const piece = [ax, ay, bx - ax, by - ay];
      const range = (a: number, b: number) => [
        Math.floor((Math.min(a, b) - limit) / limit),
        Math.floor((Math.max(a, b) + limit) / limit),
      ];
      const [x0, x1] = range(ax, bx);
      const [y0, y1] = range(ay, by);
      for (let x = x0; x <= x1; x++) {
        for (let y = y0; y <= y1; y++) {
          const key = `${x},${y}`;
          const bucket = buckets.get(key);
          if (bucket) bucket.push(piece);
          else buckets.set(key, [piece]);
        }
      }
    }
  }

  return (lon: number, lat: number): number => {
    const [x, y] = toMiles([lon, lat]);
    const bucket = buckets.get(`${Math.floor(x / limit)},${Math.floor(y / limit)}`);
    if (!bucket) return Infinity;
    let best = Infinity;
    for (const [ax, ay, dx, dy] of bucket) {
      const length = dx * dx + dy * dy;
      const t = length ? Math.min(Math.max(((x - ax) * dx + (y - ay) * dy) / length, 0), 1) : 0;
      best = Math.min(best, (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2);
    }
    return Math.sqrt(best);
  };
}

/** Blend two forecast hours. A value missing from either hour is NaN. */
export function blendHours(hours: (number | null)[][], hour: number, out: Float32Array): void {
  const first = Math.min(Math.floor(hour), hours.length - 1);
  const second = Math.min(first + 1, hours.length - 1);
  const share = hour - first;
  for (let i = 0; i < out.length; i++) {
    const a = hours[first][i];
    const b = share ? hours[second][i] : a;
    out[i] = a === null || b === null ? NaN : a + (b - a) * share;
  }
}

/** Draw grid values into RGBA `image` using a 256-colour `palette` that spans 0 to `max`. */
export function paintField(
  field: Field,
  values: Float32Array,
  palette: Uint8ClampedArray,
  max: number,
  image: Uint8ClampedArray,
): void {
  const { pixels, neighbours, weights, fade } = field;
  for (let p = 0; p < pixels.length; p++) {
    let sum = 0;
    let total = 0;
    for (let k = p * 4; k < p * 4 + 4; k++) {
      const index = neighbours[k];
      if (index < 0) continue;
      const value = values[index];
      if (value !== value) continue; // NaN: no forecast at this point.
      sum += value * weights[k];
      total += weights[k];
    }
    const target = pixels[p] * 4;
    if (total < 1e-4) {
      image[target + 3] = 0;
      continue;
    }
    const color = Math.min(Math.max(Math.round((sum / total / max) * 255), 0), 255) * 4;
    image[target] = palette[color];
    image[target + 1] = palette[color + 1];
    image[target + 2] = palette[color + 2];
    image[target + 3] = palette[color + 3] * fade[p];
  }
}

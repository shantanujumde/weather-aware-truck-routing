import type { HeatLayer } from "../api";
import { LEVELS } from "../risk";

/** Value, colour, opacity. */
type Stop = [number, string, number];

export interface Scale {
  label: string;
  unit: string;
  max: number;
  stops: Stop[];
  ticks: { value: number; text: string }[];
}

const ticks = (...values: number[]) => values.map((value) => ({ value, text: String(value) }));

/** The tick marks on wind, rain and snow are the limits from the risk rules. */
export const SCALES: Record<HeatLayer, Scale> = {
  risk: {
    label: "Risk",
    unit: "",
    max: 4,
    stops: LEVELS.map(({ color }, i) => [i, color, [0.34, 0.6, 0.7, 0.76, 0.8][i]]),
    ticks: LEVELS.map(({ name }, value) => ({ value, text: name })),
  },
  wind: {
    label: "Wind",
    unit: "mph gusts",
    max: 60,
    stops: [
      [0, "#d9efe9", 0.2],
      [15, "#8fd0c8", 0.5],
      [25, "#3aa0b8", 0.65],
      [35, "#2f68ad", 0.74],
      [45, "#4b3a94", 0.8],
      [60, "#3a0f52", 0.86],
    ],
    ticks: ticks(0, 25, 35, 45, 55),
  },
  rain: {
    label: "Rain",
    unit: "in/hr",
    max: 1.1,
    stops: [
      [0, "#bcd9f2", 0],
      [0.01, "#bcd9f2", 0.4],
      [0.1, "#6aaee6", 0.65],
      [0.25, "#2f79c9", 0.74],
      [0.5, "#1c4a9c", 0.8],
      [1.1, "#101f57", 0.86],
    ],
    ticks: ticks(0, 0.25, 0.5, 1),
  },
  snow: {
    label: "Snow",
    unit: "in/hr",
    max: 3.3,
    stops: [
      [0, "#e3d9f5", 0],
      [0.03, "#d5c5f0", 0.45],
      [0.5, "#a98be0", 0.68],
      [1, "#8257c9", 0.76],
      [2, "#5b2fa3", 0.82],
      [3.3, "#33105f", 0.88],
    ],
    ticks: ticks(0, 0.5, 1, 2, 3),
  },
};

const channels = (hex: string) =>
  [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));

/** Build 256 RGBA colours that span 0 to the scale's maximum. */
export function buildPalette({ stops, max }: Scale): Uint8ClampedArray {
  const palette = new Uint8ClampedArray(256 * 4);
  for (let i = 0; i < 256; i++) {
    const value = (i / 255) * max;
    const next = Math.max(
      stops.findIndex(([at]) => at >= value),
      1,
    );
    const [from, fromColor, fromAlpha] = stops[next - 1];
    const [to, toColor, toAlpha] = stops[next];
    const t = Math.min(Math.max((value - from) / (to - from), 0), 1);
    const a = channels(fromColor);
    const b = channels(toColor);
    for (let c = 0; c < 3; c++) palette[i * 4 + c] = a[c] + (b[c] - a[c]) * t;
    palette[i * 4 + 3] = (fromAlpha + (toAlpha - fromAlpha) * t) * 255;
  }
  return palette;
}

export function cssGradient({ stops, max }: Scale): string {
  const parts = stops.map(([value, color, alpha]) => {
    const [r, g, b] = channels(color);
    return `rgb(${r} ${g} ${b} / ${Math.max(alpha, 0.05)}) ${(value / max) * 100}%`;
  });
  return `linear-gradient(to right, ${parts.join(", ")})`;
}

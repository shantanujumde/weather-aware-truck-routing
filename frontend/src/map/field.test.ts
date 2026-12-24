import { describe, expect, it } from "vitest";
import type { HeatGrid, LonLat } from "../api";
import { blendHours, buildField, paintField } from "./field";
import { buildPalette, SCALES } from "./palettes";

// A 60-mile-wide corridor along the 40th parallel, with grid points half a degree apart.
const grid: HeatGrid = { south: 39, west: -101, lat_step: 0.5, lon_step: 0.5, cells: [] };
for (let row = 0; row < 5; row++) for (let col = 0; col < 13; col++) grid.cells.push([row, col]);
const path: LonLat[] = [
  [-100, 40],
  [-96, 40],
];
const field = buildField(grid, [path], 30, 200);

/** Palette in which the red channel equals the palette position. */
const plain = new Uint8ClampedArray(1024);
for (let i = 0; i < 256; i++) plain.set([i, 0, 0, 255], i * 4);

function paint(values: Float32Array) {
  const image = new Uint8ClampedArray(field.width * field.height * 4);
  paintField(field, values, plain, 100, image);
  return image;
}

const middle = (Math.floor(field.height / 2) * field.width + Math.floor(field.width / 2)) * 4;

describe("heatmap field", () => {
  it("covers the corridor and leaves the corners empty", () => {
    const image = paint(new Float32Array(65).fill(50));
    expect(image[middle]).toBe(128);
    expect(image[middle + 3]).toBe(255);
    expect(image[3]).toBe(0);
  });

  it("keeps values between the smallest and largest neighbour", () => {
    const image = paint(Float32Array.from(grid.cells, ([, col]) => col * 5));
    const row = Math.floor(field.height / 2) * field.width;
    let previous = 0;
    for (let x = Math.floor(field.width * 0.2); x < field.width * 0.8; x++) {
      const value = image[(row + x) * 4];
      expect(value).toBeGreaterThanOrEqual(previous);
      previous = value;
    }
  });

  it("shows nothing where the forecast is missing", () => {
    expect(paint(new Float32Array(65).fill(NaN))[middle + 3]).toBe(0);
  });

  it("paints an hour well within one 60 fps frame", () => {
    const large = buildField(grid, [path], 30, 360);
    const image = new Uint8ClampedArray(large.width * large.height * 4);
    const values = new Float32Array(65).fill(20);
    const start = performance.now();
    for (let i = 0; i < 20; i++) paintField(large, values, plain, 100, image);
    expect((performance.now() - start) / 20).toBeLessThan(8);
  });
});

describe("blendHours", () => {
  const hours = [
    [0, 10],
    [4, null],
  ];
  it("moves evenly between hours", () => {
    const out = new Float32Array(2);
    blendHours(hours, 0.25, out);
    expect(out[0]).toBe(1);
    expect(out[1]).toBeNaN();
  });
  it("accepts the last hour", () => {
    const out = new Float32Array(2);
    blendHours(hours, 1, out);
    expect(out[0]).toBe(4);
  });
});

describe("palettes", () => {
  it.each(Object.entries(SCALES))("%s starts and ends on its own colours", (_, scale) => {
    const palette = buildPalette(scale);
    const last = scale.stops.at(-1)![1];
    expect(palette[255 * 4]).toBe(parseInt(last.slice(1, 3), 16));
    expect(palette[3]).toBe(Math.round(scale.stops[0][2] * 255));
  });
});

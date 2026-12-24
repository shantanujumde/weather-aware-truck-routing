import { expect, it } from "vitest";
import type { Checkpoint } from "./api";
import { duration, localTime, miles } from "./format";
import { explainRisk } from "./risk";

it("formats durations", () => {
  expect(duration(59 * 60 + 45)).toBe("1 h");
  expect(duration(26.5 * 3600)).toBe("26 h 30 min");
  expect(duration(300)).toBe("5 min");
});

it("never shows a short risky stretch as zero miles", () => {
  expect(miles(0)).toBe("0 mi");
  expect(miles(0.3)).toBe("<1 mi");
  expect(miles(1163.6)).toBe("1,164 mi");
});

it("shows the local time of the place", () => {
  expect(localTime("2026-12-25T14:00:00+00:00", "America/Denver")).toMatch(/7:00.AM MST/);
});

it("explains the level", () => {
  const checkpoint = {
    level: 3,
    cause: "wind",
    raised_by_load: true,
    weather: { gust_mph: 44.9, wind_mph: 20, rain_in_hr: 0, snow_in_hr: 0 },
  } as Checkpoint;
  expect(explainRisk(checkpoint)).toBe("Gusts of 44.9 mph: Severe, raised by the load weight.");
  expect(explainRisk({ ...checkpoint, level: null })).toContain("no forecast");
});

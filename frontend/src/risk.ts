import type { Checkpoint, Level } from "./api";

export const LEVELS: { name: string; color: string }[] = [
  { name: "Low", color: "#3a9d6e" },
  { name: "Moderate", color: "#e3b505" },
  { name: "High", color: "#ee7b1c" },
  { name: "Severe", color: "#cf2a2a" },
  { name: "No Travel", color: "#5b1a6e" },
];

const UNKNOWN = { name: "Unknown", color: "#7d8b8f" };

export const riskLevel = (level: Level | null) => (level === null ? UNKNOWN : LEVELS[level]);

/** Explain a checkpoint's level in one sentence. */
export function explainRisk({ level, cause, weather, raised_by_load }: Checkpoint): string {
  if (level === null || !weather) return "There is no forecast for this time.";
  if (level === 0 || !cause) return "Wind, rain and snow are all below the Moderate limits.";
  // Enough decimals that 34.6 mph never reads as 35, which is in the next band.
  const value = {
    wind: `Gusts of ${weather.gust_mph?.toFixed(1)} mph`,
    rain: `Rain of ${weather.rain_in_hr?.toFixed(3)} in/hr`,
    snow: `Snow of ${weather.snow_in_hr?.toFixed(2)} in/hr`,
  }[cause];
  const load = raised_by_load ? ", raised by the load weight" : "";
  return `${value}: ${riskLevel(level).name}${load}.`;
}

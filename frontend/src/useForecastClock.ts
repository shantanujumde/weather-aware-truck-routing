import { useCallback, useEffect, useMemo, useState } from "react";
import type { HeatLayer } from "./api";

export const FORECAST_HOURS = 48;
const HOURS_PER_SECOND = 4;

/** The forecast slider: its hour, its playback, and the weather layer on show. */
export function useForecastClock() {
  const [hour, setHour] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [layer, setLayer] = useState<HeatLayer>("risk");

  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    let previous = performance.now();
    const tick = (now: number) => {
      // Cap the step so that returning to a hidden tab does not jump ahead.
      const step = (Math.min(now - previous, 100) / 1000) * HOURS_PER_SECOND;
      previous = now;
      setHour((h) => Math.min(h + step, FORECAST_HOURS));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing]);

  const finished = hour >= FORECAST_HOURS;

  const toggle = useCallback(() => {
    if (playing && !finished) {
      setPlaying(false);
      return;
    }
    if (finished) setHour(0);
    setPlaying(true);
  }, [playing, finished]);

  const seek = useCallback((value: number) => {
    setPlaying(false);
    setHour(value);
  }, []);

  const reset = useCallback(() => seek(0), [seek]);

  return useMemo(
    () => ({ hour, playing: playing && !finished, layer, setLayer, toggle, seek, reset }),
    [hour, playing, finished, layer, toggle, seek, reset],
  );
}

export type ForecastClock = ReturnType<typeof useForecastClock>;

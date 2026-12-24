import type { HeatLayer, Plan } from "../api";
import { localTime } from "../format";
import { cssGradient, SCALES } from "../map/palettes";
import { LEVELS } from "../risk";
import { FORECAST_HOURS, type ForecastClock } from "../useForecastClock";

const LAYERS = Object.keys(SCALES) as HeatLayer[];
const QUARTER_HOUR = 15 * 60_000;

interface Props {
  plan: Plan;
  clock: ForecastClock;
  visible: boolean;
  onVisibleChange: (visible: boolean) => void;
  status: "loading" | "waiting" | "ready" | "error";
  error?: string;
  onRetry: () => void;
}

export function ForecastBar(props: Props) {
  const { plan, clock, visible, onVisibleChange, status, error, onRetry } = props;
  const scale = SCALES[clock.layer];
  const moment = new Date(plan.departure).getTime() + clock.hour * 3_600_000;
  const time = localTime(Math.round(moment / QUARTER_HOUR) * QUARTER_HOUR, plan.timezone);

  return (
    <section className="forecast" aria-label="Forecast heatmap">
      <div className="forecast-top">
        <div className="segmented" role="group" aria-label="Weather layer">
          {LAYERS.map((layer) => (
            <label key={layer}>
              <input
                type="radio"
                name="layer"
                checked={clock.layer === layer}
                onChange={() => clock.setLayer(layer)}
              />
              <span>{SCALES[layer].label}</span>
            </label>
          ))}
        </div>
        <label className="check compact">
          <input
            type="checkbox"
            checked={visible}
            onChange={(event) => onVisibleChange(event.target.checked)}
          />
          <span>Heatmap</span>
        </label>
        {status === "ready" ? (
          <output className="time">
            <b>+{Math.floor(clock.hour)} h</b> {time}
          </output>
        ) : (
          <p className="hint" role="status">
            {status === "loading" && "Loading the heatmap…"}
            {status === "waiting" && "The weather service is busy. Retrying in 20 seconds…"}
            {status === "error" && (
              <>
                {error}{" "}
                <button className="link" onClick={onRetry}>
                  Retry
                </button>
              </>
            )}
          </p>
        )}
      </div>

      <div className="slider">
        <button
          className="play"
          aria-label={clock.playing ? "Pause" : "Play forecast"}
          disabled={status !== "ready"}
          onClick={clock.toggle}
        >
          <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true">
            <path d={clock.playing ? "M5 3h4v14H5zM11 3h4v14h-4z" : "M6 3l11 7-11 7z"} />
          </svg>
        </button>
        <div className="track">
          <input
            type="range"
            min={0}
            max={FORECAST_HOURS}
            step={0.25}
            value={clock.hour}
            aria-label="Hours after departure"
            aria-valuetext={`${Math.floor(clock.hour)} hours after departure, ${time}`}
            disabled={status !== "ready"}
            onChange={(event) => clock.seek(Number(event.target.value))}
          />
          <div className="hours" aria-hidden="true">
            {[0, 12, 24, 36, 48].map((hour) => (
              <span key={hour}>{hour ? `+${hour} h` : "Departure"}</span>
            ))}
          </div>
        </div>
      </div>

      <div className="legend">
        {clock.layer === "risk" ? (
          LEVELS.map(({ name, color }) => (
            <span key={name}>
              <i style={{ background: color }} />
              {name}
            </span>
          ))
        ) : (
          <>
            <span>{scale.unit}</span>
            <div className="ramp">
              <div style={{ background: cssGradient(scale) }} />
              {scale.ticks.map(({ value, text }) => (
                <small key={value} style={{ left: `${(value / scale.max) * 100}%` }}>
                  {text}
                </small>
              ))}
            </div>
          </>
        )}
        <span className="legend-note">
          Heatmap: weather at the slider time. Routes: weather when the truck arrives.
        </span>
      </div>
    </section>
  );
}

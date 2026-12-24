import type { Checkpoint } from "../api";
import { localTime } from "../format";
import { explainRisk, riskLevel } from "../risk";

const show = (value: number | null | undefined, digits: number, unit: string) =>
  value == null ? "No data" : `${value.toFixed(digits)} ${unit}`;

export function CheckpointPopup({ route, checkpoint }: { route: string; checkpoint: Checkpoint }) {
  const { weather } = checkpoint;
  const { name, color } = riskLevel(checkpoint.level);
  return (
    <div className="popup">
      <h3>
        <i style={{ background: color }} />
        {name}
      </h3>
      <p>{explainRisk(checkpoint)}</p>
      <dl>
        <dt>Position</dt>
        <dd>
          Route {route}, mile {Math.round(checkpoint.mile)}
        </dd>
        <dt>Arrival</dt>
        <dd>{localTime(checkpoint.eta, checkpoint.timezone)}</dd>
        <dt>Gusts</dt>
        <dd>{show(weather?.gust_mph, 1, "mph")}</dd>
        <dt>Steady wind</dt>
        <dd>{show(weather?.wind_mph, 1, "mph")}</dd>
        <dt>Rain</dt>
        <dd>{show(weather?.rain_in_hr, 3, "in/hr")}</dd>
        <dt>Snow</dt>
        <dd>{show(weather?.snow_in_hr, 2, "in/hr")}</dd>
      </dl>
    </div>
  );
}

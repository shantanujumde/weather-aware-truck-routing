import { useEffect, useRef } from "react";
import type { Checkpoint, Route } from "../api";
import { duration, localTime, miles } from "../format";
import { LEVELS, riskLevel } from "../risk";

interface Props {
  route: Route;
  selected: boolean;
  tag?: string;
  checkpoint: number | null;
  onSelect: (routeId: string, checkpoint?: number | null) => void;
}

export function RouteCard({ route, selected, tag, checkpoint, onSelect }: Props) {
  const rest = route.total_seconds - route.driving_seconds;
  const noTravel = route.miles_by_level[4];
  return (
    <article className={selected ? "route selected" : "route"}>
      <button
        className="route-summary"
        aria-pressed={selected}
        aria-label={`Route ${route.id}${tag ? `, ${tag}` : ""}`}
        onClick={() => onSelect(route.id)}
      >
        <span className="route-title">
          <b className="letter">{route.id}</b>
          <span className="roads">
            {route.roads.length ? `via ${route.roads.join(", ")}` : "Local roads"}
          </span>
          {tag && <span className="tag">{tag}</span>}
        </span>
        <span className="route-times">
          <strong>{duration(route.total_seconds)}</strong>
          <span>{miles(route.distance_miles)}</span>
          <span>Arrives {localTime(route.arrival, route.arrival_timezone)}</span>
        </span>
        <span className="strip" aria-hidden="true">
          {route.segments.map((segment, index) => (
            <i
              key={index}
              style={{ flexGrow: segment.miles, background: riskLevel(segment.level).color }}
            />
          ))}
        </span>
        <span className="stats">
          <Stat label="No Travel" value={miles(noTravel)} alert={noTravel > 0} />
          <Stat label="Severe" value={miles(route.miles_by_level[3])} />
          <Stat label="High" value={miles(route.miles_by_level[2])} />
          <Stat label="Avg. risk" value={`${route.average_risk.toFixed(1)} / 4`} />
        </span>
      </button>

      {selected && (
        <div className="route-details">
          <p>
            {duration(route.driving_seconds)} driving
            {rest > 0 && `, ${duration(rest)} rest`}
          </p>
          {route.unknown_miles > 0 && (
            <p className="message">No forecast for {miles(route.unknown_miles)} of this route.</p>
          )}
          <ul className="levels">
            {LEVELS.map(
              ({ name, color }, level) =>
                route.miles_by_level[level] > 0 && (
                  <li key={name}>
                    <i style={{ background: color }} />
                    {name} {miles(route.miles_by_level[level])}
                  </li>
                ),
            )}
          </ul>
          <CheckpointList route={route} active={checkpoint} onSelect={onSelect} />
        </div>
      )}
    </article>
  );
}

function Stat({ label, value, alert }: { label: string; value: string; alert?: boolean }) {
  return (
    <span className={alert ? "stat alert" : "stat"}>
      <small>{label}</small>
      <b>{value}</b>
    </span>
  );
}

interface ListProps {
  route: Route;
  active: number | null;
  onSelect: Props["onSelect"];
}

function CheckpointList({ route, active, onSelect }: ListProps) {
  const list = useRef<HTMLOListElement>(null);

  // Bring the checkpoint picked on the map into view, moving only this list.
  useEffect(() => {
    if (active === null || !list.current) return;
    const item = list.current.querySelector<HTMLElement>(`[data-index="${active}"]`);
    if (item) {
      list.current.scrollTop = item.offsetTop - list.current.clientHeight / 2;
    }
  }, [active]);

  return (
    <>
      <h3>{route.checkpoints.length} checkpoints</h3>
      <ol className="checkpoints" ref={list}>
        {route.checkpoints.map((checkpoint, index) => (
          <li key={checkpoint.mile} data-index={index}>
            {route.rest_stops
              .filter((stop) => isBetween(stop.mile, route.checkpoints[index - 1], checkpoint))
              .map((stop) => (
                <p className="rest" key={stop.mile}>
                  Mile {Math.round(stop.mile)}: {duration(stop.duration_seconds)}{" "}
                  {stop.kind === "break" ? "break" : "off duty"}
                </p>
              ))}
            <button
              className={index === active ? "active" : undefined}
              onClick={() => onSelect(route.id, index)}
            >
              <span className="mile">{Math.round(checkpoint.mile)} mi</span>
              <span>{localTime(checkpoint.eta, checkpoint.timezone)}</span>
              <span className="level">
                <i style={{ background: riskLevel(checkpoint.level).color }} />
                {riskLevel(checkpoint.level).name}
              </span>
            </button>
          </li>
        ))}
      </ol>
    </>
  );
}

const isBetween = (mile: number, before: Checkpoint | undefined, after: Checkpoint) =>
  before !== undefined && mile >= before.mile && mile < after.mile;

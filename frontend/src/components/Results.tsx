import { useEffect, useRef } from "react";
import type { Plan } from "../api";
import { localTime } from "../format";
import { RouteCard } from "./RouteCard";

interface Props {
  plan: Plan;
  routeId: string;
  checkpoint: number | null;
  onSelect: (routeId: string, checkpoint?: number | null) => void;
}

const HEADINGS = {
  recommended: (id: string | null) => `Take Route ${id}`,
  do_not_travel: () => "Do not travel",
  forecast_missing: () => "No recommendation",
};

export function Results({ plan, routeId, checkpoint, onSelect }: Props) {
  const { recommendation } = plan;
  const verdict = useRef<HTMLDivElement>(null);

  // On a phone the form fills the screen, so bring the answer into view.
  useEffect(() => {
    const phone = window.matchMedia("(max-width: 860px)").matches;
    verdict.current?.scrollIntoView({ block: phone ? "start" : "nearest", behavior: "smooth" });
  }, [plan]);

  return (
    <section className="results" aria-label="Results">
      <div className={`verdict ${recommendation.status}`} role="status" ref={verdict}>
        <h2>{HEADINGS[recommendation.status](recommendation.route_id)}</h2>
        <p>{recommendation.reason}</p>
        <p className="verdict-meta">
          Leaving {localTime(plan.departure, plan.timezone)} with{" "}
          {plan.load_lb.toLocaleString("en-US")} lb
        </p>
      </div>
      {plan.notice && <p className="message">{plan.notice}</p>}
      {plan.routes.map((route) => (
        <RouteCard
          key={route.id}
          route={route}
          selected={route.id === routeId}
          tag={
            route.id !== recommendation.route_id
              ? undefined
              : recommendation.status === "recommended"
                ? "Recommended"
                : "Least bad"
          }
          checkpoint={route.id === routeId ? checkpoint : null}
          onSelect={onSelect}
        />
      ))}
      <p className="hint">
        Each checkpoint stands for the road halfway to its neighbours. Wind risk uses gusts. Low
        counts as 0 and No Travel as 4 in the average.
      </p>
    </section>
  );
}

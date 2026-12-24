import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, fetchHeatmap, planTrip, type TripRequest } from "./api";
import { ForecastBar } from "./components/ForecastBar";
import { MapView } from "./components/MapView";
import { Results } from "./components/Results";
import { TripForm } from "./components/TripForm";
import { useForecastClock } from "./useForecastClock";

/** The free weather service allows a fixed number of requests a minute, so wait and try again. */
const retryWhenBusy = {
  retry: (count: number, error: Error) =>
    count < 3 && error instanceof ApiError && error.code === "busy",
  retryDelay: 20_000,
};

export function App() {
  const [routeId, setRouteId] = useState<string | null>(null);
  const [checkpoint, setCheckpoint] = useState<number | null>(null);
  const [heatVisible, setHeatVisible] = useState(true);
  const clock = useForecastClock();

  const planning = useMutation({
    mutationFn: planTrip,
    ...retryWhenBusy,
    onSuccess: (plan) => {
      setRouteId(plan.recommendation.route_id ?? plan.routes[0].id);
      setCheckpoint(null);
      clock.reset();
    },
  });
  const plan = planning.data;

  const heatmap = useQuery({
    queryKey: ["heatmap", plan?.departure, plan?.load_lb, plan?.routes.map((r) => r.corridor)],
    queryFn: ({ signal }) => fetchHeatmap(plan!, signal),
    enabled: Boolean(plan),
    staleTime: Infinity,
    ...retryWhenBusy,
  });

  const selectRoute = (id: string, index: number | null = null) => {
    setRouteId(id);
    setCheckpoint(index);
  };

  return (
    <div className={plan ? "app has-plan" : "app"}>
      <aside className="panel">
        <header className="brand">
          <img src="/icon.svg" alt="" width="34" height="34" />
          <div>
            <h1>Weather-Aware Truck Routing</h1>
            <p>Compare three truck routes by the weather you'll meet on each.</p>
          </div>
        </header>
        <TripForm
          busy={planning.isPending}
          waiting={planning.failureCount > 0}
          onSubmit={(trip: TripRequest) => planning.mutate(trip)}
        />
        {planning.isError && (
          <p
            className="message error"
            role="alert"
            ref={(element) => element?.scrollIntoView({ block: "nearest" })}
          >
            {planning.error.message}
          </p>
        )}
        {plan && routeId && !planning.isPending && (
          <Results plan={plan} routeId={routeId} checkpoint={checkpoint} onSelect={selectRoute} />
        )}
      </aside>

      <main className="stage">
        <MapView
          plan={plan}
          routeId={routeId}
          checkpoint={checkpoint}
          heatmap={heatmap.data}
          heatVisible={heatVisible}
          clock={clock}
          onSelect={selectRoute}
        />
        {plan && (
          <ForecastBar
            plan={plan}
            clock={clock}
            visible={heatVisible}
            onVisibleChange={setHeatVisible}
            status={
              heatmap.data
                ? "ready"
                : heatmap.isError
                  ? "error"
                  : heatmap.failureCount
                    ? "waiting"
                    : "loading"
            }
            error={heatmap.error?.message}
            onRetry={() => heatmap.refetch()}
          />
        )}
      </main>
    </div>
  );
}

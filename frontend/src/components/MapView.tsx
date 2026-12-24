import {
  AttributionControl,
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { Heatmap, LonLat, Plan } from "../api";
import { HeatmapLayer } from "../map/heatmapLayer";
import {
  addRouteLayers,
  highlightRoute,
  labelPosition,
  LINE_HIT_LAYER,
  POINT_LAYERS,
  showRoutes,
  truckAt,
} from "../map/routeLayers";
import type { ForecastClock } from "../useForecastClock";
import { CheckpointPopup } from "./CheckpointPopup";

setWorkerUrl(workerUrl);

const STYLE = "https://tiles.openfreemap.org/styles/positron";
const UNITED_STATES: [LonLat, LonLat] = [
  [-125, 24.5],
  [-66.5, 49.5],
];
const TRUCK_ICON =
  '<svg viewBox="0 0 24 24" width="18" height="18"><path fill="currentColor" d="M2 6h12v10H2zM15 9h4l3 4v3h-7z"/><circle cx="7" cy="17.5" r="2.2" fill="currentColor"/><circle cx="17.5" cy="17.5" r="2.2" fill="currentColor"/></svg>';

const hasWebGL = () => Boolean(document.createElement("canvas").getContext("webgl2"));

const isSmall = (map: MapLibreMap) => map.getContainer().clientWidth < 600;

interface Props {
  plan?: Plan;
  routeId: string | null;
  checkpoint: number | null;
  heatmap?: Heatmap;
  heatVisible: boolean;
  clock: ForecastClock;
  onSelect: (routeId: string, checkpoint?: number | null) => void;
}

export function MapView(props: Props) {
  const { plan, routeId, checkpoint, heatmap, heatVisible, clock, onSelect } = props;
  const container = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<MapLibreMap | null>(null);
  const [supported] = useState(hasWebGL);
  const heatLayer = useRef<HeatmapLayer | null>(null);
  const [popupElement] = useState(() => document.createElement("div"));
  const truck = useRef<Marker | null>(null);

  const select = useRef(onSelect);
  useEffect(() => {
    select.current = onSelect;
  }, [onSelect]);

  // Create the map once.
  useEffect(() => {
    if (!supported) return;
    const created = new MapLibreMap({
      container: container.current!,
      style: STYLE,
      bounds: UNITED_STATES,
      fitBoundsOptions: { padding: 20 },
      dragRotate: false,
      pitchWithRotate: false,
      attributionControl: false,
    });
    created.touchZoomRotate.disableRotation();
    created.addControl(new NavigationControl({ showCompass: false }), "top-right");
    created.addControl(
      new AttributionControl({
        compact: true,
        customAttribution:
          'Routes © <a href="https://www.tomtom.com" target="_blank" rel="noreferrer">TomTom</a> | Weather by <a href="https://open-meteo.com" target="_blank" rel="noreferrer">Open-Meteo</a>',
      }),
      "top-left",
    );

    if (isSmall(created)) {
      // Start with the credits folded away behind their button.
      const credits = created.getContainer().querySelector(".maplibregl-ctrl-attrib");
      credits?.classList.remove("maplibregl-compact-show");
    }

    created.on("load", () => {
      addRouteLayers(created);
      setMap(created);
    });
    created.on("click", (event) => {
      const [point] = created.queryRenderedFeatures(event.point, { layers: POINT_LAYERS });
      const [line] = created.queryRenderedFeatures(event.point, { layers: [LINE_HIT_LAYER] });
      if (point) select.current(point.properties.route, point.properties.index);
      else if (line) select.current(line.properties.route);
    });
    for (const layer of [LINE_HIT_LAYER, ...POINT_LAYERS]) {
      created.on("mouseenter", layer, () => (created.getCanvas().style.cursor = "pointer"));
      created.on("mouseleave", layer, () => (created.getCanvas().style.cursor = ""));
    }
    return () => {
      setMap(null);
      created.remove();
    };
  }, [supported]);

  // Draw a new plan and move the map to it.
  useEffect(() => {
    if (!map || !plan) return;
    showRoutes(map, plan);

    const bounds = new LngLatBounds();
    plan.routes.forEach((route) => route.corridor.forEach((point) => bounds.extend(point)));
    map.fitBounds(bounds, { padding: isSmall(map) ? 30 : 60, duration: 900 });

    const labels = plan.routes.map((route) => {
      const element = document.createElement("button");
      element.className = "map-letter";
      element.dataset.route = route.id;
      element.textContent = route.id;
      element.setAttribute("aria-label", `Select Route ${route.id}`);
      element.addEventListener("click", (event) => {
        event.stopPropagation();
        select.current(route.id);
      });
      return new Marker({ element }).setLngLat(labelPosition(route, plan.routes)).addTo(map);
    });
    const ends = [plan.routes[0].checkpoints[0], plan.routes[0].checkpoints.at(-1)!].map(
      ({ position }, index) => {
        const element = document.createElement("div");
        element.className = index ? "map-end destination" : "map-end";
        return new Marker({ element }).setLngLat(position).addTo(map);
      },
    );
    return () => [...labels, ...ends].forEach((marker) => marker.remove());
  }, [map, plan]);

  useEffect(() => {
    if (!map || !plan || !routeId) return;
    highlightRoute(map, routeId);
    container.current?.querySelectorAll<HTMLElement>(".map-letter").forEach((element) => {
      element.classList.toggle("selected", element.dataset.route === routeId);
    });
  }, [map, plan, routeId]);

  // Prepare the heatmap image when its data arrives.
  useEffect(() => {
    if (!map || !plan || !heatmap) return;
    const firstLabel = map.getStyle().layers.find((layer) => layer.type === "symbol")?.id;
    const layer = new HeatmapLayer(
      map,
      heatmap,
      plan.routes.map((route) => route.corridor),
      firstLabel,
    );
    heatLayer.current = layer;
    return () => {
      heatLayer.current = null;
      if (map.style) layer.remove();
    };
  }, [map, plan, heatmap]);

  useEffect(() => {
    heatLayer.current?.draw(clock.hour, clock.layer);
  }, [map, plan, heatmap, clock.hour, clock.layer]);

  useEffect(() => {
    heatLayer.current?.setVisible(heatVisible);
  }, [map, plan, heatmap, heatVisible]);

  // Move the truck along the selected route.
  useEffect(() => {
    if (!map || !plan) return;
    const element = document.createElement("div");
    element.className = "map-truck";
    element.innerHTML = TRUCK_ICON;
    truck.current = new Marker({ element })
      .setLngLat(plan.routes[0].checkpoints[0].position)
      .addTo(map);
    return () => {
      truck.current?.remove();
      truck.current = null;
    };
  }, [map, plan]);

  const route = plan?.routes.find((r) => r.id === routeId);
  useEffect(() => {
    if (route) truck.current?.setLngLat(truckAt(route, clock.hour));
  }, [map, route, clock.hour]);

  const picked = checkpoint === null ? undefined : route?.checkpoints[checkpoint];
  useEffect(() => {
    if (!map || !picked) return;
    const popup = new Popup({ offset: 12, maxWidth: "270px", closeOnClick: false })
      .setLngLat(picked.position)
      .setDOMContent(popupElement)
      .addTo(map);
    let replaced = false;
    popup.on("close", () => {
      if (!replaced) select.current(routeId!, null);
    });
    if (isSmall(map)) map.easeTo({ center: picked.position, offset: [0, 100] });
    else if (!map.getBounds().contains(picked.position)) map.easeTo({ center: picked.position });
    return () => {
      // Closing because another checkpoint was picked must not clear that pick.
      replaced = true;
      popup.remove();
    };
  }, [map, picked, routeId, popupElement]);

  return (
    <div className="map">
      <div ref={container} className="map-canvas" aria-label="Route map" role="region" />
      {!supported && (
        <p className="map-message">
          The map needs WebGL, which this browser has turned off. The route list still works.
        </p>
      )}
      {!plan && supported && (
        <p className="map-message">Enter a trip to see three routes and their weather.</p>
      )}
      {picked &&
        createPortal(<CheckpointPopup route={routeId!} checkpoint={picked} />, popupElement)}
    </div>
  );
}

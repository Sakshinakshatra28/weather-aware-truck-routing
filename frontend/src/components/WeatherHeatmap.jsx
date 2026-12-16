import { useEffect, useMemo, useState } from "react";
import {
  MapContainer,
  TileLayer,
  Polyline,
  CircleMarker,
  Marker,
  Tooltip,
  useMap,
} from "react-leaflet";
import L from "leaflet";
import ForecastSlider from "./ForecastSlider";
import RiskIndicator from "./RiskIndicator";
import { getHeatmapMetricColor, getRiskStyle, getRouteColor } from "../utils/riskUtils";

const METRIC_OPTIONS = [
  { id: "risk", label: "Overall Risk" },
  { id: "wind", label: "Wind (mph)" },
  { id: "rain", label: "Rain (in/hr)" },
  { id: "snow", label: "Snow (in/hr)" },
];

function createTruckIcon() {
  return L.divIcon({
    className: "",
    iconSize: [30, 30],
    iconAnchor: [15, 15],
    html: `<div style="width:30px;height:30px;border-radius:9999px;background:#0f172a;color:#fff;border:2.5px solid #fff;box-shadow:0 3px 8px rgba(15,23,42,.4);display:flex;align-items:center;justify-content:center;font-size:13px;" title="Estimated Truck Position">🚛</div>`,
  });
}

const TRUCK_ICON = createTruckIcon();

function interpolateCoordAtMile(route, targetMile) {
  const cps = route?.checkpoints || [];
  if (!cps.length) return null;
  if (targetMile <= cps[0].mile_marker) return [cps[0].lat, cps[0].lon];
  if (targetMile >= cps[cps.length - 1].mile_marker) {
    const last = cps[cps.length - 1];
    return [last.lat, last.lon];
  }
  for (let i = 1; i < cps.length; i++) {
    const prev = cps[i - 1];
    const curr = cps[i];
    if (curr.mile_marker >= targetMile) {
      const span = curr.mile_marker - prev.mile_marker;
      const frac = span > 0 ? (targetMile - prev.mile_marker) / span : 0;
      return [
        prev.lat + (curr.lat - prev.lat) * frac,
        prev.lon + (curr.lon - prev.lon) * frac,
      ];
    }
  }
  return [cps[0].lat, cps[0].lon];
}

function FitCorridorBounds({ geometry }) {
  const map = useMap();
  useEffect(() => {
    if (geometry?.length >= 2) {
      map.fitBounds(L.latLngBounds(geometry), { padding: [36, 36], maxZoom: 10 });
    }
  }, [map, geometry]);
  return null;
}

/**
 * Custom Canvas Heatmap Overlay rendered directly onto Leaflet's overlay pane
 * so corridor thermal/risk gradients stay geo-registered across pan & zoom.
 */
function CorridorCanvasHeatmap({ points, metric }) {
  const map = useMap();

  useEffect(() => {
    if (!map || !points?.length) return;

    const canvas = L.DomUtil.create("canvas", "leaflet-heatmap-canvas");
    canvas.style.position = "absolute";
    canvas.style.top = "0";
    canvas.style.left = "0";
    canvas.style.pointerEvents = "none";
    canvas.style.zIndex = "350";

    const pane = map.getPanes().overlayPane;
    pane.appendChild(canvas);

    const draw = () => {
      const size = map.getSize();
      const topLeft = map.containerPointToLayerPoint([0, 0]);
      L.DomUtil.setPosition(canvas, topLeft);
      canvas.width = size.x;
      canvas.height = size.y;

      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, size.x, size.y);

      const zoom = map.getZoom();
      const radius = Math.max(24, Math.min(58, zoom * 5.5));

      // Draw soft corridor glow between consecutive points
      for (let i = 0; i < points.length; i++) {
        const pt = points[i];
        const px = map.latLngToContainerPoint([pt.lat, pt.lon]);
        const color = getHeatmapMetricColor(pt, metric);

        const grad = ctx.createRadialGradient(px.x, px.y, 2, px.x, px.y, radius);
        grad.addColorStop(0, color);
        grad.addColorStop(0.55, color.replace(/[\d.]+\)$/, "0.38)"));
        grad.addColorStop(1, "rgba(0,0,0,0)");

        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(px.x, px.y, radius, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    draw();
    map.on("move zoom resize viewreset", draw);

    return () => {
      map.off("move zoom resize viewreset", draw);
      if (canvas.parentNode) {
        canvas.parentNode.removeChild(canvas);
      }
    };
  }, [map, points, metric]);

  return null;
}

export default function WeatherHeatmap({
  routes,
  heatmapByRoute,
  selectedRouteId,
  onSelectRoute,
}) {
  const [hourOffset, setHourOffset] = useState(0);
  const [metric, setMetric] = useState("risk");
  const [isPlaying, setIsPlaying] = useState(false);
  const [inspectedPoint, setInspectedPoint] = useState(null);

  const selectedRoute = useMemo(
    () => routes?.find((r) => r.id === selectedRouteId) || routes?.[0],
    [routes, selectedRouteId]
  );

  const routeHeatmap = heatmapByRoute?.[selectedRoute?.id];
  const currentFrame = routeHeatmap?.hours?.[hourOffset] || routeHeatmap?.hours?.[0];

  // Auto-advance 0..48h playback
  useEffect(() => {
    if (!isPlaying) return undefined;
    const timer = setInterval(() => {
      setHourOffset((prev) => (prev >= 48 ? 0 : prev + 1));
    }, 550);
    return () => clearInterval(timer);
  }, [isPlaying]);

  // Reset inspected point index when route changes
  useEffect(() => {
    setInspectedPoint(null);
  }, [selectedRouteId]);

  if (!selectedRoute || !currentFrame) return null;

  const truckCoord = interpolateCoordAtMile(
    selectedRoute,
    currentFrame.truck_mile
  );

  const activePoint =
    inspectedPoint !== null
      ? currentFrame.points[inspectedPoint] || currentFrame.points[0]
      : currentFrame.points[0];

  // Corridor summary stats for the selected hour
  const maxWind = Math.max(
    0,
    ...currentFrame.points.map((p) => Number(p.wind_mph || 0))
  );
  const maxRain = Math.max(
    0,
    ...currentFrame.points.map((p) => Number(p.rain_in_hr || 0))
  );
  const maxSnow = Math.max(
    0,
    ...currentFrame.points.map((p) => Number(p.snow_in_hr || 0))
  );

  return (
    <section
      id="weather-heatmap"
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            0–48 Hour Corridor Weather Heatmap
          </h2>
          <p className="text-xs text-slate-500">
            Scrub through hourly forecasts along{" "}
            <strong className="text-slate-700">{selectedRoute.name}</strong> to
            spot evolving storms, crosswinds, and truck progression.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Metric selector */}
          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1">
            {METRIC_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setMetric(opt.id)}
                className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                  metric === opt.id
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          {/* Route switcher inside heatmap */}
          <select
            value={selectedRoute.id}
            onChange={(e) => onSelectRoute(e.target.value)}
            aria-label="Select route corridor for heatmap"
            className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 focus:border-teal-600 focus:outline-none"
          >
            {routes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <ForecastSlider
        hourOffset={hourOffset}
        onChangeHour={(hr) => {
          setIsPlaying(false);
          setHourOffset(hr);
        }}
        isPlaying={isPlaying}
        onTogglePlay={() => setIsPlaying((p) => !p)}
        timestampDisplay={currentFrame.timestamp_display}
        truckMile={currentFrame.truck_mile}
        totalMiles={selectedRoute.distance_miles}
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <div className="relative h-[380px] overflow-hidden rounded-xl border border-slate-200 lg:col-span-3">
          <MapContainer
            center={selectedRoute.geometry[0]}
            zoom={6}
            scrollWheelZoom={true}
            className="h-full w-full"
          >
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
            />
            <FitCorridorBounds geometry={selectedRoute.geometry} />
            <CorridorCanvasHeatmap
              points={currentFrame.points}
              metric={metric}
            />

            <Polyline
              positions={selectedRoute.geometry}
              pathOptions={{
                color: getRouteColor(selectedRoute.id),
                weight: 3.5,
                opacity: 0.85,
              }}
            />

            {/* Interactive corridor sensors */}
            {currentFrame.points.map((pt, idx) => {
              const style = getRiskStyle(pt.risk_level);
              const isSelectedPt = inspectedPoint === idx;
              return (
                <CircleMarker
                  key={`hm-pt-${idx}`}
                  center={[pt.lat, pt.lon]}
                  radius={isSelectedPt ? 8 : 5.5}
                  pathOptions={{
                    color: isSelectedPt ? "#0f172a" : "#ffffff",
                    weight: isSelectedPt ? 2.5 : 1.2,
                    fillColor: style.fill,
                    fillOpacity: 0.9,
                  }}
                  eventHandlers={{
                    click: () => setInspectedPoint(idx),
                    mouseover: () => setInspectedPoint(idx),
                  }}
                >
                  <Tooltip direction="top">
                    <div className="text-xs space-y-0.5">
                      <div className="font-bold">
                        {pt.label} (Mile {pt.mile_marker}) — +{hourOffset}h
                      </div>
                      {pt.weather_available ? (
                        <>
                          <div>
                            Wind: <strong>{pt.wind_mph} mph</strong> | Temp:{" "}
                            <strong>{pt.temp_f}°F</strong>
                          </div>
                          <div>
                            Rain: <strong>{pt.rain_in_hr} in/hr</strong> | Snow:{" "}
                            <strong>{pt.snow_in_hr} in/hr</strong>
                          </div>
                          <div>
                            Risk: <strong>{pt.risk_level}</strong>
                          </div>
                        </>
                      ) : (
                        <div>Forecast unavailable at this hour</div>
                      )}
                    </div>
                  </Tooltip>
                </CircleMarker>
              );
            })}

            {truckCoord && (
              <Marker position={truckCoord} icon={TRUCK_ICON}>
                <Tooltip direction="top">
                  <div className="text-xs font-semibold">
                    Est. Truck Position at +{hourOffset}h (Mile{" "}
                    {currentFrame.truck_mile})
                  </div>
                </Tooltip>
              </Marker>
            )}
          </MapContainer>
        </div>

        {/* Live Corridor Telemetry Inspector Panel */}
        <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-4">
          <div className="space-y-3">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Corridor Peak at +{hourOffset}h
              </div>
              <div className="mt-2 grid grid-cols-3 gap-2">
                <div className="rounded-lg bg-white p-2 border border-slate-200/80">
                  <div className="text-[10px] text-slate-500">Wind</div>
                  <div className="font-mono text-xs font-bold text-slate-900">
                    {maxWind.toFixed(1)} mph
                  </div>
                </div>
                <div className="rounded-lg bg-white p-2 border border-slate-200/80">
                  <div className="text-[10px] text-slate-500">Rain</div>
                  <div className="font-mono text-xs font-bold text-slate-900">
                    {maxRain.toFixed(2)} in
                  </div>
                </div>
                <div className="rounded-lg bg-white p-2 border border-slate-200/80">
                  <div className="text-[10px] text-slate-500">Snow</div>
                  <div className="font-mono text-xs font-bold text-slate-900">
                    {maxSnow.toFixed(2)} in
                  </div>
                </div>
              </div>
            </div>

            <div className="border-t border-slate-200 pt-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Selected Corridor Cell
                </span>
                {activePoint && (
                  <RiskIndicator level={activePoint.risk_level} size="xs" />
                )}
              </div>

              {activePoint ? (
                <div className="mt-2 space-y-2 text-xs">
                  <div className="font-semibold text-slate-900">
                    {activePoint.label} · Mile {activePoint.mile_marker}
                  </div>
                  {activePoint.weather_available ? (
                    <div className="space-y-1.5 rounded-lg border border-slate-200 bg-white p-2.5 font-mono text-[11px]">
                      <div className="flex justify-between">
                        <span className="text-slate-500 font-sans">Condition</span>
                        <span className="font-sans font-medium text-slate-800">
                          {activePoint.condition}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500 font-sans">Wind Speed</span>
                        <span className="font-bold">{activePoint.wind_mph} mph</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500 font-sans">Rainfall</span>
                        <span className="font-bold">{activePoint.rain_in_hr} in/hr</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500 font-sans">Snowfall</span>
                        <span className="font-bold">{activePoint.snow_in_hr} in/hr</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500 font-sans">Temp</span>
                        <span className="font-bold">{activePoint.temp_f}°F</span>
                      </div>
                    </div>
                  ) : (
                    <div className="rounded-lg border border-slate-200 bg-white p-2.5 text-slate-500 italic">
                      Forecast unavailable beyond provider window.
                    </div>
                  )}
                  {activePoint.load_rule_applied && (
                    <div className="rounded-lg border border-amber-300 bg-amber-50 p-2 text-[11px] text-amber-900">
                      <strong>Load Rule:</strong> {activePoint.load_rule_applied}
                    </div>
                  )}
                </div>
              ) : null}
            </div>
          </div>

          <div className="border-t border-slate-200 pt-2.5 text-[11px] text-slate-500">
            Hover or click any corridor node on the heatmap to inspect forecast
            values at <strong>+{hourOffset}h</strong>.
          </div>
        </div>
      </div>
    </section>
  );
}

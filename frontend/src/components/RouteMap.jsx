import { useEffect, useMemo } from "react";
import {
  MapContainer,
  TileLayer,
  Polyline,
  CircleMarker,
  Marker,
  Popup,
  Tooltip,
  useMap,
} from "react-leaflet";
import L from "leaflet";
import { formatDuration, formatMiles } from "../utils/formatters";
import { getRiskStyle, getRouteColor } from "../utils/riskUtils";
import RiskIndicator from "./RiskIndicator";

function createPinIcon(label, bgHex) {
  return L.divIcon({
    className: "",
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    html: `<div style="width:28px;height:28px;border-radius:9999px;background:${bgHex};color:#fff;border:2.5px solid #fff;box-shadow:0 2px 6px rgba(15,23,42,.35);display:flex;align-items:center;justify-content:center;font-weight:700;font-size:12px;">${label}</div>`,
  });
}

const ORIGIN_ICON = createPinIcon("A", "#0f766e");
const DEST_ICON = createPinIcon("B", "#e11d48");

function FitBoundsHandler({ routes, origin, destination }) {
  const map = useMap();

  useEffect(() => {
    const pts = [];
    if (origin?.lat && origin?.lon) pts.push([origin.lat, origin.lon]);
    if (destination?.lat && destination?.lon) pts.push([destination.lat, destination.lon]);
    (routes || []).forEach((r) => {
      (r.geometry || []).forEach((coord) => pts.push(coord));
    });
    if (pts.length >= 2) {
      const bounds = L.latLngBounds(pts);
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 11 });
    }
  }, [map, routes, origin, destination]);

  return null;
}

export default function RouteMap({
  routes,
  origin,
  destination,
  selectedRouteId,
  selectedCheckpointIdx,
  onSelectRoute,
  onSelectCheckpoint,
}) {
  const selectedRoute = useMemo(
    () => routes?.find((r) => r.id === selectedRouteId) || routes?.[0],
    [routes, selectedRouteId]
  );

  if (!routes?.length || !origin || !destination) return null;

  const center = [
    (origin.lat + destination.lat) / 2,
    (origin.lon + destination.lon) / 2,
  ];

  // Render unselected routes first so the active route renders cleanly on top
  const orderedRoutes = [
    ...routes.filter((r) => r.id !== selectedRouteId),
    ...routes.filter((r) => r.id === selectedRouteId),
  ];

  return (
    <section
      id="interactive-map"
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Interactive Multi-Route & Checkpoint Map
          </h2>
          <p className="text-xs text-slate-500">
            Displays all 3 route alternatives, distance & ETA, and risk-coded
            checkpoints for the active route. Click any route or checkpoint for
            weather telemetry.
          </p>
        </div>

        {/* Route summary pills */}
        <div className="flex flex-wrap items-center gap-2">
          {routes.map((route) => {
            const color = getRouteColor(route.id);
            const active = route.id === selectedRouteId;
            return (
              <button
                key={route.id}
                type="button"
                onClick={() => onSelectRoute(route.id)}
                className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs transition-all ${
                  active
                    ? "border-slate-900 bg-slate-900 text-white font-semibold"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: color }}
                />
                <span>{route.name.split(" (")[0]}</span>
                <span className="font-mono opacity-80">
                  {formatMiles(route.distance_miles)} · {formatDuration(route.duration_minutes)}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="relative h-[440px] w-full overflow-hidden rounded-xl border border-slate-200">
        <MapContainer
          center={center}
          zoom={6}
          scrollWheelZoom={true}
          className="h-full w-full"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
          />
          <FitBoundsHandler
            routes={routes}
            origin={origin}
            destination={destination}
          />

          {/* Polylines for all 3 routes */}
          {orderedRoutes.map((route) => {
            const isSelected = route.id === selectedRouteId;
            const color = getRouteColor(route.id);
            return (
              <Polyline
                key={route.id}
                positions={route.geometry}
                pathOptions={{
                  color,
                  weight: isSelected ? 6 : 3.5,
                  opacity: isSelected ? 0.92 : 0.55,
                  dashArray: isSelected ? undefined : "7 5",
                }}
                eventHandlers={{
                  click: () => onSelectRoute(route.id),
                }}
              >
                <Tooltip sticky>
                  <div className="text-xs">
                    <div className="font-bold">{route.name}</div>
                    <div>
                      {formatMiles(route.distance_miles)} ·{" "}
                      {formatDuration(route.duration_minutes)}
                    </div>
                    <div>
                      Severe: {route.risk_summary.severe_miles.toFixed(1)} mi |
                      High: {route.risk_summary.high_miles.toFixed(1)} mi
                    </div>
                  </div>
                </Tooltip>
              </Polyline>
            );
          })}

          {/* Origin and Destination Markers */}
          <Marker position={[origin.lat, origin.lon]} icon={ORIGIN_ICON}>
            <Popup>
              <div className="text-xs space-y-1">
                <div className="font-bold text-teal-800">Origin (Start)</div>
                <div>{origin.display_name}</div>
              </div>
            </Popup>
          </Marker>

          <Marker
            position={[destination.lat, destination.lon]}
            icon={DEST_ICON}
          >
            <Popup>
              <div className="text-xs space-y-1">
                <div className="font-bold text-rose-700">Destination</div>
                <div>{destination.display_name}</div>
              </div>
            </Popup>
          </Marker>

          {/* Checkpoint markers for selected route */}
          {selectedRoute?.checkpoints?.map((cp) => {
            const riskLevel = cp.risk?.overall_risk || "Unknown";
            const style = getRiskStyle(riskLevel);
            const isActiveCp = cp.index === selectedCheckpointIdx;
            const w = cp.weather || {};

            return (
              <CircleMarker
                key={`${selectedRoute.id}-cp-${cp.index}`}
                center={[cp.lat, cp.lon]}
                radius={isActiveCp ? 9 : riskLevel === "No Travel" ? 8 : 6}
                pathOptions={{
                  color: isActiveCp ? "#0f172a" : "#ffffff",
                  weight: isActiveCp ? 2.5 : 1.5,
                  fillColor: style.fill,
                  fillOpacity: 0.95,
                }}
                eventHandlers={{
                  click: () => onSelectCheckpoint(cp.index),
                }}
              >
                <Popup>
                  <div className="min-w-[220px] space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-1.5">
                      <div>
                        <div className="font-bold text-slate-900">
                          {cp.label} ({cp.mile_marker.toFixed(1)} mi)
                        </div>
                        <div className="text-[11px] text-slate-500">
                          ETA: {cp.estimated_arrival_display}
                        </div>
                      </div>
                      <RiskIndicator level={riskLevel} size="xs" />
                    </div>

                    {w.weather_available ? (
                      <div className="grid grid-cols-2 gap-1.5 text-[11px]">
                        <div>
                          <span className="text-slate-500">Wind:</span>{" "}
                          <strong className="font-mono">{w.wind_mph} mph</strong>
                        </div>
                        <div>
                          <span className="text-slate-500">Temp:</span>{" "}
                          <strong className="font-mono">{w.temp_f}°F</strong>
                        </div>
                        <div>
                          <span className="text-slate-500">Rain:</span>{" "}
                          <strong className="font-mono">{w.rain_in_hr} in/hr</strong>
                        </div>
                        <div>
                          <span className="text-slate-500">Snow:</span>{" "}
                          <strong className="font-mono">{w.snow_in_hr} in/hr</strong>
                        </div>
                      </div>
                    ) : (
                      <div className="text-[11px] text-slate-500 italic">
                        Weather forecast unavailable for this timestamp.
                      </div>
                    )}

                    <div className="rounded bg-slate-50 p-1.5 text-[11px] text-slate-700">
                      {cp.risk?.reason}
                    </div>
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}
        </MapContainer>
      </div>

      {/* Color Legend */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-100 bg-slate-50 px-4 py-2.5 text-xs">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-semibold text-slate-700">Risk Legend:</span>
          {["Low", "Moderate", "High", "Severe", "No Travel", "Unknown"].map(
            (lvl) => {
              const st = getRiskStyle(lvl);
              return (
                <span key={lvl} className="inline-flex items-center gap-1.5">
                  <span
                    className="h-2.5 w-2.5 rounded-full border border-white shadow-sm"
                    style={{ backgroundColor: st.fill }}
                  />
                  <span className="text-slate-700">{st.label}</span>
                </span>
              );
            }
          )}
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-semibold text-slate-700">Routes:</span>
          {routes.map((r) => (
            <span key={r.id} className="inline-flex items-center gap-1.5">
              <span
                className="h-1 w-4 rounded-full"
                style={{ backgroundColor: getRouteColor(r.id) }}
              />
              <span className="text-slate-600">{r.name.split(" (")[0]}</span>
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}

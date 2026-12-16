import { AlertTriangle, CheckCircle2, Clock, Route as RouteIcon } from "lucide-react";
import { formatDuration, formatMiles } from "../utils/formatters";
import { getRouteColor } from "../utils/riskUtils";

export default function RouteComparison({
  routes,
  selectedRouteId,
  onSelectRoute,
}) {
  if (!routes?.length) return null;

  return (
    <section id="route-comparison" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Alternative Route Comparison
          </h2>
          <p className="text-xs text-slate-500">
            Click a route card to inspect its checkpoints, risk breakdown, and
            0–48h weather heatmap.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {routes.map((route) => {
          const isSelected = route.id === selectedRouteId;
          const summary = route.risk_summary;
          const routeColor = getRouteColor(route.id);

          return (
            <button
              key={route.id}
              type="button"
              onClick={() => onSelectRoute(route.id)}
              className={`group flex flex-col justify-between rounded-2xl border p-4 text-left transition-all ${
                isSelected
                  ? "border-teal-600 bg-white ring-2 ring-teal-600/20 shadow-md"
                  : "border-slate-200 bg-white hover:border-slate-300 shadow-sm"
              }`}
            >
              <div className="w-full space-y-3">
                {/* Top row: Rank + Route Name + Safety Badge */}
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span
                      className="h-3.5 w-3.5 shrink-0 rounded-full ring-2 ring-white shadow-sm"
                      style={{ backgroundColor: routeColor }}
                    />
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="text-xs font-bold text-slate-400">
                          #{route.rank}
                        </span>
                        <h3 className="text-sm font-bold text-slate-900">
                          {route.name}
                        </h3>
                      </div>
                      <div className="mt-0.5 flex items-center gap-2 text-xs text-slate-500 font-mono">
                        <span className="inline-flex items-center gap-1">
                          <RouteIcon className="h-3 w-3" />
                          {formatMiles(route.distance_miles)}
                        </span>
                        <span>·</span>
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          {formatDuration(route.duration_minutes)}
                        </span>
                      </div>
                    </div>
                  </div>

                  {route.is_recommended && !summary.has_no_travel ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-bold text-teal-800 border border-teal-200">
                      <CheckCircle2 className="h-3 w-3" />
                      Best
                    </span>
                  ) : summary.has_no_travel ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-rose-900 px-2.5 py-0.5 text-[11px] font-bold text-white">
                      <AlertTriangle className="h-3 w-3" />
                      No Travel
                    </span>
                  ) : (
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600">
                      Alternative
                    </span>
                  )}
                </div>

                {/* Strict comparison metrics grid */}
                <div className="grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-2.5 border border-slate-100">
                  <div>
                    <div className="text-[10px] font-medium uppercase tracking-wide text-slate-500">
                      Severe
                    </div>
                    <div
                      className={`font-mono text-sm font-bold ${
                        summary.severe_miles > 0
                          ? "text-red-600"
                          : "text-slate-800"
                      }`}
                    >
                      {summary.severe_miles.toFixed(1)} mi
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-medium uppercase tracking-wide text-slate-500">
                      High Risk
                    </div>
                    <div
                      className={`font-mono text-sm font-bold ${
                        summary.high_miles > 0
                          ? "text-orange-600"
                          : "text-slate-800"
                      }`}
                    >
                      {summary.high_miles.toFixed(1)} mi
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-medium uppercase tracking-wide text-slate-500">
                      Avg Risk
                    </div>
                    <div className="font-mono text-sm font-bold text-slate-800">
                      {summary.average_risk.toFixed(2)}
                    </div>
                  </div>
                </div>

                {/* Peak weather snapshot */}
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
                  <span>
                    Peak Wind:{" "}
                    <strong className="font-mono text-slate-800">
                      {summary.max_wind_mph} mph
                    </strong>
                  </span>
                  <span>
                    Rain:{" "}
                    <strong className="font-mono text-slate-800">
                      {summary.max_rain_in_hr} in/hr
                    </strong>
                  </span>
                  <span>
                    Snow:{" "}
                    <strong className="font-mono text-slate-800">
                      {summary.max_snow_in_hr} in/hr
                    </strong>
                  </span>
                </div>

                {route.unsafe_reason && (
                  <div className="rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-2 text-[11px] leading-snug text-rose-900">
                    <span className="font-bold">Unsafe Flag: </span>
                    {route.unsafe_reason}
                  </div>
                )}
              </div>

              <div className="mt-3 flex w-full items-center justify-between border-t border-slate-100 pt-2.5 text-[11px]">
                <span className="text-slate-500">
                  {route.checkpoints?.length || 0} checkpoints sampled
                </span>
                <span
                  className={`font-semibold ${
                    isSelected
                      ? "text-teal-700"
                      : "text-slate-500 group-hover:text-slate-800"
                  }`}
                >
                  {isSelected ? "Inspecting Route" : "Select to Inspect"}
                </span>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}

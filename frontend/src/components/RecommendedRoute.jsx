import { AlertOctagon, CheckCircle2, Info } from "lucide-react";
import { formatDuration, formatMiles, formatWeight } from "../utils/formatters";
import RiskIndicator from "./RiskIndicator";

export default function RecommendedRoute({
  recommendation,
  routes,
  requestParams,
  onSelectRoute,
}) {
  if (!recommendation || !routes?.length) return null;

  const recRoute =
    routes.find((r) => r.id === recommendation.recommended_route_id) ||
    routes[0];
  const allUnsafe = recommendation.all_routes_unsafe;
  const summary = recRoute.risk_summary;

  return (
    <section
      className={`rounded-2xl border p-5 shadow-sm sm:p-6 ${
        allUnsafe
          ? "border-rose-300 bg-rose-50/80"
          : "border-teal-200 bg-gradient-to-br from-teal-50/90 via-white to-white"
      }`}
    >
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            {allUnsafe ? (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-900 px-3 py-1 text-xs font-bold uppercase tracking-wide text-white">
                <AlertOctagon className="h-3.5 w-3.5" />
                No Safe Route — Do Not Dispatch
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-700 px-3 py-1 text-xs font-bold uppercase tracking-wide text-white">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Recommended Route
              </span>
            )}
            <h2 className="text-lg font-bold text-slate-900">
              {recRoute.name}
            </h2>
            <span className="rounded-lg border border-slate-200 bg-white px-2.5 py-0.5 text-xs font-mono font-medium text-slate-600">
              Load: {formatWeight(requestParams?.load_weight_lbs)}
            </span>
          </div>

          <p className="max-w-3xl text-sm leading-relaxed text-slate-700">
            {recommendation.explanation}
          </p>

          <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px] text-slate-500">
            <Info className="h-3.5 w-3.5 text-slate-400" />
            <span className="font-semibold text-slate-600">Priority Rule:</span>
            <span>
              1. Fewest Severe miles → 2. Fewest High-risk miles → 3. Lowest
              average risk → 4. Shortest travel time
            </span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:shrink-0">
          <div className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5">
            <div className="text-[11px] font-medium text-slate-500">
              Severe Miles
            </div>
            <div className="mt-0.5 font-mono text-base font-bold text-slate-900">
              {summary.severe_miles.toFixed(1)} mi
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5">
            <div className="text-[11px] font-medium text-slate-500">
              High-Risk Miles
            </div>
            <div className="mt-0.5 font-mono text-base font-bold text-slate-900">
              {summary.high_miles.toFixed(1)} mi
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5">
            <div className="text-[11px] font-medium text-slate-500">
              Avg Risk Score
            </div>
            <div className="mt-0.5 font-mono text-base font-bold text-slate-900">
              {summary.average_risk.toFixed(2)} / 5
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5">
            <div className="text-[11px] font-medium text-slate-500">
              Distance / ETA
            </div>
            <div className="mt-0.5 font-mono text-sm font-bold text-slate-900">
              {formatMiles(recRoute.distance_miles)} ·{" "}
              {formatDuration(recRoute.duration_minutes)}
            </div>
          </div>
        </div>
      </div>

      {summary.has_no_travel && summary.safety_warnings?.length > 0 && (
        <div className="mt-4 rounded-xl border border-rose-300 bg-rose-100/70 p-3 text-xs text-rose-950">
          <div className="mb-1 font-bold">Triggered No-Travel Alerts:</div>
          <ul className="list-disc space-y-0.5 pl-4">
            {summary.safety_warnings.slice(0, 4).map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-3 flex items-center justify-between border-t border-slate-200/70 pt-3">
        <div className="flex items-center gap-2 text-xs text-slate-600">
          <span>Max Corridor Wind:</span>
          <span className="font-mono font-semibold text-slate-900">
            {summary.max_wind_mph} mph
          </span>
          <span className="text-slate-300">|</span>
          <span>Status:</span>
          <RiskIndicator
            level={
              summary.has_no_travel
                ? "No Travel"
                : summary.severe_checkpoints > 0
                ? "Severe"
                : summary.high_checkpoints > 0
                ? "High"
                : summary.moderate_checkpoints > 0
                ? "Moderate"
                : "Low"
            }
          />
        </div>
        <button
          type="button"
          onClick={() => onSelectRoute(recRoute.id)}
          className="text-xs font-semibold text-teal-700 hover:text-teal-900"
        >
          Inspect on Map & Heatmap →
        </button>
      </div>
    </section>
  );
}

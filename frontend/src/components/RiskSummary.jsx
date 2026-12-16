import { getRiskStyle } from "../utils/riskUtils";

const BUCKETS = [
  { key: "low", label: "Low", milesKey: "low_miles", countKey: "low_checkpoints" },
  { key: "moderate", label: "Moderate", milesKey: "moderate_miles", countKey: "moderate_checkpoints" },
  { key: "high", label: "High", milesKey: "high_miles", countKey: "high_checkpoints" },
  { key: "severe", label: "Severe", milesKey: "severe_miles", countKey: "severe_checkpoints" },
  { key: "no_travel", label: "No Travel", milesKey: "no_travel_miles", countKey: "no_travel_checkpoints" },
  { key: "unknown", label: "Unknown", milesKey: "unknown_miles", countKey: "unknown_checkpoints" },
];

export default function RiskSummary({ route }) {
  if (!route) return null;
  const summary = route.risk_summary;
  const totalMiles = Math.max(1, route.distance_miles || 1);

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Risk Distribution — {route.name}
          </h3>
          <p className="text-xs text-slate-500">
            Segment mileage weighted across {route.checkpoints?.length || 0} route checkpoints
          </p>
        </div>
        <div className="text-xs font-mono text-slate-600">
          Average Risk Score:{" "}
          <strong className="text-slate-900">{summary.average_risk.toFixed(2)}</strong> / 5.00
        </div>
      </div>

      {/* Stacked proportion bar */}
      <div className="mb-4 flex h-3 w-full overflow-hidden rounded-full bg-slate-100">
        {BUCKETS.map((b) => {
          const miles = summary[b.milesKey] || 0;
          if (miles <= 0) return null;
          const pct = (miles / totalMiles) * 100;
          const style = getRiskStyle(b.label);
          return (
            <div
              key={b.key}
              style={{ width: `${pct}%` }}
              className={`${style.barClass} transition-all`}
              title={`${style.label}: ${miles.toFixed(1)} mi (${pct.toFixed(0)}%)`}
            />
          );
        })}
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
        {BUCKETS.map((b) => {
          const miles = summary[b.milesKey] || 0;
          const count = summary[b.countKey] || 0;
          const style = getRiskStyle(b.label);
          return (
            <div
              key={b.key}
              className="rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2"
            >
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <span className={`h-2 w-2 rounded-full ${style.dotClass}`} />
                {style.label}
              </div>
              <div className="mt-1 font-mono text-sm font-bold text-slate-900">
                {miles.toFixed(1)} mi
              </div>
              <div className="text-[11px] text-slate-500">
                {count} checkpoint{count === 1 ? "" : "s"}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

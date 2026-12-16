import { useMemo, useState } from "react";
import RiskIndicator from "./RiskIndicator";

const FILTER_OPTIONS = ["All", "No Travel", "Severe", "High", "Moderate", "Low", "Unknown"];

export default function CheckpointTable({
  route,
  selectedCheckpointIdx,
  onSelectCheckpoint,
}) {
  const [riskFilter, setRiskFilter] = useState("All");

  const checkpoints = route?.checkpoints || [];

  const filtered = useMemo(() => {
    if (riskFilter === "All") return checkpoints;
    return checkpoints.filter(
      (cp) => (cp.risk?.overall_risk || "Unknown") === riskFilter
    );
  }, [checkpoints, riskFilter]);

  if (!route) return null;

  return (
    <section
      id="checkpoint-table"
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Checkpoint Weather & Risk Breakdown — {route.name}
          </h2>
          <p className="text-xs text-slate-500">
            Forecast values aligned to each checkpoint&apos;s estimated arrival
            time. Click a row to highlight on the map.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {FILTER_OPTIONS.map((lvl) => (
            <button
              key={lvl}
              type="button"
              onClick={() => setRiskFilter(lvl)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                riskFilter === lvl
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100"
              }`}
            >
              {lvl}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-3.5 py-3">Checkpoint</th>
              <th className="px-3.5 py-3">ETA (UTC)</th>
              <th className="px-3.5 py-3">Coordinates</th>
              <th className="px-3.5 py-3">Wind</th>
              <th className="px-3.5 py-3">Rain</th>
              <th className="px-3.5 py-3">Snow</th>
              <th className="px-3.5 py-3">Temp</th>
              <th className="px-3.5 py-3">Risk</th>
              <th className="px-3.5 py-3">Condition / Rule</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {filtered.length === 0 ? (
              <tr>
                <td
                  colSpan={9}
                  className="px-4 py-8 text-center text-slate-500"
                >
                  No checkpoints match the selected &ldquo;{riskFilter}&rdquo; filter.
                </td>
              </tr>
            ) : (
              filtered.map((cp) => {
                const w = cp.weather || {};
                const r = cp.risk || {};
                const active = cp.index === selectedCheckpointIdx;
                return (
                  <tr
                    key={cp.index}
                    onClick={() => onSelectCheckpoint(cp.index)}
                    className={`cursor-pointer transition-colors ${
                      active ? "bg-teal-50/80" : "hover:bg-slate-50"
                    }`}
                  >
                    <td className="px-3.5 py-3 font-medium text-slate-900 whitespace-nowrap">
                      <div>{cp.label}</div>
                      <div className="font-mono text-[11px] text-slate-500">
                        {cp.mile_marker.toFixed(1)} mi ({cp.segment_miles.toFixed(1)} mi seg)
                      </div>
                    </td>
                    <td className="px-3.5 py-3 font-mono text-[11px] text-slate-700 whitespace-nowrap">
                      <div>{cp.estimated_arrival_display}</div>
                      <div className="text-slate-400">+{cp.cumulative_minutes} min</div>
                    </td>
                    <td className="px-3.5 py-3 font-mono text-[11px] text-slate-500 whitespace-nowrap">
                      {cp.lat.toFixed(3)}, {cp.lon.toFixed(3)}
                    </td>
                    <td className="px-3.5 py-3 font-mono font-semibold text-slate-800 whitespace-nowrap">
                      {w.weather_available ? `${w.wind_mph} mph` : "—"}
                    </td>
                    <td className="px-3.5 py-3 font-mono text-slate-700 whitespace-nowrap">
                      {w.weather_available ? `${w.rain_in_hr} in/hr` : "—"}
                    </td>
                    <td className="px-3.5 py-3 font-mono text-slate-700 whitespace-nowrap">
                      {w.weather_available ? `${w.snow_in_hr} in/hr` : "—"}
                    </td>
                    <td className="px-3.5 py-3 font-mono text-slate-700 whitespace-nowrap">
                      {w.weather_available && w.temp_f !== null ? `${w.temp_f}°F` : "—"}
                    </td>
                    <td className="px-3.5 py-3 whitespace-nowrap">
                      <RiskIndicator level={r.overall_risk} size="xs" />
                    </td>
                    <td className="px-3.5 py-3 max-w-xs text-slate-600">
                      <div className="font-medium text-slate-800">
                        {w.condition || "Unavailable"}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {r.load_rule_applied ? (
                          <span className="font-semibold text-rose-700">
                            {r.load_rule_applied}
                          </span>
                        ) : (
                          r.reason
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

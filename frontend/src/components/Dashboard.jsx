import { useMemo, useState } from "react";
import { AlertCircle, CloudRain, ShieldAlert, Truck, Wind, Snowflake } from "lucide-react";
import { planTruckRoutes } from "../services/api";
import { getDefaultDepartureTime, getTodayIsoDate } from "../utils/formatters";
import Header from "./Header";
import RoutePlanningForm from "./RoutePlanningForm";
import RecommendedRoute from "./RecommendedRoute";
import RouteComparison from "./RouteComparison";
import RiskSummary from "./RiskSummary";
import RouteMap from "./RouteMap";
import WeatherHeatmap from "./WeatherHeatmap";
import CheckpointTable from "./CheckpointTable";

export default function Dashboard() {
  const [formData, setFormData] = useState({
    origin: "Chicago, IL",
    destination: "Des Moines, IA",
    departure_date: getTodayIsoDate(),
    departure_time: getDefaultDepartureTime(),
    load_weight_lbs: 38000,
    checkpoint_interval_miles: 25,
  });

  const [result, setResult] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [selectedCheckpointIdx, setSelectedCheckpointIdx] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleFieldChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleApplyPreset = (preset) => {
    setFormData((prev) => ({
      ...prev,
      origin: preset.origin,
      destination: preset.destination,
      load_weight_lbs: preset.load_weight_lbs,
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSelectedCheckpointIdx(null);

    try {
      const payload = await planTruckRoutes(formData);
      setResult(payload);
      setSelectedRouteId(
        payload.recommendation?.recommended_route_id ||
          payload.routes?.[0]?.id ||
          null
      );
    } catch (err) {
      setError(err.message || "Unable to calculate routes at this time.");
    } finally {
      setLoading(false);
    }
  };

  const selectedRoute = useMemo(() => {
    if (!result?.routes?.length) return null;
    return (
      result.routes.find((r) => r.id === selectedRouteId) || result.routes[0]
    );
  }, [result, selectedRouteId]);

  const handleSelectRoute = (routeId) => {
    setSelectedRouteId(routeId);
    setSelectedCheckpointIdx(null);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Header dataSources={result?.data_sources} hasResults={Boolean(result)} />

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        <RoutePlanningForm
          formData={formData}
          onChange={handleFieldChange}
          onSubmit={handleSubmit}
          onApplyPreset={handleApplyPreset}
          loading={loading}
        />

        {error && (
          <div
            role="alert"
            className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900 shadow-sm"
          >
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
            <div>
              <div className="font-semibold">Route Analysis Failed</div>
              <div className="mt-0.5 text-rose-800">{error}</div>
            </div>
          </div>
        )}

        {result?.warnings?.length > 0 && (
          <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
            <div className="mb-1 flex items-center gap-1.5 font-semibold">
              <ShieldAlert className="h-4 w-4 text-amber-700" />
              Data & Forecast Advisories
            </div>
            <ul className="list-disc space-y-0.5 pl-5">
              {result.warnings.map((w, idx) => (
                <li key={idx}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        {loading && !result && (
          <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center shadow-sm">
            <div className="mx-auto mb-3 h-8 w-8 animate-spin rounded-full border-2 border-teal-700 border-t-transparent" />
            <div className="text-sm font-semibold text-slate-800">
              Geocoding locations, generating 3 routes, and querying arrival-time
              weather forecasts...
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Evaluating wind, rain, snow, and load-weight restrictions across
              checkpoints.
            </p>
          </div>
        )}

        {!loading && !result && !error && (
          <section className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center shadow-sm">
            <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
              <Truck className="h-6 w-6" />
            </div>
            <h3 className="text-base font-semibold text-slate-900">
              Ready to Evaluate Weather-Safe Freight Corridors
            </h3>
            <p className="mx-auto mt-1.5 max-w-2xl text-xs leading-relaxed text-slate-500">
              Enter your origin, destination, departure time, truck load weight,
              and sampling interval above, then click{" "}
              <strong className="text-slate-700">
                Calculate & Compare Routes
              </strong>
              . We retrieve 3 drivable alternatives and evaluate forecast
              weather at every checkpoint&apos;s exact arrival time.
            </p>

            <div className="mx-auto mt-6 grid max-w-3xl grid-cols-1 gap-3 text-left sm:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                  <Wind className="h-4 w-4 text-teal-700" />
                  Load-Aware Wind Rules
                </div>
                <p className="mt-1 text-[11px] text-slate-500">
                  Escalates 35–44 mph winds to Severe above 40,000 lbs and
                  45–54 mph winds to No Travel above 30,000 lbs.
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                  <CloudRain className="h-4 w-4 text-indigo-600" />
                  <Snowflake className="h-4 w-4 text-sky-600" />
                  ETA-Synced Forecasts
                </div>
                <p className="mt-1 text-[11px] text-slate-500">
                  Matches each milepost&apos;s weather to the truck&apos;s
                  estimated arrival hour, not static current weather.
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                  <ShieldAlert className="h-4 w-4 text-amber-600" />
                  0–48h Corridor Heatmap
                </div>
                <p className="mt-1 text-[11px] text-slate-500">
                  Interactive timeline slider reveals shifting weather risks and
                  estimated truck progress for 48 hours.
                </p>
              </div>
            </div>
          </section>
        )}

        {result && (
          <>
            <RecommendedRoute
              recommendation={result.recommendation}
              routes={result.routes}
              requestParams={result.request_params}
              onSelectRoute={handleSelectRoute}
            />

            <RouteComparison
              routes={result.routes}
              selectedRouteId={selectedRoute?.id}
              onSelectRoute={handleSelectRoute}
            />

            <RiskSummary route={selectedRoute} />

            <RouteMap
              routes={result.routes}
              origin={result.origin}
              destination={result.destination}
              selectedRouteId={selectedRoute?.id}
              selectedCheckpointIdx={selectedCheckpointIdx}
              onSelectRoute={handleSelectRoute}
              onSelectCheckpoint={setSelectedCheckpointIdx}
            />

            <WeatherHeatmap
              routes={result.routes}
              heatmapByRoute={result.heatmap}
              selectedRouteId={selectedRoute?.id}
              onSelectRoute={handleSelectRoute}
            />

            <CheckpointTable
              route={selectedRoute}
              selectedCheckpointIdx={selectedCheckpointIdx}
              onSelectCheckpoint={setSelectedCheckpointIdx}
            />
          </>
        )}
      </main>
    </div>
  );
}

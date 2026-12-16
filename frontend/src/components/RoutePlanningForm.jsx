import { Calendar, Clock, MapPin, Scale, Compass, Loader2 } from "lucide-react";

const PRESET_TRIPS = [
  {
    label: "Chicago → Des Moines",
    origin: "Chicago, IL",
    destination: "Des Moines, IA",
    load_weight_lbs: 38000,
  },
  {
    label: "Denver → Cheyenne",
    origin: "Denver, CO",
    destination: "Cheyenne, WY",
    load_weight_lbs: 44000,
  },
  {
    label: "Dallas → Oklahoma City",
    origin: "Dallas, TX",
    destination: "Oklahoma City, OK",
    load_weight_lbs: 32000,
  },
];

export default function RoutePlanningForm({
  formData,
  onChange,
  onSubmit,
  onApplyPreset,
  loading,
}) {
  const handleField = (field) => (e) => {
    const value =
      field === "load_weight_lbs" || field === "checkpoint_interval_miles"
        ? Number(e.target.value)
        : e.target.value;
    onChange(field, value);
  };

  return (
    <section
      id="planner-form"
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Trip Parameters & Load Profile
          </h2>
          <p className="text-xs text-slate-500">
            Generates 3 alternative corridors and evaluates weather at each
            checkpoint&apos;s estimated arrival time.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-medium text-slate-400 mr-1">
            Quick Fill:
          </span>
          {PRESET_TRIPS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              disabled={loading}
              onClick={() => onApplyPreset(preset)}
              className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 hover:border-slate-300 disabled:opacity-50 transition-colors"
            >
              {preset.label}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={onSubmit} className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="lg:col-span-2">
          <label
            htmlFor="origin-input"
            className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700"
          >
            <MapPin className="h-3.5 w-3.5 text-teal-700" />
            Origin Location
          </label>
          <input
            id="origin-input"
            type="text"
            required
            placeholder="City, State or lat, lon"
            value={formData.origin}
            onChange={handleField("origin")}
            className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
          />
        </div>

        <div className="lg:col-span-2">
          <label
            htmlFor="destination-input"
            className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700"
          >
            <MapPin className="h-3.5 w-3.5 text-rose-600" />
            Destination Location
          </label>
          <input
            id="destination-input"
            type="text"
            required
            placeholder="City, State or lat, lon"
            value={formData.destination}
            onChange={handleField("destination")}
            className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
          />
        </div>

        <div>
          <label
            htmlFor="departure-date"
            className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700"
          >
            <Calendar className="h-3.5 w-3.5 text-slate-500" />
            Departure Date
          </label>
          <input
            id="departure-date"
            type="date"
            required
            value={formData.departure_date}
            onChange={handleField("departure_date")}
            className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
          />
        </div>

        <div>
          <label
            htmlFor="departure-time"
            className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700"
          >
            <Clock className="h-3.5 w-3.5 text-slate-500" />
            Departure Time (UTC)
          </label>
          <input
            id="departure-time"
            type="time"
            required
            value={formData.departure_time}
            onChange={handleField("departure_time")}
            className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
          />
        </div>

        <div className="lg:col-span-2">
          <label
            htmlFor="load-weight"
            className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700"
          >
            <Scale className="h-3.5 w-3.5 text-slate-500" />
            Truck Load Weight (lbs)
          </label>
          <div className="relative">
            <input
              id="load-weight"
              type="number"
              min={1}
              max={200000}
              step={500}
              required
              value={formData.load_weight_lbs}
              onChange={handleField("load_weight_lbs")}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 pr-12 text-sm font-mono text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
            />
            <span className="pointer-events-none absolute right-3.5 top-1/2 -translate-y-1/2 text-xs font-medium text-slate-400">
              lbs
            </span>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            {formData.load_weight_lbs > 40000
              ? "Heavy load (>40k): 35–44 mph wind escalates to Severe; 45+ mph = No Travel"
              : formData.load_weight_lbs > 30000
              ? "Mid-heavy load (>30k): 45–54 mph wind escalates to No Travel"
              : "Standard load (≤30k): Standard wind thresholds apply"}
          </p>
        </div>

        <div className="lg:col-span-2">
          <label
            htmlFor="checkpoint-interval"
            className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700"
          >
            <Compass className="h-3.5 w-3.5 text-slate-500" />
            Checkpoint Sampling Interval
          </label>
          <div className="grid grid-cols-3 gap-2">
            {[10, 25, 50].map((interval) => {
              const active = Number(formData.checkpoint_interval_miles) === interval;
              return (
                <button
                  key={interval}
                  type="button"
                  onClick={() => onChange("checkpoint_interval_miles", interval)}
                  className={`rounded-xl border py-2.5 text-xs font-semibold transition-colors ${
                    active
                      ? "border-teal-700 bg-teal-700 text-white shadow-sm"
                      : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {interval} miles
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex items-end sm:col-span-2 lg:col-span-2">
          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-teal-800 focus:outline-none focus:ring-2 focus:ring-teal-600/30 disabled:cursor-not-allowed disabled:opacity-60 transition-colors"
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Analyzing 3 Routes & Forecasts...
              </>
            ) : (
              "Calculate & Compare Routes"
            )}
          </button>
        </div>
      </form>
    </section>
  );
}

import { Navigation, ShieldCheck, Layers } from "lucide-react";

export default function Header({ dataSources, hasResults }) {
  const isMocked =
    dataSources &&
    (dataSources.routing?.includes("mock") ||
      dataSources.weather?.includes("mock") ||
      dataSources.geocoding?.includes("mock"));

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-700 text-white shadow-sm">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-bold tracking-tight text-slate-900 sm:text-lg">
                Spotter RouteShield
              </h1>
              <span className="rounded-md bg-teal-50 px-2 py-0.5 text-[11px] font-semibold text-teal-800 border border-teal-200">
                Freight Weather Intelligence
              </span>
            </div>
            <p className="text-xs text-slate-500">
              Load-aware, ETA-synchronized truck route optimization
            </p>
          </div>
        </div>

        <nav className="flex items-center gap-2 text-xs font-medium text-slate-600 sm:gap-4">
          <a
            href="#planner-form"
            className="rounded-lg px-2.5 py-1.5 hover:bg-slate-100 hover:text-slate-900 transition-colors"
          >
            Route Planner
          </a>
          {hasResults && (
            <>
              <a
                href="#route-comparison"
                className="rounded-lg px-2.5 py-1.5 hover:bg-slate-100 hover:text-slate-900 transition-colors"
              >
                Comparison
              </a>
              <a
                href="#interactive-map"
                className="rounded-lg px-2.5 py-1.5 hover:bg-slate-100 hover:text-slate-900 transition-colors"
              >
                Route Map
              </a>
              <a
                href="#weather-heatmap"
                className="rounded-lg px-2.5 py-1.5 hover:bg-slate-100 hover:text-slate-900 transition-colors"
              >
                0–48h Heatmap
              </a>
              <a
                href="#checkpoint-table"
                className="rounded-lg px-2.5 py-1.5 hover:bg-slate-100 hover:text-slate-900 transition-colors"
              >
                Checkpoints
              </a>
            </>
          )}
          {dataSources && (
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${
                isMocked
                  ? "border-amber-200 bg-amber-50 text-amber-800"
                  : "border-emerald-200 bg-emerald-50 text-emerald-700"
              }`}
              title="Indicates whether live OSRM/Open-Meteo/Nominatim APIs or fallback simulation provided data"
            >
              {isMocked ? (
                <Layers className="h-3.5 w-3.5" />
              ) : (
                <Navigation className="h-3.5 w-3.5" />
              )}
              {isMocked ? "Fallback Active" : "Live APIs"}
            </span>
          )}
        </nav>
      </div>
    </header>
  );
}

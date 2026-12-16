import { Play, Pause, RotateCcw } from "lucide-react";

export default function ForecastSlider({
  hourOffset,
  onChangeHour,
  isPlaying,
  onTogglePlay,
  timestampDisplay,
  truckMile,
  totalMiles,
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onTogglePlay}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 transition-colors"
          >
            {isPlaying ? (
              <>
                <Pause className="h-3.5 w-3.5" /> Pause
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" /> Play 48h
              </>
            )}
          </button>
          <button
            type="button"
            onClick={() => onChangeHour(0)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            title="Reset to departure time (+0h)"
          >
            <RotateCcw className="h-3.5 w-3.5" /> +0h
          </button>

          <div className="ml-1 flex items-center gap-1">
            {[-6, -1, 1, 6].map((delta) => (
              <button
                key={delta}
                type="button"
                onClick={() =>
                  onChangeHour(Math.max(0, Math.min(48, hourOffset + delta)))
                }
                className="rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-mono font-medium text-slate-700 hover:bg-slate-100"
              >
                {delta > 0 ? `+${delta}h` : `${delta}h`}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <div className="rounded-lg border border-slate-200 bg-white px-3 py-1 font-mono">
            <span className="text-slate-500">Forecast: </span>
            <strong className="text-teal-800">+{hourOffset}h</strong>{" "}
            <span className="text-slate-600">({timestampDisplay})</span>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white px-3 py-1 font-mono">
            <span className="text-slate-500">Est. Truck Pos: </span>
            <strong className="text-slate-900">
              Mile {truckMile?.toFixed(1) || "0.0"}
            </strong>{" "}
            <span className="text-slate-400">
              / {totalMiles?.toFixed(1) || "0.0"} mi
            </span>
          </div>
        </div>
      </div>

      <div className="space-y-1.5">
        <input
          type="range"
          min={0}
          max={48}
          step={1}
          value={hourOffset}
          onChange={(e) => onChangeHour(Number(e.target.value))}
          aria-label="Forecast time slider from 0 to 48 hours"
          className="forecast-slider w-full cursor-pointer"
        />
        <div className="flex justify-between font-mono text-[11px] text-slate-500">
          <span>+0h (Departure)</span>
          <span>+12h</span>
          <span>+24h</span>
          <span>+36h</span>
          <span>+48h</span>
        </div>
      </div>
    </div>
  );
}

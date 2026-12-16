export const RISK_CONFIG = {
  Low: {
    label: "Low",
    color: "#16a34a",
    fill: "#22c55e",
    bgClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
    dotClass: "bg-emerald-500",
    barClass: "bg-emerald-500",
    score: 1,
  },
  Moderate: {
    label: "Moderate",
    color: "#ca8a04",
    fill: "#eab308",
    bgClass: "bg-amber-50 text-amber-800 border-amber-200",
    dotClass: "bg-amber-500",
    barClass: "bg-amber-500",
    score: 2,
  },
  High: {
    label: "High",
    color: "#ea580c",
    fill: "#f97316",
    bgClass: "bg-orange-50 text-orange-800 border-orange-200",
    dotClass: "bg-orange-500",
    barClass: "bg-orange-500",
    score: 3,
  },
  Severe: {
    label: "Severe",
    color: "#dc2626",
    fill: "#ef4444",
    bgClass: "bg-red-50 text-red-700 border-red-200",
    dotClass: "bg-red-500",
    barClass: "bg-red-600",
    score: 4,
  },
  "No Travel": {
    label: "No Travel",
    color: "#7f1d1d",
    fill: "#991b1b",
    bgClass: "bg-rose-950 text-rose-50 border-rose-900",
    dotClass: "bg-rose-900",
    barClass: "bg-rose-900",
    score: 5,
  },
  Unknown: {
    label: "Unavailable",
    color: "#64748b",
    fill: "#94a3b8",
    bgClass: "bg-slate-100 text-slate-600 border-slate-200",
    dotClass: "bg-slate-400",
    barClass: "bg-slate-400",
    score: null,
  },
};

export function getRiskStyle(level) {
  return RISK_CONFIG[level] || RISK_CONFIG.Unknown;
}

export const ROUTE_COLORS = {
  "route-1": "#0f766e", // Teal 700
  "route-2": "#4f46e5", // Indigo 600
  "route-3": "#d97706", // Amber 600
};

export function getRouteColor(routeId) {
  return ROUTE_COLORS[routeId] || "#0284c7";
}

export function getHeatmapMetricColor(point, metric) {
  if (!point || !point.weather_available) {
    return "rgba(148, 163, 184, 0.45)";
  }

  if (metric === "risk") {
    const score = point.risk_score || 1;
    const map = {
      1: "rgba(34, 197, 94, 0.72)",
      2: "rgba(234, 179, 8, 0.78)",
      3: "rgba(249, 115, 22, 0.84)",
      4: "rgba(239, 68, 68, 0.88)",
      5: "rgba(127, 29, 29, 0.94)",
    };
    return map[score] || map[1];
  }

  if (metric === "wind") {
    const w = Number(point.wind_mph || 0);
    if (w >= 55) return "rgba(127, 29, 29, 0.94)";
    if (w >= 45) return "rgba(239, 68, 68, 0.88)";
    if (w >= 35) return "rgba(249, 115, 22, 0.84)";
    if (w >= 25) return "rgba(234, 179, 8, 0.78)";
    return "rgba(16, 185, 129, 0.68)";
  }

  if (metric === "rain") {
    const r = Number(point.rain_in_hr || 0);
    if (r > 1.0) return "rgba(88, 28, 135, 0.92)";
    if (r > 0.5) return "rgba(220, 38, 38, 0.86)";
    if (r > 0.25) return "rgba(249, 115, 22, 0.82)";
    if (r >= 0.1) return "rgba(59, 130, 246, 0.78)";
    return "rgba(148, 163, 184, 0.40)";
  }

  if (metric === "snow") {
    const s = Number(point.snow_in_hr || 0);
    if (s > 3.0) return "rgba(127, 29, 29, 0.94)";
    if (s > 2.0) return "rgba(190, 24, 93, 0.86)";
    if (s > 1.0) return "rgba(124, 58, 237, 0.82)";
    if (s >= 0.5) return "rgba(56, 189, 248, 0.78)";
    return "rgba(148, 163, 184, 0.40)";
  }

  return "rgba(34, 197, 94, 0.7)";
}

export function formatDuration(minutes) {
  if (minutes === null || minutes === undefined || Number.isNaN(minutes)) {
    return "—";
  }
  const total = Math.max(0, Math.round(Number(minutes)));
  const hrs = Math.floor(total / 60);
  const mins = total % 60;
  if (hrs === 0) return `${mins}m`;
  return `${hrs}h ${mins}m`;
}

export function formatMiles(miles) {
  if (miles === null || miles === undefined || Number.isNaN(miles)) {
    return "—";
  }
  return `${Number(miles).toFixed(1)} mi`;
}

export function formatWeight(lbs) {
  if (lbs === null || lbs === undefined || Number.isNaN(lbs)) {
    return "—";
  }
  return `${Number(lbs).toLocaleString()} lbs`;
}

export function getTodayIsoDate() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function getDefaultDepartureTime() {
  const now = new Date();
  const hh = String((now.getHours() + 1) % 24).padStart(2, "0");
  return `${hh}:00`;
}

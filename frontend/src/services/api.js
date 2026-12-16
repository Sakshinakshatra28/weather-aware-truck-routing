const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "/api";

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const detailMessage = data?.details
      ? Object.entries(data.details)
          .map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(", ") : msgs}`)
          .join(" | ")
      : null;
    const message =
      detailMessage ||
      data?.error ||
      `Request failed with HTTP ${response.status}`;
    const error = new Error(message);
    error.status = response.status;
    error.code = data?.code || "API_ERROR";
    error.details = data?.details || null;
    throw error;
  }

  return data;
}

export function fetchHealth() {
  return requestJson("/health/");
}

export function planTruckRoutes(payload) {
  return requestJson("/plan-route/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function calculateCheckpointRisk(payload) {
  return requestJson("/risk/calculate/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

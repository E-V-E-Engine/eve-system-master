// api/client.js
//
// FIXED: API_BASE is dynamically set to the current browser's origin so that
// accessing the EVE system via IP address on a phone automatically routes
// API calls to that same IP, avoiding "Failed to Fetch" and CORS errors.

const configuredUrl = import.meta.env.VITE_API_URL;
const API_BASE = (typeof window !== "undefined" && window.location.origin) 
  ? window.location.origin 
  : (configuredUrl || "http://parvathy.local");

export async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let message = "API error";
    try {
      const err = await res.json();
      message = err.detail || err.message || message;
    } catch (_) { }
    throw new Error(message);
  }

  // Handle empty responses (logout / 204)
  if (res.status === 204) return null;

  return res.json();
}
// Address -> {lat, lon, label, provider} via OpenStreetMap Nominatim.
// (The U.S. Census geocoder blocks browser requests with CORS, so it can't be used from a static page.)
// Nominatim's usage policy allows light use (max ~1 request/second); if traffic grows, switch to a keyed provider.
const NOMINATIM = "https://nominatim.openstreetmap.org/search?format=jsonv2&countrycodes=us&limit=1&q=";

// Returns a hit, null when nothing matches, or {error: "unavailable"} when the service fails or throttles.
export async function geocodeAddress(q, fetchFn = fetch.bind(window)) {
  try {
    const r = await fetchFn(NOMINATIM + encodeURIComponent(q), { headers: { Accept: "application/json" } });
    if (!r.ok) return { error: "unavailable" };
    const m = (await r.json())?.[0];
    return m ? { lat: Number(m.lat), lon: Number(m.lon), label: m.display_name, provider: "OpenStreetMap" } : null;
  } catch {
    return { error: "unavailable" };
  }
}

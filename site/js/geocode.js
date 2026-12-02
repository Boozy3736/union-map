// Address -> {lat, lon, label, provider}. U.S. Census first, then OpenStreetMap Nominatim.
const CENSUS = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?benchmark=Public_AR_Current&format=json&address=";
const NOMINATIM = "https://nominatim.openstreetmap.org/search?format=jsonv2&countrycodes=us&limit=1&q=";

async function census(q, fetchFn) {
  const r = await fetchFn(CENSUS + encodeURIComponent(q));
  if (!r.ok) return null;
  const m = (await r.json())?.result?.addressMatches?.[0];
  return m ? { lat: m.coordinates.y, lon: m.coordinates.x, label: m.matchedAddress, provider: "U.S. Census" } : null;
}

async function nominatim(q, fetchFn) {
  const r = await fetchFn(NOMINATIM + encodeURIComponent(q), { headers: { Accept: "application/json" } });
  if (!r.ok) return null;
  const m = (await r.json())?.[0];
  return m ? { lat: Number(m.lat), lon: Number(m.lon), label: m.display_name, provider: "OpenStreetMap" } : null;
}

export async function geocodeAddress(q, fetchFn = fetch.bind(window)) {
  for (const provider of [census, nominatim]) {
    try {
      const hit = await provider(q, fetchFn);
      if (hit) return hit;
    } catch {
      // network/CORS failure: try the next provider
    }
  }
  return null;
}

// Per-county IDOL rate files, loaded on demand.
// load() returns the county data, null when IDOL lists no schedule for that county,
// or {error: "unavailable"} when the file couldn't be loaded (not cached, so a retry can succeed).
export function createRatesLoader(fetchJson) {
  const cache = new Map();
  return {
    async load(county, index) {
      if (!index) return { error: "unavailable" };
      if (!index.counties?.[county]) return null;
      if (cache.has(county)) return cache.get(county);
      try {
        const data = await fetchJson(`data/rates/${encodeURIComponent(county)}.json`);
        cache.set(county, data);
        return data;
      } catch {
        return { error: "unavailable" };
      }
    },
  };
}

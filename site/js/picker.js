// Which unions to show. Priority: ?unions= in the URL, then the viewer's saved choice, then the defaults (or all).

export function pickUnions({ param, stored, all, defaults = all }) {
  const keep = (keys) => all.filter((k) => keys.includes(k));
  if (param) {
    const fromUrl = keep(param.split(",").map((s) => s.trim().toUpperCase()));
    if (fromUrl.length) return fromUrl;
  }
  if (stored) {
    try {
      const saved = JSON.parse(stored);
      if (Array.isArray(saved)) {
        const kept = keep(saved);
        if (kept.length || !saved.length) return kept; // a saved choice made only of retired keys falls back to defaults
      }
    } catch {
      // ignore a corrupt saved value
    }
  }
  return [...defaults];
}

export function pickerLabel(selected, unions) {
  if (!selected.length) return "None selected";
  if (selected.length === unions.length) return `All (${unions.length})`;
  if (selected.length === 1) return unions.find((u) => u.key === selected[0])?.name || selected[0];
  return `${selected.length} of ${unions.length} selected`;
}

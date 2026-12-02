# Spot checks — 2026-12-02

I ran these through the page's own lookup code (`site/js/lookup.js`) against the generated data. Some also ran end to end through the address search in the browser pane: Moline, Geneseo, Edwardsville and Indianapolis.

**Codes:**
- Confidence: C = Confirmed, L = Likely, U = Unknown.
- Rates: "single" = one rate applies. "split" = every region's rate is shown.

| Place | County | Mode | Operating Engineers | Laborers | Carpenters | Cement Masons | IL rates |
|---|---|---|---|---|---|---|---|
| Moline City Hall | Rock Island IL | both | 150 D8 (C) | 309 (C) | 4 (C) | 18/544 (L) | single, all four |
| Davenport | Scott IA | both | 150 D8 (C) | 309 (C) | 4 (C) | 18/544 (L) | Iowa note |
| Mississippi mid-river by Moline | Rock Island IL (via the 500 m snap) | both | same as Moline | | | | |
| Galesburg | Knox IL | building | 649 (C) | 538 (C) | 237 (C) | 18/12 (C) | single |
| Galesburg | Knox IL | highway | 649 (C) | 538 (C) | 237 (C) | **18/206** (C) | single |
| Geneseo | Henry IL | both | 150 D8 (C) | 538 (C) | 4 (C) | Unknown → Local 18 | OE **split E/W** (within 1 mile of the line) |
| Kewanee | Henry IL | both | 649 (C) | 538 (C) | 4 (C) | Unknown → Local 18 | OE single **E** |
| East Peoria | Tazewell IL | both | 649 (C) | **165** (L) | 237 (C) | 18/12 (C) | Laborer split NW/SE (near city edge) |
| Edwardsville | Madison IL | both | 520 (C) | **split 44/218/338/397/670** | 664 (C) | 90 (C) | Laborer split N/NE/NW/S/SE (not drawn) |
| Dubuque | Dubuque IA | both | 234 (L) | 43 (C) | 678 (L) | **overlap 11/587 + 538** | Iowa note |
| Des Moines | Polk IA | both | 234 (L) | 177 (C) | 106 (L) | 538 (L) | Iowa note |
| Chicago Loop | Cook IL | both | 150 D1 (C) | **Unknown → CLDC** | **Unknown → MACRC** | 502 (C) | single |
| Champaign | Champaign IL | both | 841 (C) | 703 (C) | 243 (C) | 143/D5 (C) | single |
| Tipton | Cedar IA | building | 150 D8 (C) | 43 (C) | Unknown → MACRC | 538 (L) | Iowa note |
| Tipton | Cedar IA | highway | **150 D8 (L)**, highway unverified | | | | |
| SE of Aledo | Mercer IL | building / highway | 150 D8 | 309 | 4 | **18/12 / 18/206** (L) | |
| NW Mercer | Mercer IL | both | | | | 18/544 (L) | |
| Bradford | Stark IL | both | 649 | **996** (L, east half) | 174 | Unknown → Local 18 | |
| Indianapolis | — | — | "Outside Illinois/Iowa coverage" | | | | |

**Where the plan's own guesses were wrong (the data is right):**
- Galesburg (Knox County) is Carpenters Local **237**, not 270.

**Layout checks:**
- 1100 px wide (the Squarespace iframe width): fine.
- 375 px phone: the panel stacks under the map.
- Light and dark color schemes both checked.

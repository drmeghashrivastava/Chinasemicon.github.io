---
name: semiconductor-supply-chain
description: Analyse China's semiconductor supply chain, including equipment, materials, trade flows, import dependency, supplier concentration and localisation. Use when working with HS codes, UN Comtrade or customs data, or when calculating dependency or concentration measures.
---

# Semiconductor supply chain analysis

## Map the question to the chain

Design and EDA → equipment → materials → wafer fabrication → packaging and testing → end use. Say which stage a figure measures.

## Trade codes

Use `data/tables/hs_codes.csv`, which holds each code by HS edition.

| Segment | Codes | Caution |
|---|---|---|
| Integrated circuits | 8542; 8542.31 processors, 8542.32 memory, 8542.33 amplifiers, 8542.39 other | |
| Devices | 8541 | Includes solar cells and LEDs, which can dominate the total |
| Equipment | 8486; 8486.20 for making devices and circuits | 8486.30 is for flat panels; 8486.90 is parts |
| Inspection | 9030.82, 9031.41 | |
| Materials | 3818 wafers; 3707.90, 2811.11, 2804.29 | Mixed use; an upper bound at best |

## Collecting trade data

- `csemi comtrade CODES YEARS [--flow X] [--reporter CODES] [--partner all] --operator trade-analyst`. No key is needed. It splits requests that reach the 500-record cap.
- Imports are CIF and exports FOB, so China's imports will not equal partners' reported exports.
- Processing trade and re-exports through Hong Kong inflate gross flows. Comtrade shows trade with Taiwan as "Other Asia, nes" (`S19`).
- China also reports imports from itself (re-imports). Check whether to exclude partner `CHN`.

## Measures

Calculate these in analysis, never as observations, and state the formula with every result.

- **Import share of a partner:** imports from the partner ÷ total imports.
- **Concentration (HHI):** sum of squared partner shares, on a 0–1 scale.
- **Import dependency:** imports ÷ (domestic output + imports − exports). All three must use the same product scope and unit. Output in pieces and trade in dollars cannot be combined.
- **Trade balance:** exports − imports, noting the CIF and FOB difference.

## Across HS revisions

Use `hs_concordance.csv`. For a `split`, add up the new codes to match the old one; never divide an old code into new ones without evidence. The same code number does not guarantee the same scope. Mark the break year in every chart and table.

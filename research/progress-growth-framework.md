# Progress & Growth, 2014–2018: audit and indicator framework

Status: **on hold.** To be replaced by `policy-progress-framework.md` (2014–2022), if the researcher approves that framework. No data have been collected for this page yet. Figures quoted below are leads seen while testing sources. They are not in the database and must not be cited from this document.

## 1. Audit of the existing site and data

### Website

| Item | Finding | Consequence for this page |
|---|---|---|
| Structure | One generated page. `csemi site` fills a template from verified records and stops if a figure is missing. | The new page uses the same build and the same rule. |
| Navigation | Shared header with links to homepage sections | Add one item, "Progress & Growth". This is the only change to the homepage. |
| Components that can be reused | Header, footer, chart panel, line and bar charts, small multiples, tooltip, timeline, filters, data table, source line | Grouped and stacked bars and the company filters are the only new components. |
| Missing data | Shown as "Data unavailable" | Same treatment |

### Data already verified for 2014–2018

| Series | Years | Use on this page |
|---|---|---|
| Integrated circuit output, NBS | 5 of 5 | Indicator 2 |
| China's imports by HS code, UN Comtrade | 5 of 5 | Indicators 11, 14 and 17 |
| China's exports by HS code, UN Comtrade | 5 of 5 | Indicator 4 |
| Policy milestones, 2014–2018 | Event record | Timeline |

The database holds no industry sales, company, capacity or technology data for these years. These are what must be collected.

### Sources tested

| Source | Result |
|---|---|
| CNINFO, Shanghai Stock Exchange | Annual reports and prospectuses open. |
| HKEX | SMIC and Hua Hong results announcements open. |
| SEC structured data | Opens; covers SMIC from 2015 and ACM Research from 2016. Full 20-F documents are refused, so HKEX is used instead. |
| SIA | Opens. |
| SEMI | Refuses automated access. SEMI figures can be taken only as quoted in filings, and will be labelled so. |
| CSIA | The main site redirects to a host this environment does not allow. The older archive (`old.csia.net.cn`) is also not allowed. |
| YMTC and CXMT websites | Not allowed by this environment. |

## 2. Indicators

Twenty indicators are proposed. "Expected" means that a source containing the figure was opened or found, not that the figure has been verified.

### A. Overall industry

| # | Indicator | What it measures and why it matters | Calculation | Likely source | Availability 2014–2018 | Main limitation |
|---|---|---|---|---|---|---|
| 1 | IC industry sales, and by design, manufacturing, and packaging and testing | Size and structure of the industry | As published; annual growth and share of total | CSIA, directly or as quoted in listed companies' annual reports | Expected, 5 years | Includes foreign-owned plants in China. Adding the three segments counts some value twice. |
| 2 | IC output | Physical scale of production | As published by NBS | NBS (already verified) | 5 years | Counts units, not value or sophistication. |
| 3 | Semiconductor sales to customers in China, and worldwide | Demand, and a benchmark for growth | As published | SIA/WSTS | Worldwide expected; China partial | Measures purchases in China, including chips re-exported in finished goods. |
| 4 | IC imports and exports | External dependence and export activity | US$ at current prices | UN Comtrade (already verified) | 5 years | Includes re-imports and processing trade. |

### B. Foundry

| # | Indicator | What it measures and why it matters | Calculation | Likely source | Availability | Main limitation |
|---|---|---|---|---|---|---|
| 5 | Installed monthly capacity: SMIC, Hua Hong | Operating capacity, separate from announced projects | 8-inch equivalent at year end | Results announcements, HKEX | Expected, 5 years | Two companies, not the whole industry. |
| 6 | Capacity utilisation | Whether capacity was used | As defined by each company | As above | Expected, 5 years | Company definitions differ. |
| 7 | SMIC revenue by process node | Whether advanced nodes became commercially important | Share of wafer revenue | SMIC results | Expected, 5 years | One company. |
| 8 | Leading node in volume production, SMIC against the global leader | Technology gap | Year in which each node first earned revenue | Company filings | Expected | A node name is not a precise physical measure. |

Revenue of the two foundries is recorded under company indicators. World foundry share is included only if a figure from the period can be traced to a named organisation.

### C. Memory

| # | Indicator | What it measures and why it matters | Calculation | Likely source | Availability | Main limitation |
|---|---|---|---|---|---|---|
| 9 | NAND development stage | Progress from construction to sales | Dated stages: founded, construction, sample, pilot, volume production | YMTC, official documents | Partial | No published output or revenue has been found. |
| 10 | DRAM development stage | As above, kept separate from NAND | As above | CXMT | Partial | CXMT's own history describes trial production in 2018, not volume production. |
| 11 | Memory imports (HS 8542.32) | Demand met from abroad | US$ at current prices | UN Comtrade (already verified) | 5 years | Affected by memory prices; does not separate DRAM from NAND. |

HBM is excluded unless evidence from the period is found.

### D. Equipment

| # | Indicator | What it measures and why it matters | Calculation | Likely source | Availability | Main limitation |
|---|---|---|---|---|---|---|
| 12 | Sales by domestic equipment makers | Scale of domestic supply | As published | China Electronic Production Equipment Industry Association, quoted in the AMEC prospectus (2019) | Expected, 5 years; 2018 is an estimate | Includes LED, display and solar equipment. Another source gives a higher 2018 figure; both will be shown. |
| 13 | Equipment sales in China, all suppliers | Demand | As published | SEMI, quoted in the same prospectus | Expected, 5 years; 2018 is an estimate | Includes purchases by foreign-owned plants. |
| 14 | Equipment imports (HS 8486.20) | Foreign supply | US$ at current prices | UN Comtrade (already verified) | 5 years | Records origin, not the supplier's nationality. |
| 15 | Domestic products by category: lithography, etch, deposition, cleaning, inspection, ion implantation | Depth of capability | Status by category: none found, in development, customer evaluation, repeat orders | Prospectuses and annual reports | Partial | Companies describe their own products. |

The domestic share is shown only as published. The prospectus puts it at about 13% for all equipment and about 5% for integrated circuit equipment in 2018. The two must never be mixed.

### E. Materials

| # | Indicator | What it measures and why it matters | Calculation | Likely source | Availability | Main limitation |
|---|---|---|---|---|---|---|
| 16 | Materials sales in China, all suppliers | Demand | As published | SEMI, quoted in filings | 2016–2018 likely; 2014–2015 not found | Includes foreign-owned plants. |
| 17 | Imports of wafers (HS 3818.00) and photographic chemicals (HS 3707.90) | Foreign supply | US$ at current prices | UN Comtrade (already verified) | 5 years | Both codes include goods that are not for semiconductors. |
| 18 | Domestic position by category: wafers, photoresist, gases, CMP slurry, wet chemicals, packaging materials | Depth of capability | Company share where published, otherwise status | Prospectuses | Partial; CMP slurry 2016–2018 | No consistent national series was found. |

### F and G. Design, and packaging and testing

Industry revenue comes from indicator 1 and company data from indicators 19 and 20.

- **HiSilicon:** included as a documented gap. No published accounts were found.
- **UNISOC and its predecessors, Spreadtrum and RDA:** the restructuring is documented; financial data are included only where an audited source exists.
- **Packaging:** world ranking as published in filings. Advanced packaging is reported by company, because no industry series was found.

### H. Companies

| # | Indicator | Calculation | Source |
|---|---|---|---|
| 19 | Revenue and annual growth | Reported currency, consolidated accounts | Audited annual reports and prospectuses |
| 20 | R&D expenditure, R&D as a share of revenue, and net profit attributable to shareholders | R&D divided by revenue of the same company and year | As above |

Capital expenditure is recorded for SMIC and Hua Hong only.

| Company | Segment | Expected coverage | Point to document |
|---|---|---|---|
| SMIC | Foundry | 2014–2018 | US dollars, IFRS |
| Hua Hong Semiconductor | Foundry | 2014–2018 | US dollars |
| YMTC | NAND | No accounts found | Establishment date |
| CXMT | DRAM | No accounts found | Establishment date |
| NAURA | Equipment | 2014–2018 | 2016 merger breaks the series |
| AMEC | Equipment | 2016–2018 | Includes LED equipment |
| ACM Research | Equipment | 2016–2018 | US parent and Shanghai subsidiary kept separate |
| NSIG | Wafers | 2016–2018 | Formed by acquisitions |
| Anji Microelectronics | CMP slurry | 2016–2018 | |
| Nata Opto-electronic | Gases, photoresist | 2014–2018 | Main sales not to chipmakers alone |
| GigaDevice | Design | 2014–2018 | NOR flash; not a DRAM or NAND maker in this period |
| Will Semiconductor | Design, distribution | 2014–2018 | Distribution revenue; excludes OmniVision, bought later |
| Montage Technology | Design | 2016–2018 | |
| HiSilicon | Design | No accounts found | Subsidiary of Huawei |
| UNISOC, Spreadtrum, RDA | Design | To be tested | Restructuring |
| JCET | Packaging and testing | 2014–2018 | STATS ChipPAC consolidated from 2015 |
| Tongfu Microelectronics | Packaging and testing | 2014–2018 | AMD plants acquired in 2016 |
| Huatian Technology | Packaging and testing | 2014–2018 | |

## 3. Excluded indicators

| Indicator | Reason |
|---|---|
| Industry-wide R&D spending | No official series for semiconductors alone was found. Company R&D is used. |
| Industry-wide wafer capacity | Comparable series are commercial products. |
| Announced investment and planned capacity | Announcements are not evidence of progress. They appear only in notes. |
| Overall self-sufficiency rate | Published rates use different numerators and denominators. |
| Composite score | It would hide differences and require arbitrary weights. |

## 4. Rules for comparison

1. 2014 is the baseline and 2018 the final year. Documents published after 2018 may be used only for facts about 2014–2018.
2. Values stay in their original currency at current prices. Growth is calculated within one series and one currency.
3. A percentage change is calculated only if both years use the same definition. Mergers are marked as breaks in the series.
4. Conflicting figures are shown side by side, with the reason if it is known. Example: for 2014, MIIT gives IC industry revenue of 267.2 billion yuan, which does not match the CSIA series.
5. A figure quoted in a filing keeps both names: the organisation that produced it and the document that quotes it.

## 5. Criteria for the comparative assessment

Each segment receives three separate judgements, never combined into a score. The thresholds are fixed before collection so that the results cannot influence them.

| Judgement | Scale: revenue growth, 2014–2018 | Capability: evidence of commercial use | Position: published market share |
|---|---|---|---|
| Substantial progress | More than twice the growth of world semiconductor sales | Volume production at the world's current generation, or one behind | Rose by 5 percentage points or more |
| Moderate progress | Above world growth, up to twice | Advanced by at least one generation in volume production | Rose by 1 to 5 points |
| Limited progress | Positive, but not above world growth | Samples, pilot production or customer evaluation only | Changed by less than 1 point |
| Stagnation or deterioration | No growth, or decline | No advance found in sources that would report one | Fell by 1 point or more |
| Insufficient evidence | Fewer than two comparable years | No reliable source | No comparable shares |

The thresholds are a judgement, not a standard from the literature, and will be printed on the page. World sales are in US dollars and most Chinese series in yuan, so the effect of the exchange rate will be stated where it could change a result. If a series starts after 2014, world growth over the same years is used.

## 6. Collection plan

1. Industry series: CSIA, SIA, equipment and materials series.
2. Company accounts, using the company research agent.
3. Capacity, process nodes and memory stages.
4. Equipment and materials by category, using the two specialist agents.
5. Independent check of every figure by the auditor, then the master dataset with absolute and percentage changes.

Expected size: roughly 300 observations. Listing CNINFO filings would use up to 50 Firecrawl credits, within the 100-credit cap (about 16 used so far).

## 7. Decisions needed

1. Approve the indicators, companies and years.
2. Approve the assessment thresholds in section 5, or give others.
3. Allow three official websites: `old.csia.net.cn`, `www.ymtc.com` and `www.cxmt.com`. Without them, CSIA figures come from company filings and the memory stages have weaker evidence.

---
name: china-semiconductor-research
description: Find and register authoritative sources on China's semiconductor industry, including Chinese-language government, association and company sources. Use when looking for data, policy documents or evidence on Chinese chips, fabs, industrial policy or export controls, before any figures are extracted.
---

# China semiconductor research

1. State the variable, entity and years needed. Check `data/tables/variables.csv` and what is already held: `csemi sql "SELECT ... FROM current_observations"`.
2. Look up candidate sources and their access status in `data/tables/sources.csv`. Start at the highest tier.
3. Search in Chinese first for Chinese facts, then in English. English versions of official releases are often shorter or later.
4. Open the original document. Never take a figure from a search snippet or a translation.
5. Register it with `csemi fetch` (or `csemi add-file` for a file the researcher supplied), using the original title and stated publication date.
6. Report what was found, what was not found, and what was blocked.

## Search patterns

Combine a site filter, a term, a year and a document type: `site:miit.gov.cn 集成电路 2023年 运行情况`.

| Need | Chinese terms |
|---|---|
| Industry | 集成电路, 半导体, 芯片, 晶圆制造, 封装测试, 芯片设计 |
| Equipment | 半导体设备, 光刻机, 刻蚀设备, 薄膜沉积, 清洗设备, 离子注入, 涂胶显影, 量测检测 |
| Materials | 半导体材料, 硅片, 光刻胶, 电子特气, 湿电子化学品, 抛光液, 靶材, 光掩模 |
| Statistics | 产量, 销售额, 市场规模, 产能, 产能利用率, 同比增长, 国产化率, 自给率 |
| Policy | 国家集成电路产业投资基金 (大基金), 国发〔2014〕, 国发〔2020〕8号, 税收优惠, 出口管制, 实体清单 |
| Documents | 统计公报, 年度报告, 招股说明书, 公告, 通知, 白皮书 |

## Where to look

- **NBS (国家统计局):** monthly 规模以上工业 releases give integrated circuit output; the annual 统计公报 gives yearly totals.
- **CNINFO (巨潮资讯网):** all A-share filings. Read the skill `financial-industrial-extraction`.
- **US export controls:** the Federal Register API has the rule texts.
- **MOFCOM and the State Council:** Chinese export controls and industrial policy.
- **Firecrawl:** `alexandria_library_search` is free and shows providers for `cninfo-com-cn`, `stats-gov-cn`, `mofcom-gov-cn`, `hkexnews-hk`, `sse-com-cn` and `szse-cn`; running one costs credits.

## Cautions

- Monthly NBS totals do not always add up to the revised annual figure. Record both as published.
- CSIA, SEMI, SIA and WSTS define "the Chinese market" differently: sales *in* China are not sales *by* Chinese companies.
- Media often mix 产量 (output), 产能 (capacity) and 出货量 (shipments).
- "国产化率" has no standard definition. Without a stated definition, do not record it.

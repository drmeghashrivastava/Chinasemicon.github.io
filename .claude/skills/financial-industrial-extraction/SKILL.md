---
name: financial-industrial-extraction
description: Extract financial, operating and industrial figures from Chinese annual reports, prospectuses, filings, statistical releases, PDFs and spreadsheets into the research database with full provenance. Use when figures must be read from a document and recorded.
---

# Financial and industrial data extraction

## Find and archive the filing

1. Find the stock code in `data/tables/entities.csv`.
2. List filings with Firecrawl (5 credits per call): provider `cninfo-com-cn`, capability `company-filings/list_announcements`, options `{"stock_code": "002371", "category": "category_ndbg_szsh", "date_from": "2024-01-01", "date_to": "2024-12-31"}`. It returns the PDF URL and publication date.
3. Choose the full report (年度报告), not the summary (摘要). If there is a corrected version (更正后 or 修订版), register both and use the later one.
4. `csemi fetch cninfo PDF_URL --title "..." --published DATE --operator company-analyst`

CNINFO's structured statements cover at most five fiscal years. Take earlier years from the PDFs.

## Extract

1. `csemi pdf-find DOCUMENT_ID 营业收入` gives page numbers.
2. `csemi pdf-page DOCUMENT_ID PAGE` shows the page. Use `--tables` for complex tables, and `--ocr` only if there is no text layer.
3. Read the unit from the table heading (单位：元, 万元, 千元 or 百万元). It can change between tables in one report.
4. Check the column: 本报告期, 上年同期, or 调整后 and 调整前 for restated years.
5. Write the records to a CSV file in `data/inbox/`. `text_original` must contain the value exactly as printed.
6. `csemi ingest DOCUMENT_ID FILE --operator company-analyst`

After OCR, compare every digit with the page image. Use method `pdf_ocr`.

## Common items

| Variable | Chinese label | Do not confuse with |
|---|---|---|
| `revenue` | 营业收入 | 营业总收入 |
| `net_profit_parent` | 归属于上市公司股东的净利润 | 净利润; 扣除非经常性损益的净利润 |
| `rnd_expenditure` | 研发投入 (合计) | 研发费用, the expensed part only |
| `capital_expenditure` | 购建固定资产、无形资产和其他长期资产支付的现金 | 在建工程 |
| `government_subsidy` | 计入当期损益的政府补助 | 递延收益 |
| `employees` | 在职员工的数量合计 | 母公司在职员工的数量 |

Use consolidated (合并) statements, not those of the parent company (母公司).

## Restatements

If a later report restates an earlier year, `ingest` stops with a conflict. Confirm the restatement in the report's notes, then use `--revise "2023 annual report restated 2022: reason"`. The earlier value is kept.

SMIC and Hua Hong report under different standards and currencies in Hong Kong and Shanghai. Keep `revenue` (CNY) and `revenue_usd` separate.

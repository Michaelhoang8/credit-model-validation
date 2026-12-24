# Data provenance and transformations

Source: [UCI dataset 350: Default of Credit Card Clients](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients), created by I-Cheng Yeh and licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Citation: **Yeh, I. (2009). Default of Credit Card Clients [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C55S3H.** Citation year, catalogue donation date and observation vintage differ. The histories cover April–September **2005**.

## Preserved source

- Direct ZIP: https://archive.ics.uci.edu/static/public/350/default%2Bof%2Bcredit%2Bcard%2Bclients.zip
- Retrieved: **2026-11-29 03:39:22 UTC**.
- ZIP: 5,539,494 bytes, SHA-256 `56c885f84457f6680f8438f02bfcdac9579323d8a94465ee5f26e32baa727602`.
- XLS member: `default of credit card clients.xls`, 5,539,328 bytes, SHA-256 `30c6be3abd8dcfd3e6096c828bad8c2f011238620f5369220bd60cfc82700933`.
- Exact extracted XLS: `data/raw/credit-default.xls`. Original source cells are unchanged.

This is a direct download of a published workbook, not scraped rows or synthetic financial data. The reader hashes bytes and parses that same in-memory buffer. `xlrd` reads the second row as the header. There are 30,000 rows, 23 explanatory columns, source ID and binary target, without missing values.

| Fields | Treatment |
|---|---|
| LIMIT_BAL | Positive amount, New Taiwan dollars |
| BILL_AMT1–6 | Signed amounts, including negative balances |
| PAY_AMT1–6 | Nonnegative amounts |
| PAY_0, PAY_2–6 | Categorical source repayment codes |
| ID | Audit joins and split manifest only |
| SEX, AGE, EDUCATION, MARRIAGE | Separate audit file; excluded from model inputs |
| default payment next month | Published target only |

The catalogue does not fully explain repayment codes −2 and 0. They are retained as categories without inventing definitions. Allowed encoding categories cover −2 through 9; observed counts are in `reports/split-validation.json`. No invented dates, exchange rates, labels, additional borrowers or duplicated observations are added. Derived files add fingerprints, partitions and model outputs.

## Deliberate fixtures

`reports/controlled-drift.json` compares training values against untouched selection values and a **separate** selection credit-limit vector multiplied by two. This is a monitoring test, never training data or an observed market event. PSI bins use training-only quantiles with open-ended outer bins and an explicit 1e-6 probability floor.

The HTTP drill uses temporary copies to corrupt model bytes and interrupt release transactions. Original accepted source/model artifacts remain unchanged. The recording is actual automated browser interaction, not a record of manual model authoring.

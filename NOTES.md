# NOTES — Renewal Cleaning Decisions

## Important assessment-package note

The assessment brief referenced a supplied `renewals_raw.csv`, but that file was not included in the package available to me. I therefore created a **synthetic 34-row fixture** that deliberately exercises the edge cases explicitly named in the brief. It is not represented as TechAbout production data.

## Date rule

The canonical output is ISO `YYYY-MM-DD`.

For unambiguous ISO dates, the ISO interpretation is used. For numeric dates where one component is greater than 12, that component is treated as the day.

When both day and month are <= 12, the date is ambiguous. I use **DD/MM/YYYY** as the documented default because the brief explicitly presents `25/12/2025` alongside `12/25/2025`, and the synthetic fixture is intended to model mixed billing exports. Every ambiguous interpretation is recorded in `issues.csv`.

Impossible dates, such as `31/02/2026`, are dropped and reported.

## Money rule

Only PKR amounts are eligible for `amount_pkr`.

Supported examples include:

- `PKR 1,200` -> `1200`
- `Rs. 8,500` -> `8500`
- `(PKR 750)` -> `-750`
- `PKR 10,500.00` -> `10500`

The USD record is excluded from the PKR dataset and reported in `issues.csv`; I do not invent an exchange rate because the brief does not provide one and paid/live FX data would introduce an unnecessary external dependency.

Blank amounts are retained as `flagged` where the rest of the record is usable, rather than silently treating blank as zero.

Negative amounts are retained as `flagged` because they may represent credits/refunds. They are not treated as positive renewal revenue.

## Domain rule

Domains are lowercased, stripped of protocol, `www.`, paths and trailing dots.

Examples:

`https://www.Example.com/` -> `example.com`

`WWW.TEST.PK` -> `test.pk`

Invalid/blank domains cause the row to be dropped and reported.

## Deduplication rule

The dedupe key is:

`customer_id + canonical_domain + service + registered_on + renews_on`

If an exact logical duplicate has the same amount, the first record is retained and the later record is reported as merged.

If duplicate records have different amounts, the first amount is retained deterministically and the conflicting amount is reported. No conflict disappears silently.

## Status rule

The fixed status set is:

- `active`
- `cancelled`
- `suspended`
- `expired`
- `flagged`

Valid cancelled/suspended services remain in `clean.csv` because they are useful audit records, but they are excluded from the "renewals due" total.

Rows with recoverable data-quality concerns can be retained as `flagged`.

## Renewal window

For the requested analysis, "today" is fixed as **2026-08-03**.

The inclusive renewal window is:

**2026-08-03 through 2026-09-02**

I would calculate the due total only from retained records that:

1. have a valid PKR amount;
2. have `renews_on` in the inclusive window;
3. are not `cancelled`;
4. are not `suspended`;
5. are not `expired`;
6. are not duplicates that were merged away;
7. are not USD records;
8. are not blank-amount records.

A negative amount is shown separately as a credit/refund rather than being silently ignored.

## Why this approach

The assessment says practical judgement matters more than finding a single "correct" total. The pipeline therefore separates:

- **data normalization**
- **fatal errors**
- **reviewable flags**
- **business exclusions**

Most importantly, every dropped, changed, merged or flagged row creates an entry in `issues.csv`.

## Result for the synthetic fixture

Using the rules above, the inclusive window contains these retained records with a renewal date in the window:

**Included in gross PKR renewal amount:** R001, R005, R006, R007, R014, R017, R023, R024, R025, R026, R027, R028, R029, R030, R033.

Positive renewal amounts total **PKR 28,000**. The negative amounts are treated as credits/refunds rather than positive renewal revenue: R005 = -PKR 4,500, R026 = -PKR 500 and R029 = -PKR 750. Therefore the **net amount after those credits is PKR 22,250**.

**Excluded from the due total:**
- R009 — blank amount; cannot contribute a PKR total.
- R010 — cancelled.
- R011 — suspended.
- R012/R013 — duplicate pair; R013 was merged into R012, and their renewal date is outside the requested window anyway.
- R015 — conflicting duplicate with R014; merged away, so not counted twice.
- R016 — impossible renewal date; dropped.
- R018 — renewal date outside the requested window.
- R019 — renewal date after the requested window.
- R020 — expired and outside the requested window.
- R021/R022 — renewal dates are outside the requested window.
- R031 — missing service; dropped.
- R032 — invalid billing cycle; dropped.
- R034 — duplicate of R033; merged away.
- R008 — USD-denominated and outside the requested window; excluded from PKR analysis.

The total is therefore not a claim about TechAbout's real data; it is the result of applying the documented rules to the synthetic fixture created because the referenced input file was unavailable.

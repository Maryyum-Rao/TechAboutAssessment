# TechAbout Assessment — Python Developer

## Overview

This repository contains a synthetic implementation of the two-part assessment:

- Part A: clean messy PKHosting renewal exports.
- Part B: politely audit TECHi article metadata.

The assessment brief referenced a supplied `renewals_raw.csv`, but that file was not included in the package available to me. I created a 34-record synthetic fixture matching the stated edge cases so the project remains runnable and reviewable.

## Setup

Python 3.10+ is recommended.

Create an environment:

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Part A

Run:

```bash
python clean.py renewals_raw.csv
```

Outputs:

- `clean.csv`
- `issues.csv`
- stdout summary

The cleaning decisions are documented in `NOTES.md`.

## Part B

Run:

```bash
python techi_audit.py
```

The scraper:

- starts from `robots.txt`;
- discovers sitemap URLs from robots directives rather than hardcoding article paths;
- uses a descriptive User-Agent;
- uses a disk cache;
- spaces uncached requests by at least one second;
- checks robots permissions before article requests;
- limits output to 20 articles;
- handles missing/odd metadata without crashing the entire run.

Network execution depends on the live public TECHi site. The assessment's Part B is intentionally not tested against live pages in pytest.

## Tests

Run:

```bash
pytest -q
```

The offline tests cover awkward money, date and domain inputs.

## Design tradeoffs

I chose small standard-library-based parsing functions rather than a large data-cleaning framework. This keeps the transformation rules visible and easy to explain.

For ambiguous dates, I use DD/MM/YYYY as documented in `NOTES.md`.

For duplicate conflicts, the first record wins deterministically and the conflict is surfaced in `issues.csv`.

USD amounts are not converted because the output is specifically PKR and no exchange-rate source is provided.



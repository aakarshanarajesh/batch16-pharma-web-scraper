# Batch 16 – Pharma Web Scraper

## Overview

A configuration-driven Python application developed for Batch 16 Python Task 5 – Web Scraping and HTML Data Extraction in the Life Sciences domain.

The application extracts specialty drug catalog information from multiple HTML pages, normalizes the extracted data, generates a CSV backup and loads the records into PostgreSQL.

## Business Objective

Automate pharmaceutical wholesale catalog extraction to support competitive pricing analysis, stock availability monitoring and cold-chain storage identification.

## Technologies Used

- Python
- Requests
- BeautifulSoup
- Pandas
- SQLAlchemy
- PostgreSQL
- Regular Expressions
- ConfigParser
- Logging
- Git and GitHub

## Project Structure

```text
batch16-pharma-web-scraper/
├── .gitignore
├── README.md
├── requirements.txt
├── config/
│   ├── settings.ini
│   └── settings.example.ini
├── data/incoming/html_catalog/
│   ├── page_1.html
│   └── page_2.html
├── output/
│   └── scraped_drug_catalog.csv
├── sql/
│   └── create_scraped_catalog_table.sql
├── logs/
│   └── web_scraper.log
└── src/
    └── scrape_pharma_catalog.py
```

## Functional Implementation

### Part A – Configuration, Logging and Schema Verification

- External database and scraping configuration.
- PostgreSQL connection using SQLAlchemy.
- Automatic database table initialization.
- Centralized structured logging.

### Part B – Multi-Page HTML Fetching

- Local HTML file retrieval using pathlib.
- HTTP-based retrieval using requests.
- Configurable request timeout.
- HTTP status validation and exception handling.

### Part C – DOM Parsing and Normalization

- HTML parsing using BeautifulSoup.
- CSS selector and HTML attribute extraction.
- Currency normalization using regular expressions.
- Cold-chain storage classification.
- Uppercase SKU and stock status normalization.
- Missing manufacturer fallback to UNKNOWN.
- Duplicate SKU removal.

### Part D – CSV Backup and Database Loading

- Normalized CSV snapshot generation.
- Idempotent PostgreSQL loading.
- Atomic database transactions.
- Database record count and field-level validation.
- Storage and stock availability summaries.

## Setup Instructions

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Copy `config/settings.example.ini` to `config/settings.ini` and update the PostgreSQL credentials.

Ensure the configured PostgreSQL database exists.

## Execution

```bash
python src/scrape_pharma_catalog.py
```

### Local File Mode

Set `use_local_files = true` in settings.ini.

### HTTP Mode

Start the local HTTP server:

```bash
python -m http.server 8000 --bind 127.0.0.1
```

Set `use_local_files = false` and execute the script in another terminal.

## Expected Results

| Metric | Expected Value |
|---|---:|
| HTML pages processed | 2 |
| Total catalog records | 5 |
| Cold-chain drugs | 4 |
| Ambient-storage drugs | 1 |
| Unknown manufacturers | 1 |
| Duplicate records removed | 0 |

## Database Table

`stg_scraped_drug_catalog`

## Output CSV

`output/scraped_drug_catalog.csv`

## Logging

All execution messages are written to the terminal and a single centralized log file:

`logs/web_scraper.log`

Log format:

```text
YYYY-MM-DD HH:MM:SS | LEVEL | Message
```

Logging includes:

- Project and script names.
- Script start and completion timestamps.
- Numbered execution steps.
- HTML page fetching and parsing details.
- Complete tabular outputs.
- CSV backup verification.
- Database validation summaries.
- Warning and error messages.

Append mode preserves execution history across multiple runs.

## Validation

```sql
SELECT *
FROM stg_scraped_drug_catalog;

SELECT COUNT(*)
FROM stg_scraped_drug_catalog;

SELECT requires_cold_chain, COUNT(*)
FROM stg_scraped_drug_catalog
GROUP BY requires_cold_chain;

SELECT sku_code, drug_name, manufacturer
FROM stg_scraped_drug_catalog
WHERE manufacturer = 'UNKNOWN';
```

## Production Standards

- External configuration management.
- No hardcoded database passwords.
- Defensive HTML extraction.
- Structured logging without print statements.
- Atomic database transactions.
- Idempotent data loading.
- Sensitive and generated files excluded through .gitignore.

## Git Workflow

Feature branch: `feature/web-scraping-catalog`

Pull request target: `main`

## Author

Aakarshana R

Batch 16 – Pre-Engagement Python Module

Mentor: MadhanPrasad Mathivanan

# =====================================================================
# Script Name  : scrape_pharma_catalog.py
# Objective    : Extract, clean and normalize pharmaceutical HTML data,
#                export CSV backup and load into PostgreSQL.
# Created By   : Aakarshana R
# Created Date : 21/12/2026
# Modified By  : Aakarshana R
# Modified Date: 21/12/2026
# Comments     : Batch 16 Python Task 5 - Web Scraping
# =====================================================================

# PSEUDOCODE
# 1. Read external configuration and initialize logging.
# 2. Establish PostgreSQL database connection.
# 3. Execute SQL schema initialization.
# 4. Fetch HTML pages using local files or HTTP requests.
# 5. Parse HTML and extract pharmaceutical drug details.
# 6. Normalize data and remove duplicate SKU codes.
# 7. Export normalized data into a CSV backup.
# 8. Load data into PostgreSQL using an atomic transaction.
# 9. Validate database records and log processing summary.

# Import required libraries

import sys
import re
import logging
import configparser
import requests
import pandas as pd

from pathlib import Path
from datetime import datetime
from bs4 import BeautifulSoup
from sqlalchemy import create_engine
from sqlalchemy.engine import URL


# =====================================================================
# PART A: CONFIGURATION, LOGGING AND SCHEMA VERIFICATION
# =====================================================================

# User-defined variables for project paths

# __file__ represents the current Python script.
# resolve() returns the absolute path.
# parent returns the parent directory.

base_dir = Path(__file__).resolve().parent.parent

project_folder_name = base_dir.name
script_name = Path(__file__).name

config_path = base_dir / "config" / "settings.ini"
log_directory = base_dir / "logs"

# mkdir() creates the directory if it does not exist.

log_directory.mkdir(parents=True, exist_ok=True)

# Maintain a single centralized log file.

log_file = log_directory / "web_scraper.log"

# Configure logging.
# FileHandler writes messages into the log file.
# StreamHandler displays messages in the terminal.
# mode="a" preserves previous execution history.

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(
            log_file,
            mode="a",
            encoding="utf-8"
        ),
        logging.StreamHandler(sys.stdout)
    ]
)


# User-defined function 1
# Display complete tabular output through the logger.

def log_dataframe(title, dataframe):

    logging.info(title)

    if dataframe.empty:
        logging.info("No records available.")
        return

    # to_string() converts a DataFrame into readable text.
    # splitlines() separates the output into individual lines.
    # Each line receives its own timestamp and log level.

    for line in dataframe.to_string(index=False).splitlines():
        logging.info(line)


# =====================================================================
# PART B: MULTI-PAGE HTML FETCHING
# =====================================================================

# User-defined function 2
# Fetch HTML content from local files or HTTP requests.

def fetch_html_page(
    filename,
    use_local_files,
    local_html_dir,
    base_url,
    request_timeout_sec
):

    try:

        if use_local_files:

            # User-defined variable for the HTML file path.

            html_file = local_html_dir / filename

            logging.info(
                "Reading local HTML file: %s",
                filename
            )

            # read_text() reads the complete file content.

            html_content = html_file.read_text(
                encoding="utf-8"
            )

        else:

            # rstrip() removes trailing slash characters.

            page_url = f"{base_url.rstrip('/')}/{filename}"

            logging.info(
                "Fetching HTML through HTTP: %s",
                page_url
            )

            # requests.get() sends an HTTP GET request.

            response = requests.get(
                page_url,
                timeout=request_timeout_sec
            )

            # raise_for_status() raises an exception
            # for unsuccessful HTTP responses.

            response.raise_for_status()

            # text is a response property containing HTML.

            html_content = response.text

        # strip() removes leading and trailing whitespace.

        if not html_content.strip():
            raise ValueError(
                f"HTML content is empty: {filename}"
            )

        logging.info(
            "HTML page fetched successfully: %s",
            filename
        )

        return html_content

    except FileNotFoundError:

        logging.error(
            "HTML file not found: %s",
            filename
        )

        raise

    except requests.RequestException as error:

        logging.error(
            "HTTP request failed for %s: %s",
            filename,
            error
        )

        raise


# =====================================================================
# PART C: DOM PARSING, CLEANSING AND NORMALIZATION
# =====================================================================

# User-defined function 3
# Safely extract text from an HTML element.

def extract_tag_text(
    card,
    tag_name,
    class_name,
    default=""
):

    # find() returns the first matching HTML element.

    tag = card.find(
        tag_name,
        class_=class_name
    )

    # Prevent AttributeError when the tag is missing.

    if tag is None:
        return default

    # get_text() extracts text from the HTML tag.
    # strip=True removes unwanted whitespace.

    text_value = tag.get_text(strip=True)

    return text_value if text_value else default


# User-defined function 4
# Clean currency strings and convert them into numeric prices.

def normalize_price(raw_price):

    # re.sub() replaces characters matching a regex pattern.
    # [^0-9.] matches characters other than digits and dots.

    cleaned_price = re.sub(
        r"[^0-9.]",
        "",
        raw_price
    )

    if not cleaned_price:
        raise ValueError(
            f"Invalid drug price: {raw_price}"
        )

    # Reject negative or malformed currency values.

    if not re.fullmatch(
        r"\s*\$?\s*(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)"
        r"(?:\.[0-9]{1,2})?\s*",
        raw_price
    ):
        raise ValueError(
            f"Malformed drug price: {raw_price}"
        )

    # float() converts text into a decimal number.
    # round() rounds the number to two decimal places.

    unit_price = round(float(cleaned_price), 2)

    return unit_price


# User-defined function 5
# Parse HTML and extract all drug catalog records.

def parse_html_catalog(html_content, filename):

    # BeautifulSoup converts HTML into a searchable DOM tree.

    soup = BeautifulSoup(
        html_content,
        "html.parser"
    )

    # select() retrieves all elements matching a CSS selector.

    drug_cards = soup.select("div.drug-card")

    if not drug_cards:
        raise ValueError(
            f"No drug cards found in {filename}"
        )

    logging.info(
        "Drug cards identified in %s: %d",
        filename,
        len(drug_cards)
    )

    # User-defined list for storing extracted records.

    extracted_records = []

    for card in drug_cards:

        # get() retrieves an HTML attribute.
        # upper() converts text into uppercase.

        sku_code = card.get(
            "data-sku",
            ""
        ).strip().upper()

        drug_name = extract_tag_text(
            card,
            "h2",
            "drug-name"
        )

        therapeutic_area = extract_tag_text(
            card,
            "span",
            "therapeutic-area"
        )

        dosage_form = extract_tag_text(
            card,
            "span",
            "dosage-form"
        )

        raw_price = extract_tag_text(
            card,
            "span",
            "unit-price"
        )

        storage_tag = extract_tag_text(
            card,
            "span",
            "storage-tag"
        )

        stock_status = extract_tag_text(
            card,
            "span",
            "stock-status"
        ).upper()

        manufacturer = extract_tag_text(
            card,
            "span",
            "manufacturer",
            default="UNKNOWN"
        )

        # all() checks whether every required value exists.

        if not all([
            sku_code,
            drug_name,
            therapeutic_area,
            dosage_form,
            raw_price,
            storage_tag,
            stock_status
        ]):
            raise ValueError(
                f"Required drug details missing in {filename}"
            )

        # BUSINESS LOGIC 1: Price normalization.

        unit_price_usd = normalize_price(raw_price)

        # BUSINESS LOGIC 2: Cold-chain identification.
        # lower() converts text into lowercase.
        # The in operator checks whether text is present.

        requires_cold_chain = (
            "cold-chain" in storage_tag.lower()
        )

        # BUSINESS LOGIC 3: Missing manufacturer handling.

        if manufacturer == "UNKNOWN":

            logging.warning(
                "Manufacturer missing for %s. "
                "Default value UNKNOWN assigned.",
                sku_code
            )

        # User-defined dictionary for one drug record.

        drug_record = {
            "sku_code": sku_code,
            "drug_name": drug_name,
            "therapeutic_area": therapeutic_area,
            "dosage_form": dosage_form,
            "unit_price_usd": unit_price_usd,
            "requires_cold_chain": requires_cold_chain,
            "stock_status": stock_status,
            "manufacturer": manufacturer,
            "source_page": filename
        }

        # append() adds a dictionary into the list.

        extracted_records.append(drug_record)

        logging.info(
            "Drug extracted successfully: %s",
            sku_code
        )

    logging.info(
        "Total records extracted from %s: %d",
        filename,
        len(extracted_records)
    )

    return extracted_records


# User-defined function 6
# Create a DataFrame and eliminate duplicate SKU codes.

def normalize_catalog(all_records):

    # DataFrame() converts dictionaries into tabular data.

    catalog_df = pd.DataFrame(all_records)

    # empty is a DataFrame property.

    if catalog_df.empty:
        raise ValueError(
            "No drug catalog records available."
        )

    raw_record_count = len(catalog_df)

    log_dataframe(
        "Extracted Drug Catalog Before Deduplication:",
        catalog_df
    )

    # drop_duplicates() removes duplicate SKU records.
    # keep="first" retains the first occurrence.
    # reset_index() resets the DataFrame row numbering.

    catalog_df = catalog_df.drop_duplicates(
        subset=["sku_code"],
        keep="first"
    ).reset_index(drop=True)

    duplicate_count = (
        raw_record_count - len(catalog_df)
    )

    logging.info(
        "Raw catalog records: %d",
        raw_record_count
    )

    logging.info(
        "Duplicate records removed: %d",
        duplicate_count
    )

    logging.info(
        "Normalized catalog records: %d",
        len(catalog_df)
    )

    log_dataframe(
        "Final Normalized Drug Catalog:",
        catalog_df
    )

    return catalog_df


# =====================================================================
# PART D: CSV BACKUP, IDEMPOTENT LOAD AND VALIDATION
# =====================================================================

# User-defined function 7
# Export the normalized catalog into a CSV file.

def export_catalog_csv(catalog_df, output_csv):

    output_csv.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # to_csv() exports a DataFrame into a CSV file.
    # index=False prevents an additional index column.

    catalog_df.to_csv(
        output_csv,
        index=False,
        encoding="utf-8",
        float_format="%.2f"
    )

    logging.info(
        "CSV backup generated successfully: %s",
        output_csv.name
    )

    # read_csv() reads the exported CSV for validation.

    backup_df = pd.read_csv(output_csv)

    if len(backup_df) != len(catalog_df):
        raise RuntimeError(
            "CSV backup record count mismatch."
        )

    logging.info(
        "CSV backup record count validated: %d",
        len(backup_df)
    )


# User-defined function 8
# Load the normalized catalog into PostgreSQL.

def persist_catalog_data(conn, catalog_df):

    # exec_driver_sql() executes a raw SQL statement.
    # TRUNCATE removes old records before reloading.

    conn.exec_driver_sql(
        "TRUNCATE TABLE stg_scraped_drug_catalog"
    )

    logging.info(
        "Existing catalog records cleared successfully."
    )

    # to_sql() writes DataFrame records into PostgreSQL.
    # append inserts records into the existing table.

    catalog_df.to_sql(
        name="stg_scraped_drug_catalog",
        con=conn,
        if_exists="append",
        index=False,
        method="multi"
    )

    logging.info(
        "Catalog records inserted: %d",
        len(catalog_df)
    )


# User-defined function 9
# Validate database records and display complete results.

def validate_catalog_data(
    conn,
    catalog_df,
    parsed_page_count
):

    # scalar_one() retrieves a single SQL result value.

    total_records = conn.exec_driver_sql(
        """
        SELECT COUNT(*)
        FROM stg_scraped_drug_catalog
        """
    ).scalar_one()

    cold_chain_count = conn.exec_driver_sql(
        """
        SELECT COUNT(*)
        FROM stg_scraped_drug_catalog
        WHERE requires_cold_chain = TRUE
        """
    ).scalar_one()

    ambient_count = conn.exec_driver_sql(
        """
        SELECT COUNT(*)
        FROM stg_scraped_drug_catalog
        WHERE requires_cold_chain = FALSE
        """
    ).scalar_one()

    unknown_manufacturer_count = conn.exec_driver_sql(
        """
        SELECT COUNT(*)
        FROM stg_scraped_drug_catalog
        WHERE manufacturer = 'UNKNOWN'
        """
    ).scalar_one()

    # Calculate expected values from the DataFrame.

    expected_records = len(catalog_df)

    expected_cold_chain = int(
        catalog_df["requires_cold_chain"].sum()
    )

    expected_ambient = (
        expected_records - expected_cold_chain
    )

    expected_unknown = int(
        (catalog_df["manufacturer"] == "UNKNOWN").sum()
    )

    # Validate actual database counts against source data.

    if (
        total_records != expected_records
        or cold_chain_count != expected_cold_chain
        or ambient_count != expected_ambient
        or unknown_manufacturer_count != expected_unknown
    ):
        raise RuntimeError(
            "Database validation failed: record count mismatch."
        )

    # read_sql_query() retrieves SQL results as a DataFrame.

    database_df = pd.read_sql_query(
        """
        SELECT *
        FROM stg_scraped_drug_catalog
        ORDER BY sku_code
        """,
        con=conn
    )

    # Compare all business columns against the source.

    expected_df = catalog_df.sort_values(
        "sku_code"
    ).reset_index(drop=True)

    actual_df = database_df[
        catalog_df.columns
    ].reset_index(drop=True)

    # assert_frame_equal() checks DataFrame equality.

    pd.testing.assert_frame_equal(
        expected_df,
        actual_df,
        check_dtype=False,
        check_exact=False,
        rtol=0,
        atol=0.000001
    )

    log_dataframe(
        "Final PostgreSQL Drug Catalog:",
        database_df
    )

    # Storage condition summary.

    storage_summary = pd.read_sql_query(
        """
        SELECT
            CASE
                WHEN requires_cold_chain = TRUE
                    THEN 'COLD-CHAIN'
                ELSE 'AMBIENT'
            END AS storage_condition,
            COUNT(*) AS total_drugs
        FROM stg_scraped_drug_catalog
        GROUP BY requires_cold_chain
        ORDER BY requires_cold_chain DESC
        """,
        con=conn
    )

    log_dataframe(
        "Storage Condition Summary:",
        storage_summary
    )

    # Missing manufacturer validation.

    manufacturer_summary = pd.read_sql_query(
        """
        SELECT
            sku_code,
            drug_name,
            manufacturer
        FROM stg_scraped_drug_catalog
        WHERE manufacturer = 'UNKNOWN'
        ORDER BY sku_code
        """,
        con=conn
    )

    log_dataframe(
        "Missing Manufacturer Validation:",
        manufacturer_summary
    )

    # Stock availability summary.

    stock_summary = pd.read_sql_query(
        """
        SELECT
            stock_status,
            COUNT(*) AS total_drugs
        FROM stg_scraped_drug_catalog
        GROUP BY stock_status
        ORDER BY stock_status
        """,
        con=conn
    )

    log_dataframe(
        "Stock Availability Summary:",
        stock_summary
    )

    # Final processing summary.

    processing_summary = pd.DataFrame({
        "metric": [
            "HTML pages parsed",
            "Total catalog records",
            "Cold-chain drugs",
            "Ambient-storage drugs",
            "Unknown manufacturers"
        ],
        "value": [
            parsed_page_count,
            total_records,
            cold_chain_count,
            ambient_count,
            unknown_manufacturer_count
        ]
    })

    log_dataframe(
        "Final Processing Summary:",
        processing_summary
    )

    logging.info(
        "Database record counts and field values validated."
    )


# =====================================================================
# MAIN EXECUTION FUNCTION
# =====================================================================

# User-defined function 10
# Controls the complete execution flow.

def main():

    engine = None
    current_step = 1

    # now() retrieves the current date and time.
    # strftime() converts it into a formatted string.

    start_time = datetime.now().strftime(
        "%d/%m/%Y %H:%M:%S"
    )

    logging.info("=" * 100)

    logging.info(
        "Project Name: %s",
        project_folder_name
    )

    logging.info(
        "%s started at %s",
        script_name,
        start_time
    )

    try:

        # -------------------------------------------------------------
        # STEP 1: Read configuration
        # -------------------------------------------------------------

        logging.info(
            "step_1: Reading configuration file started."
        )

        # ConfigParser() reads INI configuration files.
        # interpolation=None prevents special handling of % characters.

        config = configparser.ConfigParser(
            interpolation=None
        )

        loaded_config = config.read(
            config_path,
            encoding="utf-8"
        )

        if not loaded_config:
            raise FileNotFoundError(
                f"Configuration file not found: {config_path}"
            )

        # Database configuration.

        db_host = config["database"]["host"]

        db_port = config.getint(
            "database",
            "port"
        )

        db_name = config["database"]["dbname"]
        db_user = config["database"]["user"]
        db_password = config["database"]["password"]

        # Scraping configuration.

        base_url = config["scraping"]["base_url"]

        use_local_files = config.getboolean(
            "scraping",
            "use_local_files"
        )

        local_html_dir = (
            base_dir /
            config["scraping"]["local_html_dir"]
        )

        # split() separates comma-delimited page names.

        page_files = [
            filename.strip()
            for filename in
            config["scraping"]["page_files"].split(",")
            if filename.strip()
        ]

        request_timeout_sec = config.getint(
            "scraping",
            "request_timeout_sec"
        )

        if not page_files:
            raise ValueError(
                "No HTML pages configured."
            )

        if request_timeout_sec <= 0:
            raise ValueError(
                "Request timeout must be positive."
            )

        # File paths.

        sql_init_file = (
            base_dir /
            config["paths"]["sql_init_file"]
        )

        output_csv = (
            base_dir /
            config["paths"]["output_csv"]
        )

        configured_log_file = (
            base_dir /
            config["paths"]["log_file"]
        )

        # Ensure logging uses the single required file.

        if configured_log_file.resolve() != log_file.resolve():
            raise ValueError(
                "Configured log path must be logs/web_scraper.log"
            )

        logging.info(
            "Scraping mode: %s",
            "LOCAL FILES" if use_local_files else "HTTP"
        )

        logging.info(
            "Configured HTML pages: %s",
            ", ".join(page_files)
        )

        logging.info(
            "step_1 completed successfully: "
            "Configuration loaded from settings.ini."
        )

        # -------------------------------------------------------------
        # STEP 2: Connect to PostgreSQL
        # -------------------------------------------------------------

        current_step = 2

        logging.info(
            "step_2: Connecting to PostgreSQL started."
        )

        # URL.create() constructs a database connection URL.

        database_url = URL.create(
            drivername="postgresql+psycopg2",
            username=db_user,
            password=db_password,
            host=db_host,
            port=db_port,
            database=db_name
        )

        # create_engine() creates the SQLAlchemy engine.

        engine = create_engine(database_url)

        # connect() establishes a database connection.

        with engine.connect() as conn:

            conn.exec_driver_sql("SELECT 1")

        logging.info(
            "step_2 completed successfully: "
            "Connected to PostgreSQL."
        )

        # -------------------------------------------------------------
        # STEP 3: Initialize database schema
        # -------------------------------------------------------------

        current_step = 3

        logging.info(
            "step_3: Database schema initialization started."
        )

        sql_script = sql_init_file.read_text(
            encoding="utf-8"
        )

        if not sql_script.strip():
            raise ValueError(
                "SQL initialization file is empty."
            )

        # begin() creates a database transaction.

        with engine.begin() as conn:

            conn.exec_driver_sql(sql_script)

        logging.info(
            "step_3 completed successfully: "
            "Catalog table initialized."
        )

        # -------------------------------------------------------------
        # STEP 4: Fetch HTML pages
        # -------------------------------------------------------------

        current_step = 4

        logging.info(
            "step_4: Multi-page HTML fetching started."
        )

        # User-defined dictionary for fetched HTML content.

        fetched_pages = {}

        for filename in page_files:

            html_content = fetch_html_page(
                filename,
                use_local_files,
                local_html_dir,
                base_url,
                request_timeout_sec
            )

            fetched_pages[filename] = html_content

        logging.info(
            "Total HTML pages fetched: %d",
            len(fetched_pages)
        )

        logging.info(
            "step_4 completed successfully."
        )

        # -------------------------------------------------------------
        # STEP 5: Parse and extract HTML data
        # -------------------------------------------------------------

        current_step = 5

        logging.info(
            "step_5: DOM parsing and data extraction started."
        )

        all_records = []

        # items() retrieves dictionary key-value pairs.

        for filename, html_content in fetched_pages.items():

            page_records = parse_html_catalog(
                html_content,
                filename
            )

            # extend() adds multiple records into a list.

            all_records.extend(page_records)

        logging.info(
            "Total drug records extracted: %d",
            len(all_records)
        )

        logging.info(
            "step_5 completed successfully."
        )

        # -------------------------------------------------------------
        # STEP 6: Normalize catalog and remove duplicates
        # -------------------------------------------------------------

        current_step = 6

        logging.info(
            "step_6: Catalog normalization and "
            "deduplication started."
        )

        catalog_df = normalize_catalog(
            all_records
        )

        logging.info(
            "step_6 completed successfully."
        )

        # -------------------------------------------------------------
        # STEP 7: Export CSV backup
        # -------------------------------------------------------------

        current_step = 7

        logging.info(
            "step_7: CSV backup generation started."
        )

        export_catalog_csv(
            catalog_df,
            output_csv
        )

        logging.info(
            "step_7 completed successfully."
        )

        # -------------------------------------------------------------
        # STEP 8: Load catalog into PostgreSQL
        # -------------------------------------------------------------

        current_step = 8

        logging.info(
            "step_8: Database loading started."
        )

        # Atomic transaction:
        # If loading or validation fails, database changes roll back.

        with engine.begin() as conn:

            persist_catalog_data(
                conn,
                catalog_df
            )

            logging.info(
                "step_8 completed successfully: "
                "Records inserted within transaction."
            )

            # ---------------------------------------------------------
            # STEP 9: Validate loaded catalog
            # ---------------------------------------------------------

            current_step = 9

            logging.info(
                "step_9: Database validation started."
            )

            validate_catalog_data(
                conn,
                catalog_df,
                len(fetched_pages)
            )

        # The transaction commits only after validation succeeds.

        logging.info(
            "step_9 completed successfully: "
            "Validation passed and transaction committed."
        )

        return 0

    except Exception as error:

        logging.error(
            "step_%d failed: %s",
            current_step,
            error
        )

        if current_step in (8, 9):

            logging.error(
                "Database loading or validation did not complete."
            )

        logging.error(
            "%s failed at %s",
            script_name,
            datetime.now().strftime(
                "%d/%m/%Y %H:%M:%S"
            )
        )

        return 1

    finally:

        # dispose() releases database engine resources.

        if engine is not None:

            engine.dispose()


# =====================================================================
# SCRIPT ENTRY POINT
# =====================================================================

if __name__ == "__main__":

    exit_code = main()

    if exit_code == 0:

        logging.info(
            "%s completed at %s",
            script_name,
            datetime.now().strftime(
                "%d/%m/%Y %H:%M:%S"
            )
        )

    logging.info("=" * 100)

    # sys.exit() returns the execution status to the terminal.

    sys.exit(exit_code)

"""
fetch_all_schemes.py
====================
One-shot script to scrape ALL 4,628 schemes from MyScheme.gov.in
and insert them into the local SQLite database.

Run:
    python fetch_all_schemes.py

Progress is logged to console AND saved to fetch_all_schemes.log
Estimated time: 10-20 minutes (polite delays between batches)
"""

import logging
import sys
import time
from datetime import datetime

# ── Logging: console + file ───────────────────────────────────────────────────
log_file = "fetch_all_schemes.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# ── Imports ───────────────────────────────────────────────────────────────────
from scraper import scrape_myscheme_playwright, PLAYWRIGHT_AVAILABLE
from database import insert_scheme, get_connection

def count_schemes_in_db() -> int:
    """Return current scheme count in the database."""
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) FROM schemes").fetchone()
        return row[0] if row else 0


def fetch_and_store_all():
    start_time = time.time()
    logger.info("=" * 60)
    logger.info("  MyScheme.gov.in — Top-Up Scrape (catch missed schemes)")
    logger.info("=" * 60)

    if not PLAYWRIGHT_AVAILABLE:
        logger.error("Playwright is not installed. Run: pip install playwright && playwright install chromium")
        sys.exit(1)

    before = count_schemes_in_db()
    logger.info(f"Schemes in DB before scrape: {before}")

    logger.info("Starting Playwright scrape with max_schemes=0 (fetch ALL)...")
    logger.info("This will take 10–20 minutes. Please wait...\n")

    # max_schemes=0 means fetch everything
    schemes = scrape_myscheme_playwright(max_schemes=0)

    logger.info(f"\nScrape complete. Got {len(schemes)} schemes from MyScheme.gov.in.")
    logger.info("Inserting into database...")

    inserted = 0
    skipped = 0
    errors = 0

    for i, s in enumerate(schemes, 1):
        try:
            row_id = insert_scheme(
                name=s["name"],
                description=s.get("description", ""),
                eligibility_text=s.get("eligibility_text", ""),
                state=s.get("state", "Central"),
                deadline=s.get("deadline", "Ongoing"),
                source_url=s.get("source_url", ""),
            )
            if row_id:
                inserted += 1
            else:
                skipped += 1  # Duplicate (already in DB)

            # Progress every 100
            if i % 100 == 0:
                logger.info(f"  Progress: {i}/{len(schemes)} processed, {inserted} new, {skipped} duplicates")

        except Exception as e:
            errors += 1
            logger.warning(f"  Insert failed for '{s.get('name', '?')}': {e}")

    after = count_schemes_in_db()
    elapsed = time.time() - start_time

    logger.info("\n" + "=" * 60)
    logger.info("  DONE!")
    logger.info("=" * 60)
    logger.info(f"  Scraped from MyScheme.gov.in : {len(schemes)}")
    logger.info(f"  Newly inserted into DB       : {inserted}")
    logger.info(f"  Skipped (duplicates)         : {skipped}")
    logger.info(f"  Errors                       : {errors}")
    logger.info(f"  Total schemes in DB now      : {after}")
    logger.info(f"  Time taken                   : {elapsed/60:.1f} minutes")
    logger.info(f"  Log saved to                 : {log_file}")
    logger.info("=" * 60)


if __name__ == "__main__":
    fetch_and_store_all()

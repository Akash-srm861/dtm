"""
scheduler.py
------------
Scheduler module for Missed Government Benefits Finder.

Provides daily automated updates of scheme data by re-running the
scraper and AI extractor pipeline.

Can be run:
  - As a standalone script: `python scheduler.py`
  - Integrated with APScheduler in the Flask app
  - Via a cron job / Windows Task Scheduler
"""

import logging
import threading
from datetime import datetime

logger = logging.getLogger(__name__)

# ── Try to import APScheduler (optional dependency) ──────────────────────────
try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    APSCHEDULER_AVAILABLE = True
except ImportError:
    APSCHEDULER_AVAILABLE = False
    logger.warning(
        "APScheduler not installed. Install with: pip install apscheduler\n"
        "Falling back to threading-based scheduler."
    )


# ── Core Update Job ───────────────────────────────────────────────────────────

def run_daily_update():
    """
    Main job function: re-scrape schemes and re-extract eligibility rules.

    This function is called by the scheduler once per day.
    It is safe to call manually for testing.
    """
    start_time = datetime.now()
    logger.info(f"[Scheduler] Daily update started at {start_time.isoformat()}")

    try:
        # Import here to avoid circular imports at module level
        from scraper import scrape_all_sources
        from ai_extractor import process_all_unextracted_schemes

        # Step 1: Scrape new/updated schemes
        logger.info("[Scheduler] Step 1: Running scraper...")
        total_scraped = scrape_all_sources(use_seed=False)  # Skip seed on daily runs
        logger.info(f"[Scheduler] Scraper finished. Schemes stored: {total_scraped}")

        # Step 2: Extract eligibility rules for any new schemes
        logger.info("[Scheduler] Step 2: Running AI extractor...")
        total_extracted = process_all_unextracted_schemes()
        logger.info(f"[Scheduler] Extractor finished. Rules extracted: {total_extracted}")

        elapsed = (datetime.now() - start_time).total_seconds()
        logger.info(
            f"[Scheduler] Daily update complete in {elapsed:.1f}s. "
            f"Scraped: {total_scraped}, Extracted: {total_extracted}"
        )
        return {
            "status": "success",
            "scraped": total_scraped,
            "extracted": total_extracted,
            "elapsed_seconds": elapsed,
            "ran_at": start_time.isoformat(),
        }

    except Exception as e:
        logger.error(f"[Scheduler] Daily update FAILED: {e}", exc_info=True)
        return {
            "status": "failed",
            "error": str(e),
            "ran_at": start_time.isoformat(),
        }


# ── APScheduler Integration ───────────────────────────────────────────────────

_scheduler_instance = None  # Global scheduler reference


def start_scheduler(hour: int = 2, minute: int = 0):
    """
    Start the background scheduler to run daily updates.

    Args:
        hour:   Hour of day to run (24h format, default 2 AM).
        minute: Minute of hour to run (default 0).

    Uses APScheduler if available, otherwise falls back to a
    threading-based approach.
    """
    global _scheduler_instance

    if APSCHEDULER_AVAILABLE:
        _start_apscheduler(hour, minute)
    else:
        _start_threading_scheduler(hour, minute)


def _start_apscheduler(hour: int, minute: int):
    """Start APScheduler-based background scheduler."""
    global _scheduler_instance

    if _scheduler_instance and _scheduler_instance.running:
        logger.info("[Scheduler] APScheduler already running.")
        return

    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(
        func=run_daily_update,
        trigger=CronTrigger(hour=hour, minute=minute),
        id="daily_scheme_update",
        name="Daily Government Scheme Update",
        replace_existing=True,
        misfire_grace_time=3600,  # Allow up to 1 hour late start
    )
    scheduler.start()
    _scheduler_instance = scheduler

    logger.info(
        f"[Scheduler] APScheduler started. "
        f"Daily update scheduled at {hour:02d}:{minute:02d} every day."
    )


def _start_threading_scheduler(hour: int, minute: int):
    """
    Fallback: simple threading-based daily scheduler.
    Runs the update job once per day using Python's threading.Timer.
    """
    import time

    def _calculate_seconds_until(target_hour: int, target_minute: int) -> float:
        """Calculate seconds until the next occurrence of target time."""
        now = datetime.now()
        target = now.replace(
            hour=target_hour, minute=target_minute, second=0, microsecond=0
        )
        if target <= now:
            # Schedule for tomorrow
            from datetime import timedelta
            target += timedelta(days=1)
        return (target - now).total_seconds()

    def _schedule_next():
        """Schedule the next run and execute the job."""
        run_daily_update()
        delay = _calculate_seconds_until(hour, minute)
        timer = threading.Timer(delay, _schedule_next)
        timer.daemon = True
        timer.start()
        logger.info(
            f"[Scheduler] Next update in {delay/3600:.1f} hours "
            f"(at {hour:02d}:{minute:02d})."
        )

    # Schedule first run
    delay = _calculate_seconds_until(hour, minute)
    timer = threading.Timer(delay, _schedule_next)
    timer.daemon = True
    timer.start()

    logger.info(
        f"[Scheduler] Threading scheduler started. "
        f"First update in {delay/3600:.1f} hours."
    )


def stop_scheduler():
    """Stop the APScheduler instance if running."""
    global _scheduler_instance
    if _scheduler_instance and APSCHEDULER_AVAILABLE:
        if _scheduler_instance.running:
            _scheduler_instance.shutdown(wait=False)
            logger.info("[Scheduler] APScheduler stopped.")
        _scheduler_instance = None


def get_scheduler_status() -> dict:
    """Return current scheduler status for the admin dashboard."""
    global _scheduler_instance

    if APSCHEDULER_AVAILABLE and _scheduler_instance:
        jobs = _scheduler_instance.get_jobs()
        return {
            "type": "APScheduler",
            "running": _scheduler_instance.running,
            "jobs": [
                {
                    "id": j.id,
                    "name": j.name,
                    "next_run": str(j.next_run_time) if j.next_run_time else "N/A",
                }
                for j in jobs
            ],
        }

    return {
        "type": "threading" if not APSCHEDULER_AVAILABLE else "none",
        "running": True,  # Threading timers are always running once started
        "jobs": [{"id": "daily_update", "name": "Daily Scheme Update", "next_run": "N/A"}],
    }


# ── Standalone Entry Point ────────────────────────────────────────────────────

if __name__ == "__main__":
    """
    Run as a standalone script for testing or cron job integration.

    Usage:
        python scheduler.py          # Run update immediately
        python scheduler.py --daemon # Start as a background daemon
    """
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    if "--daemon" in sys.argv:
        print("Starting scheduler daemon (Ctrl+C to stop)...")
        start_scheduler(hour=2, minute=0)
        try:
            import time
            while True:
                time.sleep(60)
        except KeyboardInterrupt:
            stop_scheduler()
            print("Scheduler stopped.")
    else:
        print("Running immediate update...")
        result = run_daily_update()
        print(f"Result: {result}")

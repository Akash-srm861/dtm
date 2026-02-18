"""
database.py
-----------
Database module for Missed Government Benefits Finder.
Handles SQLite connection, schema creation, and all CRUD operations.
"""

import sqlite3
import json
import logging
from datetime import datetime
from contextlib import contextmanager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

DB_PATH = "benefits.db"


@contextmanager
def get_connection():
    """
    Context manager for SQLite connections.
    Ensures connections are always properly closed.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Return rows as dict-like objects
    conn.execute("PRAGMA journal_mode=WAL")  # Better concurrency
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        conn.close()


def init_db():
    """
    Initialize the database schema.
    Creates all required tables if they don't already exist.
    """
    logger.info("Initializing database schema...")

    with get_connection() as conn:
        cursor = conn.cursor()

        # ── Table: schemes (raw scraped data) ──────────────────────────────
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS schemes (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                description TEXT,
                eligibility_text TEXT,
                state       TEXT,
                deadline    TEXT,
                source_url  TEXT,
                scraped_at  TEXT DEFAULT (datetime('now')),
                UNIQUE(name, state)
            )
        """)

        # ── Table: scheme_rules (AI-extracted structured eligibility) ───────
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scheme_rules (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                scheme_id   INTEGER NOT NULL,
                min_age     INTEGER,
                max_age     INTEGER,
                max_income  REAL,
                gender      TEXT,          -- 'male', 'female', 'any'
                state       TEXT,          -- target state or 'all'
                category    TEXT,          -- SC, ST, OBC, General, etc.
                occupation  TEXT,          -- farmer, student, unemployed, etc.
                raw_json    TEXT,          -- full JSON blob for reference
                extracted_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE
            )
        """)

        # ── Table: users (optional: save user profiles) ─────────────────────
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT,
                age         INTEGER,
                income      REAL,
                gender      TEXT,
                state       TEXT,
                category    TEXT,
                occupation  TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            )
        """)

        # ── Table: scrape_log (audit trail for scraping runs) ───────────────
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scrape_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                source_url  TEXT,
                status      TEXT,          -- 'success', 'failed'
                schemes_found INTEGER DEFAULT 0,
                error_msg   TEXT,
                ran_at      TEXT DEFAULT (datetime('now'))
            )
        """)

    logger.info("Database initialized successfully.")


# ── Scheme CRUD ─────────────────────────────────────────────────────────────

def insert_scheme(name: str, description: str, eligibility_text: str,
                  state: str, deadline: str, source_url: str) -> int:
    """
    Insert a new scheme record. Returns the new row ID.
    Uses INSERT OR IGNORE to avoid duplicates (unique on name+state).
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO schemes
                (name, description, eligibility_text, state, deadline, source_url)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (name, description, eligibility_text, state, deadline, source_url))
        return cursor.lastrowid


def get_all_schemes() -> list[dict]:
    """Return all schemes as a list of dicts."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM schemes ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def get_scheme_by_id(scheme_id: int) -> dict | None:
    """Return a single scheme by primary key."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM schemes WHERE id = ?", (scheme_id,)
        ).fetchone()
        return dict(row) if row else None


def get_schemes_without_rules() -> list[dict]:
    """Return schemes that have not yet been processed by the AI extractor."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT s.* FROM schemes s
            LEFT JOIN scheme_rules sr ON s.id = sr.scheme_id
            WHERE sr.id IS NULL
        """).fetchall()
        return [dict(r) for r in rows]


# ── Scheme Rules CRUD ────────────────────────────────────────────────────────

def insert_scheme_rules(scheme_id: int, rules: dict) -> int:
    """
    Insert structured eligibility rules extracted by the AI module.
    `rules` is a dict with keys: min_age, max_age, max_income,
    gender, state, category, occupation.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO scheme_rules
                (scheme_id, min_age, max_age, max_income,
                 gender, state, category, occupation, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            scheme_id,
            rules.get("min_age"),
            rules.get("max_age"),
            rules.get("max_income"),
            rules.get("gender", "any"),
            rules.get("state", "all"),
            rules.get("category", "all"),
            rules.get("occupation", "any"),
            json.dumps(rules)
        ))
        return cursor.lastrowid


def get_all_scheme_rules() -> list[dict]:
    """
    Return all scheme rules joined with scheme metadata.
    Used by the matching engine.
    """
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                sr.*,
                s.name        AS scheme_name,
                s.description AS scheme_description,
                s.deadline    AS scheme_deadline,
                s.source_url  AS scheme_url
            FROM scheme_rules sr
            JOIN schemes s ON sr.scheme_id = s.id
        """).fetchall()
        return [dict(r) for r in rows]


# ── Scrape Log ───────────────────────────────────────────────────────────────

def log_scrape(source_url: str, status: str,
               schemes_found: int = 0, error_msg: str = None):
    """Record a scraping run in the audit log."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO scrape_log (source_url, status, schemes_found, error_msg)
            VALUES (?, ?, ?, ?)
        """, (source_url, status, schemes_found, error_msg))


def get_scrape_logs(limit: int = 50) -> list[dict]:
    """Return recent scrape log entries."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM scrape_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

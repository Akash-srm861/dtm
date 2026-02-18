"""
app.py
------
Main Flask application for Missed Government Benefits Finder.

Routes:
  GET  /                    → Home page with user profile form
  POST /find-benefits        → Submit profile, get eligible schemes
  GET  /schemes             → Browse all schemes in the database
  GET  /scheme/<id>         → Scheme detail page
  POST /api/scrape          → Trigger scraper (admin)
  POST /api/extract         → Trigger AI extractor (admin)
  GET  /api/schemes         → JSON API: all schemes
  GET  /api/status          → JSON API: system status
  POST /api/match           → JSON API: match user profile
"""

import logging
import os
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not required in production

from database import init_db, get_all_schemes, get_scheme_by_id, get_scrape_logs
from scraper import scrape_all_sources
from ai_extractor import process_all_unextracted_schemes
from matcher import match_schemes, get_match_summary
from scheduler import start_scheduler, get_scheduler_status, run_daily_update
from chatbot import get_bot_response

# ── App Setup ─────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'benefits-finder-secret-key-change-in-production')

# Production logging configuration
if not app.debug and os.getenv('FLASK_ENV') == 'production':
    if not os.path.exists('logs'):
        os.mkdir('logs')
    from logging.handlers import RotatingFileHandler
    file_handler = RotatingFileHandler('logs/app.log', maxBytes=10240000, backupCount=10)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    ))
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info('BenefitsFinder startup')

# ── Startup ───────────────────────────────────────────────────────────────────

def initialize_app():
    """
    Run on first startup:
    1. Initialize database schema.
    2. Load seed data + run extractor if DB is empty.
    3. Start the daily scheduler.
    """
    logger.info("Initializing application...")
    init_db()

    # Check if we have any schemes; if not, run initial load
    schemes = get_all_schemes()
    if not schemes:
        logger.info("No schemes found — running initial data load...")
        scrape_all_sources(use_seed=True)
        process_all_unextracted_schemes()
    else:
        logger.info(f"Database has {len(schemes)} schemes already.")

    # Start background scheduler (daily updates at 2 AM)
    if os.getenv('SCHEDULER_ENABLED', 'true').lower() == 'true':
        scheduler_hour = int(os.getenv('SCHEDULER_HOUR', '2'))
        scheduler_minute = int(os.getenv('SCHEDULER_MINUTE', '0'))
        start_scheduler(hour=scheduler_hour, minute=scheduler_minute)
        logger.info(f"Scheduler started: {scheduler_hour:02d}:{scheduler_minute:02d}")
    else:
        logger.info("Scheduler disabled by configuration")
    
    logger.info("Application ready.")


# ── Helper: Indian States List ────────────────────────────────────────────────

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
    "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Delhi", "Jammu & Kashmir", "Ladakh", "Puducherry", "Chandigarh",
]

CATEGORIES = ["General", "SC", "ST", "OBC", "EWS", "Minority"]
OCCUPATIONS = [
    "Farmer", "Student", "Unemployed", "Self-employed",
    "Government Employee", "Daily Wage Worker", "Disabled", "Other"
]


# ── Web Routes ────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Home page — display the user profile form."""
    return render_template(
        "index.html",
        states=INDIAN_STATES,
        categories=CATEGORIES,
        occupations=OCCUPATIONS,
        current_year=datetime.now().year,
    )


@app.route("/find-benefits", methods=["POST"])
def find_benefits():
    """
    Process the submitted user profile form and return eligible schemes.
    """
    # Extract form data
    user_profile = {
        "name": request.form.get("name", "").strip(),
        "age": request.form.get("age"),
        "income": request.form.get("income"),
        "gender": request.form.get("gender"),
        "state": request.form.get("state"),
        "category": request.form.get("category"),
        "occupation": request.form.get("occupation"),
    }

    # Basic validation
    errors = []
    if not user_profile.get("age"):
        errors.append("Age is required.")
    if not user_profile.get("gender"):
        errors.append("Gender is required.")
    if not user_profile.get("state"):
        errors.append("State is required.")

    if errors:
        for error in errors:
            flash(error, "error")
        return redirect(url_for("index"))

    try:
        eligible_schemes = match_schemes(user_profile)
        summary = get_match_summary(eligible_schemes)

        return render_template(
            "results.html",
            user=user_profile,
            schemes=eligible_schemes,
            summary=summary,
            current_year=datetime.now().year,
        )
    except Exception as e:
        logger.error(f"Error matching schemes: {e}", exc_info=True)
        flash("An error occurred while finding benefits. Please try again.", "error")
        return redirect(url_for("index"))


@app.route("/schemes")
def schemes_list():
    """Browse all schemes in the database."""
    try:
        all_schemes = get_all_schemes()
        state_filter = request.args.get("state", "")
        if state_filter:
            all_schemes = [s for s in all_schemes if s.get("state", "").lower() == state_filter.lower()]

        return render_template(
            "schemes.html",
            schemes=all_schemes,
            states=INDIAN_STATES,
            selected_state=state_filter,
            current_year=datetime.now().year,
        )
    except Exception as e:
        logger.error(f"Error loading schemes: {e}")
        flash("Error loading schemes.", "error")
        return redirect(url_for("index"))


@app.route("/scheme/<int:scheme_id>")
def scheme_detail(scheme_id: int):
    """Scheme detail page."""
    scheme = get_scheme_by_id(scheme_id)
    if not scheme:
        flash("Scheme not found.", "error")
        return redirect(url_for("schemes_list"))

    return render_template(
        "scheme_detail.html",
        scheme=scheme,
        current_year=datetime.now().year,
    )


@app.route("/admin")
def admin():
    """Admin dashboard for managing data."""
    schemes = get_all_schemes()
    logs = get_scrape_logs(limit=20)
    scheduler_status = get_scheduler_status()

    return render_template(
        "admin.html",
        schemes=schemes,
        logs=logs,
        scheduler_status=scheduler_status,
        current_year=datetime.now().year,
    )


# ── JSON API Routes ───────────────────────────────────────────────────────────

@app.route("/api/schemes", methods=["GET"])
def api_schemes():
    """JSON API: Return all schemes."""
    try:
        schemes = get_all_schemes()
        return jsonify({"success": True, "count": len(schemes), "schemes": schemes})
    except Exception as e:
        logger.error(f"API error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/match", methods=["POST"])
def api_match():
    """
    JSON API: Match a user profile against schemes.

    Request body (JSON):
        {
            "age": 28,
            "income": 150000,
            "gender": "female",
            "state": "Maharashtra",
            "category": "OBC",
            "occupation": "farmer"
        }
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "JSON body required"}), 400

        eligible = match_schemes(data)
        summary = get_match_summary(eligible)

        return jsonify({
            "success": True,
            "summary": summary,
            "eligible_schemes": eligible,
        })
    except Exception as e:
        logger.error(f"API match error: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """API endpoint for chatbot conversations.
    
    Expected JSON body:
        {
            "message": "I am 25 years old student from Delhi",
            "session_id": "user_123"  # optional, defaults to 'default'
        }
    
    Returns:
        {
            "response": "You're eligible for...",
            "suggestions": ["Tell me more", "Search schemes"],
            "schemes": [...]  # optional, only for eligibility checks
        }
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "JSON body required"}), 400
        
        message = data.get("message", "")
        session_id = data.get("session_id", "default")
        
        if not message:
            return jsonify({"error": "message field required"}), 400
        
        response = get_bot_response(message, session_id)
        return jsonify(response)
    
    except Exception as e:
        logger.error(f"Chatbot error: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route("/api/scrape", methods=["POST"])
def api_scrape():
    """Admin API: Trigger the scraper manually."""
    try:
        count = scrape_all_sources(use_seed=True)
        return jsonify({
            "success": True,
            "message": f"Scraping complete. {count} schemes stored.",
            "count": count,
        })
    except Exception as e:
        logger.error(f"Scrape API error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/extract", methods=["POST"])
def api_extract():
    """Admin API: Trigger the AI extractor manually."""
    try:
        count = process_all_unextracted_schemes()
        return jsonify({
            "success": True,
            "message": f"Extraction complete. {count} schemes processed.",
            "count": count,
        })
    except Exception as e:
        logger.error(f"Extract API error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/update", methods=["POST"])
def api_update():
    """Admin API: Run the full daily update pipeline."""
    try:
        result = run_daily_update()
        return jsonify({"success": result["status"] == "success", "result": result})
    except Exception as e:
        logger.error(f"Update API error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/status", methods=["GET"])
def api_status():
    """JSON API: System status."""
    try:
        schemes = get_all_schemes()
        scheduler_status = get_scheduler_status()
        return jsonify({
            "success": True,
            "status": "running",
            "total_schemes": len(schemes),
            "scheduler": scheduler_status,
            "timestamp": datetime.now().isoformat(),
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Error Handlers ────────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html", current_year=datetime.now().year), 404


@app.errorhandler(500)
def server_error(e):
    logger.error(f"500 error: {e}")
    return render_template("500.html", current_year=datetime.now().year), 500


@app.route("/health")
def health():
    """Health check endpoint for monitoring."""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    })


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    initialize_app()
    
    # Get configuration from environment variables
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('FLASK_ENV', 'development') != 'production'
    
    app.run(
        host=host,
        port=port,
        debug=debug,
        use_reloader=False,  # Disable reloader to prevent double scheduler start
    )

"""
wsgi.py
-------
WSGI entry point for production deployment.
"""

import os
from dotenv import load_dotenv
from app import app, initialize_app

# Load environment variables
load_dotenv()

# Initialize application
initialize_app()

if __name__ == "__main__":
    # For Waitress (Windows) or development
    from waitress import serve
    serve(app, host='0.0.0.0', port=5000)

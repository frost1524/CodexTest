#!/usr/bin/env python3
"""
Production WSGI entry point for the email analysis Flask application.
Uses waitress as the production WSGI server.
"""
import os
from waitress import serve
from backend.app import create_app

if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get("PORT", 5000))
    host = "0.0.0.0"
    
    print(f"Starting production server on {host}:{port}")
    serve(app, host=host, port=port)
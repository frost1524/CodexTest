# Uber Daily Metrics Analyzer

## Overview
AI-powered analysis tool for Uber daily dashboard reports. Automatically retrieves metrics emails from Gmail, downloads CSV attachments, and generates comprehensive insights using OpenAI GPT-5 mini with code interpreter. Features Uber-branded UI with real-time progress tracking.

## Project Architecture
- **Backend**: Flask application (Python) serving API endpoints and static files
- **Frontend**: Vanilla JavaScript SPA with HTML/CSS
- **Port**: 5000 (configured for Replit environment)
- **Structure**:
  - `backend/` - Flask app with email analysis agent
  - `frontend/` - Static web UI files
  - `tests/` - Unit tests

## Recent Changes
- **2025-10-16**: Uber branding and UX enhancements
  - Rebranded UI with Uber colors (black, white, green #06C167)
  - Added Uber logo and Uber-specific messaging throughout
  - Implemented 2-minute engagement progress bar during GPT analysis
  - Fixed "Suggested Action" green box rendering with enforced prompt format
  - Removed CSV preview row limit (now shows all rows, e.g., 41 rows)
  - Updated default search subject to "Uber - Daily Metrics Report - 2025-10-16"
  - Configured GPT-5-mini as primary AI model
  
- **2025-09-21**: Imported from GitHub and configured for Replit environment
  - Installed Python 3.11 and all dependencies from requirements.txt
  - Modified Flask app to run on port 5000 (from 8000)
  - Set up workflow to serve the application on 0.0.0.0:5000
  - Configured webview output for frontend access

## User Preferences
- **Environment**: Replit cloud environment
- **AI Model**: GPT-5-mini for code interpreter analysis
- **Target Use Case**: Uber daily metrics reports
- **Default Subject**: "Uber - Daily Metrics Report - 2025-10-16"
- **Branding**: Uber color scheme (black/white/green)
- **Deployment**: Ready for Replit deployment

## Configuration Requirements
The application requires API keys for:
1. **Gmail API**: Client ID, Client Secret, and Refresh Token
2. **OpenAI API**: API key for GPT analysis

These can be provided via:
- Environment variables (GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN, OPENAI_API_KEY)
- Or `apikeys.txt` file in project root

## Current Status
- ✅ Dependencies installed
- ✅ Flask server running on port 5000 (Waitress production server)
- ✅ Frontend with Uber branding and UX features
- ✅ 2-minute progress bar for user engagement
- ✅ Full CSV preview (all rows displayed)
- ✅ Suggested Action detection with green highlight box
- ✅ API keys configured via Replit Secrets
- ✅ Ready for deployment
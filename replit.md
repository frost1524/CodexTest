# Email Dashboard Analyzer

## Overview
AI agent that retrieves the latest dashboard email from Gmail, downloads the CSV attachment, and runs an OpenAI Code Interpreter analysis. A small web UI shows the fetched email details, attachment preview, and GPT insights.

## Project Architecture
- **Backend**: Flask application (Python) serving API endpoints and static files
- **Frontend**: Vanilla JavaScript SPA with HTML/CSS
- **Port**: 5000 (configured for Replit environment)
- **Structure**:
  - `backend/` - Flask app with email analysis agent
  - `frontend/` - Static web UI files
  - `tests/` - Unit tests

## Recent Changes
- **2025-09-21**: Imported from GitHub and configured for Replit environment
  - Installed Python 3.11 and all dependencies from requirements.txt
  - Modified Flask app to run on port 5000 (from 8000)
  - Set up workflow to serve the application on 0.0.0.0:5000
  - Configured webview output for frontend access

## User Preferences
- **Environment**: Replit cloud environment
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
- ✅ Flask server running on port 5000
- ✅ Frontend accessible and functional
- ⚠️ API keys not configured (required for full functionality)
- 🔄 Ready for deployment configuration
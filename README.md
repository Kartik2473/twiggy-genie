# Twiggy Genie 🍔

An AI-powered food ordering assistant that lets users discover restaurants, explore menus, manage carts, preview orders and track orders using natural language.

## Tech Stack
- Python 3.12
- FastAPI
- Streamable HTTP MCP
- Google Gemini AI
- Streamlit
- SQLite
- SQLAlchemy

## Features
- User registration and authentication
- Restaurant and menu discovery
- Dietary preference and allergy safeguards
- Cart management
- Order preview and confirmation
- Order tracking and cancellation
- Eight MCP tools for external AI assistant integration

## Project Structure
- `backend/` - API, authentication, database, commerce logic and MCP server
- `frontend/` - Streamlit user interface
- `backend/data/` - Restaurant, dish and intent datasets

## Local Setup

1. Clone the repository:
   `git clone https://github.com/Kartik2473/twiggy-genie.git`

2. Enter the project directory:
   `cd twiggy-genie`

3. Create a virtual environment:
   `python -m venv .venv`

4. Activate it:
   macOS/Linux: `source .venv/bin/activate`

5. Install dependencies:
   `pip install -r requirements.txt`

6. Create a `.env` file with:
   `GEMINI_API_KEY=your_gemini_api_key`

7. Start the backend:
   `uvicorn backend.main:app --reload`

8. Start the frontend in another terminal:
   `streamlit run frontend/app.py`

## MCP Endpoint

`http://localhost:8000/mcp/`

## MCP Tools
- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

## Environment Variables
See `.env.example` for the required configuration.

## Security
Never commit API keys, access tokens or local database files.

## Project Status

Working prototype. Backend is deployed; frontend deployment is in progress.



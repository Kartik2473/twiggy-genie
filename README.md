cat > README.md <<'EOF'
# Twiggy Genie 🍔

AI-powered food ordering assistant that lets users discover restaurants, explore menus, manage carts, preview orders and track orders through natural language.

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
- MCP tools for external AI assistant integration

## Project Structure
- `backend/` – API, authentication, database, commerce logic and MCP server
- `frontend/` – Streamlit user interface
- `backend/data/` – Restaurant, dish and intent datasets

## Local Setup

1. Clone the repository:

   `git clone https://github.com/Kartik2473/twiggy-genie.git`

2. Enter the project directory:

   `cd twiggy-genie`

3. Create and activate a virtual environment:

   `python -m venv .venv`

   macOS/Linux: `source .venv/bin/activate`

4. Install dependencies:

   `pip install -r requirements.txt`

5. Create `.env` and add your Gemini API key:

   `GEMINI_API_KEY=your_gemini_api_key`

6. Start the backend:

   `uvicorn backend.main:app --reload`

7. Start the frontend in another terminal:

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
Never commit API keys, access tokens, or local database files.

## Project Status
Working prototype. See `ARCHITECTURE.md` for system design and implementation trade-offs.
EOF

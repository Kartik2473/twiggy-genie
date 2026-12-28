🍔 Twiggy Genie

An AI-powered food ordering assistant that lets users discover restaurants, explore menus, manage carts, preview orders and track orders using natural language.

🔗 GitHub Repository: https://github.com/Kartik2473/twiggy-genie
🌐 Live Application: https://twiggy-genie-frontend-tveq.onrender.com
⚙️ Backend API: https://twiggy-genie-ta23.onrender.com
❤️ Backend Health: https://twiggy-genie-ta23.onrender.com/health

⸻

🚀 Overview

Twiggy Genie brings AI-powered food ordering to users through natural-language interactions. Users can discover restaurants, browse menus, manage carts and place orders through an AI assistant.

The project uses the Model Context Protocol (MCP) to expose food-ordering capabilities as tools that external AI assistants can interact with.

🛠️ Tech Stack

* Python 3.12
* FastAPI
* Streamable HTTP MCP
* Google Gemini AI
* Streamlit
* SQLite
* SQLAlchemy

✨ Features

* User registration and authentication
* Restaurant and menu discovery
* Dietary preference and allergy safeguards
* Cart management
* Order preview and confirmation
* Order tracking and cancellation
* Eight MCP tools for external AI assistant integration

🏗️ Project Structure

twiggy-genie/
│
├── backend/
│   ├── data/
│   ├── main.py
│   ├── agent.py
│   ├── auth.py
│   ├── database.py
│   └── ...
│
├── frontend/
│   └── app.py
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md

⚙️ Local Setup

1. Clone the repository

git clone https://github.com/Kartik2473/twiggy-genie.git

2. Navigate to the project

cd twiggy-genie

3. Create a virtual environment

python -m venv .venv

4. Activate the environment

macOS/Linux:

source .venv/bin/activate

5. Install dependencies

pip install -r requirements.txt

6. Configure environment variables

Create a .env file in the project root:

GEMINI_API_KEY=your_gemini_api_key

See .env.example for the configuration template.

7. Start the backend

uvicorn backend.main:app --reload

8. Start the frontend

Open another terminal and run:

streamlit run frontend/app.py

🔌 MCP Integration

Local MCP Endpoint:

http://localhost:8000/mcp/

Production Backend:

https://twiggy-genie-ta23.onrender.com/mcp/

Available MCP Tools

1. search_restaurants
2. get_menu
3. add_to_cart
4. view_cart
5. preview_order
6. place_order
7. track_order
8. cancel_order

These tools allow MCP-compatible AI assistants to interact with Twiggy’s food-ordering functionality.

🔐 Security

* API keys are stored in environment variables.
* Never commit .env files, API keys or access tokens.
* Authentication is used for user-specific operations.
* .env.example provides a configuration template without exposing secrets.

📊 Project Status

Working prototype — Deployed

* Backend API: Deployed on Render.
* Frontend application: Deployed on Render.
* MCP server: Available through the backend.
* AI integration: Google Gemini.
* Commerce features: Restaurant discovery, menu browsing, cart and order workflows.

Note: Render free instances may take some time to respond after periods of inactivity.

👨‍💻 Developer

Kartik Prakash Mathpati

Computer Engineering | Python | FastAPI | AI | MCP

GitHub: https://github.com/Kartik2473

⸻

⭐ If you find this project interesting, consider starring the repository!

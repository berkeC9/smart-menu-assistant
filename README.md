# Smart Menu Assistant

Smart Menu Assistant is a web application built for the SENG 461 (Web Programming with Python and Git) course. It helps restaurant guests explore dishes based on ingredients, allergens, calorie targets, and dietary preferences through an interactive menu interface and an AI-powered chat assistant.

## Problem Statement

People with food allergies (such as peanut, dairy, gluten, or seafood allergies) or specific dietary preferences (such as vegan, vegetarian, or low-calorie diets) often struggle to check every ingredient on a restaurant menu. Smart Menu Assistant combines deterministic allergen filtering with an AI conversational interface so users can ask questions in natural language (for example, "I have a peanut allergy and want something light, what can I eat?") and receive safe dish recommendations.

## Key Features

- **Ingredient and Allergen Filtering:** Filter menu items by excluding specific allergens (`peanut`, `tree_nut`, `dairy`, `gluten`, `egg`, `soy`, `seafood`, `sesame`) including cross-contamination warnings (`may_contain_traces`).
- **Dietary and Calorie Filters:** Browse dishes by category, vegan/vegetarian labels, gluten-free status, spice level, and calorie limits.
- **AI Chat Assistant:** Ask questions in natural language. The backend filters the menu for safety before sending the allowed dishes to the language model API, preventing unsafe food suggestions.
- **Interactive Dish Cards:** View full ingredient breakdowns, allergen badges, and nutrition facts both in the main menu grid and inside chat responses.

## Technology Stack

- **Backend:** Python, FastAPI, SQLAlchemy, SQLite, Pydantic
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (ES6 modules), Bootstrap 5
- **AI Integration:** External LLM API (Google Gemini / OpenAI compatible REST client) with rule-based allergen pre-filtering
- **Testing:** Pytest

## Project Structure

```text
smart-menu-assistant/
├── .github/
│   ├── CODEOWNERS
│   └── pull_request_template.md
├── src/
│   ├── backend/
│   │   ├── api/            # FastAPI route handlers (menu, allergens, chat)
│   │   ├── models/         # Database models and Pydantic schemas
│   │   ├── services/       # Business logic, allergen guard, and AI client
│   │   └── data/           # Initial seed menu data
│   └── frontend/
│       ├── css/            # Stylesheets for layout and chat widget
│       └── js/             # Frontend modules (api, menu, filters, chat)
├── tests/                  # Automated unit and API tests
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Team Members (Group 6)

- **Berke Cinkol** (`@berkeC9`) - Core Backend Setup, Allergen Guard Service, and AI Assistant API
- **Enes Safa Akca** (`@en3sa`) - Database Models, Menu Seed Dataset, and Menu API Endpoints
- **Muhammed Fatih Erayman** (`@Fatigue03`) - Frontend Layout, Menu Cards, Dish Modals, and Filter UI
- **Sevket Baran Aydogdu** (`@barnless`) - Frontend Chat Widget, API Client Module, and Test Suite

## Local Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/berkeC9/smart-menu-assistant.git
   cd smart-menu-assistant
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and add your API key:
   ```bash
   cp .env.example .env
   ```

5. Run the development server:
   ```bash
   uvicorn src.backend.main:app --reload
   ```
   Open `http://127.0.0.1:8000` for the web interface or `http://127.0.0.1:8000/docs` for interactive Swagger API docs.

## Running Tests

Run the automated test suite with Pytest:

```bash
pytest -v
```

## API Documentation

### `GET /api/health`
Returns service health and configuration status.

```bash
curl http://127.0.0.1:8000/api/health
```

### `GET /api/allergens`
Returns all supported allergen codes (`peanut`, `tree_nut`, `dairy`, `gluten`, `egg`, `soy`, `seafood`, `sesame`), descriptions, and matching keywords. Use `GET /api/allergens/{allergen_code}` for a single allergen.

```bash
curl http://127.0.0.1:8000/api/allergens
```

### `GET /api/categories`
Returns the list of supported menu categories (`starter`, `soup`, `salad`, `main`, `side`, `dessert`, `beverage`).

```bash
curl http://127.0.0.1:8000/api/categories
```

### `GET /api/menu`
Returns a filtered list of dishes (`list[DishResponse]`).

**Query parameters:**
- `search` — Search in dish name, description, or ingredients.
- `category` — Filter by category (supports singular or plural forms such as `salad` / `salads`).
- `exclude_allergens` — Comma-separated or repeated allergen codes (e.g. `peanut,dairy`).
- `exclude_traces` — Exclude dishes with matching `may_contain_traces` warnings (default: `true`).
- `diets` — Comma-separated dietary flags (`vegan`, `vegetarian`, `gluten_free`).
- `max_calories` — Upper calorie limit per serving.
- `max_spice_level` — Maximum spice level (`0`-`3` or `none`, `mild`, `medium`, `hot`).
- `sort` — Sort order (`calorie-asc`, `calorie-desc`, `name-asc`, `price-asc`, `price-desc`).

```bash
curl "http://127.0.0.1:8000/api/menu?exclude_allergens=peanut,dairy&exclude_traces=true&max_calories=450&sort=calorie-asc"
```

### `GET /api/menu/{id}`
Returns full details, ingredients, allergen warnings, and nutrition facts for a single dish by ID (`404` if not found).

```bash
curl http://127.0.0.1:8000/api/menu/1
```

### `POST /api/chat`
Filters the menu deterministically for safety before sending allowed dishes to the LLM and returning safe recommendations.

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "I have a peanut allergy and want something light, what can I eat?",
    "exclude_allergens": ["peanut"],
    "exclude_traces": true,
    "diets": [],
    "max_calories": 450,
    "history": []
  }'
```

## Git Workflow

This project follows GitHub Flow:
- `main` is protected and always deployable.
- All work is done in short-lived branches (`feature/...`, `fix/...`, `docs/...`, `test/...`) created from `main`.
- Every change requires a Pull Request linked to an Issue and at least one review approval before merging.

# Smart Menu Assistant

Smart Menu Assistant is a web application built for the SENG 461 (Web Programming with Python and Git) course. It helps restaurant guests explore dishes and beverages based on ingredients, allergens, nutrition macros, calorie limits, and dietary preferences through an interactive menu interface and an AI-powered chat assistant.

## Problem Statement

People with food allergies (such as peanut, tree nut, dairy, gluten, or seafood allergies) or specific dietary preferences (such as vegan, vegetarian, or low-calorie diets) often have to inspect every ingredient on a restaurant menu manually. Relying on an unguarded language model alone is risky because it can overlook hidden ingredients or cross-contamination warnings. Smart Menu Assistant solves this by combining deterministic allergen pre-filtering (`allergen_guard.py`) with a conversational AI interface (`ai_service.py`) so guests can ask questions in natural language and only receive verified safe recommendations.

## Screenshots

### Menu Grid and Sticky Left Filter Sidebar
![Menu Grid and Left Filter Sidebar](docs/screenshots/menu-overview.jpg)

### Allergen-Aware Chat Assistant and Dish Cards
![Chat Assistant Recommendations](docs/screenshots/chat-assistant.jpg)

## Key Features

- **Deterministic Allergen and Trace Filtering:** Exclude any of the 8 tracked allergens (`peanut`, `tree_nut`, `dairy`, `gluten`, `egg`, `soy`, `seafood`, `sesame`) with optional cross-contamination filtering (`may_contain_traces`).
- **Category, Dietary, and Macro Controls:** Browse 22 dishes and beverages across 7 categories (`starter`, `soup`, `salad`, `main`, `side`, `dessert`, `beverage`), filter by `vegan`, `vegetarian`, and `gluten_free` tags or calorie caps, and sort in ascending or descending order by **price, calories, protein, carbs, fat, spice level, or name**.
- **Guarded AI Chat Assistant:** Ask questions in English or Turkish. The backend extracts allergen and dietary constraints across the conversation history and filters out unsafe items before calling the LLM API, with automatic local fallback ranking when no API key is configured.
- **Interactive Dish Cards and Modals:** Inspect full ingredient lists, calorie and macro breakdowns, spice badges, and allergen/trace alerts from both the menu grid and in-chat recommendation cards.
- **SQLite Interaction Logging:** Records chat turns, active allergen exclusions, and recommended dish IDs in a local SQLite database (`chat_logs` table).

## Technology Stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn, Pydantic, `sqlite3` (Python standard library)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (ES6 modules), Bootstrap 5.3
- **AI Integration:** Google Gemini REST API (`gemini-3.1-flash-lite` default) and OpenAI/Groq-compatible REST client via `httpx`, paired with rule-based allergen pre-filtering and deterministic fallback
- **Testing:** Pytest (107 unit and API integration tests)

## Project Structure

```text
smart-menu-assistant/
├── .github/
│   ├── CODEOWNERS
│   └── pull_request_template.md
├── docs/
│   └── screenshots/
│       ├── chat-assistant.jpg
│       └── menu-overview.jpg
├── src/
│   ├── backend/
│   │   ├── api/
│   │   │   ├── allergen_routes.py   # /api/allergens endpoints
│   │   │   ├── chat_routes.py       # POST /api/chat endpoint
│   │   │   └── menu_routes.py       # /api/menu and /api/categories endpoints
│   │   ├── data/
│   │   │   └── seed_menu.json       # 22 dishes and beverages with nutrition and allergen data
│   │   ├── models/
│   │   │   ├── database.py          # SQLite chat_logs persistence helpers
│   │   │   └── schemas.py           # Pydantic request and response models
│   │   ├── services/
│   │   │   ├── ai_service.py        # LLM prompt builder, REST clients, and local fallback
│   │   │   ├── allergen_guard.py    # Deterministic safety filter and NL constraint parser
│   │   │   └── menu_service.py      # Menu loading, filtering, and sorting logic
│   │   ├── config.py                # Environment settings loader
│   │   └── main.py                  # FastAPI app factory and static file mounts
│   └── frontend/
│       ├── css/
│       │   ├── chat.css             # Floating chat widget styles
│       │   └── main.css             # Sidebar, dish cards, modal, and responsive styles
│       ├── images/
│       │   └── dishes/              # Local dish and beverage photographs (22 items)
│       ├── js/
│       │   ├── api.js               # Fetch client with timeout and caching
│       │   ├── chat.js              # Chat assistant widget and dish card events
│       │   ├── filters.js           # Sidebar filter state, badge counter, and sorting
│       │   └── menu.js              # Menu grid renderer and dish detail modal
│       └── index.html               # Main responsive Bootstrap 5 interface
├── tests/
│   ├── test_allergen_guard.py       # Unit tests for safety filtering and NL parser
│   ├── test_chat_api.py             # Integration tests for /api/chat, LLM safety, and SQLite
│   └── test_menu_api.py             # Integration tests for menu, allergen, and health routes
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Team Members (Group 6)

- **Berke Cinkol** (`@berkeC9`) - Core Backend Setup, Allergen Guard Service, and AI Assistant API
- **Enes Safa Akca** (`@en3sa`) - SQLite Persistence, Menu Seed Dataset, Menu API Endpoints, and Documentation
- **Muhammed Fatih Erayman** (`@Fatigue03`) - Frontend Layout, Menu Cards, Dish Modals, and Filter Controls
- **Sevket Baran Aydogdu** (`@barnless`) - Frontend Chat Widget, Sidebar Styling, API Client Module, and Test Suite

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

4. Copy `.env.example` to `.env` and set your API key (optional; if omitted, the assistant runs in deterministic local fallback mode):
   ```bash
   cp .env.example .env
   ```

5. Start the development server:
   ```bash
   uvicorn src.backend.main:app --reload
   ```
   Open `http://127.0.0.1:8000` for the web application or `http://127.0.0.1:8000/docs` for interactive OpenAPI documentation.

## Running Tests

Run the full automated test suite (107 tests) with Pytest:

```bash
pytest -v
```

## API Documentation

### `GET /api/health`
Returns service health, version (`1.0.2`), and active environment.

```bash
curl http://127.0.0.1:8000/api/health
```

### `GET /api/allergens`
Returns all 8 supported allergen definitions (`peanut`, `tree_nut`, `dairy`, `gluten`, `egg`, `soy`, `seafood`, `sesame`) with descriptions and matching keywords. Use `GET /api/allergens/{allergen_code}` for a single allergen.

```bash
curl http://127.0.0.1:8000/api/allergens
```

### `GET /api/categories`
Returns the 7 menu categories (`starter`, `soup`, `salad`, `main`, `side`, `dessert`, `beverage`).

```bash
curl http://127.0.0.1:8000/api/categories
```

### `GET /api/menu`
Returns a filtered and sorted list of available dishes (`list[DishResponse]`).

**Query parameters:**
- `search`: Case-insensitive search across dish names, descriptions, and ingredients.
- `category`: Category filter supporting both singular and plural forms (for example `soup` / `soups`, `beverage` / `beverages`).
- `exclude_allergens`: Comma-separated or repeated allergen codes (for example `peanut,dairy`).
- `exclude_traces`: When `true` (default), also excludes items with matching `may_contain_traces` warnings.
- `diets`: Comma-separated dietary flags (`vegan`, `vegetarian`, `gluten_free`).
- `max_calories`: Maximum calories per serving (`> 0`).
- `max_spice_level`: Maximum spice level (`0`-`3` or `none`, `mild`, `medium`, `hot`).
- `sort`: Sort order supporting `price-asc`, `price-desc`, `calorie-asc`, `calorie-desc`, `protein-asc`, `protein-desc`, `carbs-asc`, `carbs-desc`, `fat-asc`, `fat-desc`, `spice-asc`, `spice-desc`, `name-asc`, and `name-desc`.

```bash
curl "http://127.0.0.1:8000/api/menu?exclude_allergens=peanut,dairy&exclude_traces=true&max_calories=450&sort=protein-desc"
```

### `GET /api/menu/{dish_id}`
Returns full details, ingredients, allergen warnings, and nutrition facts for a single dish by ID (`404` if not found).

```bash
curl http://127.0.0.1:8000/api/menu/1
```

### `POST /api/chat`
Combines active sidebar filters with natural language constraints from the current message and conversation history, filters the menu for safety before calling the configured LLM, logs the interaction to SQLite, and returns verified dish recommendations.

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
- All changes are developed in short-lived branches (`feature/...`, `fix/...`, `docs/...`, `test/...`) created from `main`.
- Every change is merged via a reviewed Pull Request and tagged with semantic releases (`v0.1.0` through `v1.0.2`).

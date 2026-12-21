# FinAgent — AI-Powered Personal Finance & Budgeting Agent

An agentic personal finance platform:

- **Auto-categorization agent** — a LangChain + OpenAI powered agent classifies every transaction into a spending category (falls back to a deterministic keyword classifier if no API key is set, so the app works out of the box).
- **Real-time anomaly detection** — a scikit-learn `IsolationForest` model scores each user's transactions and flags unusual spending, generating natural-language budgeting alerts (LLM-written when a key is configured, template-based otherwise).
- **Conversational RAG interface** — ask natural-language questions about your finances ("How much did I spend on dining last month?"). Transactions/budgets are embedded and retrieved with LangChain + FAISS, then answered by an LLM grounded in your actual data. Falls back to a deterministic analytics responder without an API key.

**Stack:** Django + Django REST Framework + SimpleJWT (backend/API), React + Vite (frontend), PostgreSQL (or SQLite by default), LangChain + OpenAI, scikit-learn.

---

## 1. Project layout

```
finance-agent/
  backend/     Django REST API (auth, transactions, budgets, chat)
  frontend/    React (Vite) single-page app
```

## 2. Backend setup

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # edit as needed (see below)

python manage.py migrate
python manage.py createsuperuser        # optional, for /admin/
python manage.py seed_demo_data         # optional: creates demo/demopass123 with sample data + alerts

python manage.py runserver              # http://127.0.0.1:8000
```

### Environment variables (`backend/.env`)

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key | dev key provided |
| `DEBUG` | Debug mode | `True` |
| `USE_POSTGRES` | Use PostgreSQL instead of SQLite | `False` |
| `DB_NAME`/`DB_USER`/`DB_PASSWORD`/`DB_HOST`/`DB_PORT` | PostgreSQL connection (only if `USE_POSTGRES=True`) | — |
| `OPENAI_API_KEY` | Enables the LLM agent, anomaly-alert writing, and RAG chat | empty (fallback logic is used) |
| `OPENAI_MODEL` | Chat model to use | `gpt-4o-mini` |
| `FRONTEND_URL` | Allowed CORS origin for the React app | `http://localhost:5173` |

The app **runs fully without an OpenAI key** — categorization uses keyword rules, alerts use templates, and chat uses a deterministic analytics responder. Add a real key to unlock the LLM-powered agent, natural-language alerts, and RAG chat.

### Using PostgreSQL instead of SQLite

1. Create a database: `createdb finance_agent` (or via `psql`).
2. In `backend/.env`, set `USE_POSTGRES=True` and fill in `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.
3. A ready-to-use `docker-compose.yml` is included at the project root — run `docker compose up -d` to start a local Postgres instance matching those defaults.
4. Run `python manage.py migrate` again.

## 3. Frontend setup

```bash
cd frontend
npm install
cp .env.example .env            # VITE_API_BASE_URL, defaults to http://127.0.0.1:8000/api
npm run dev                     # http://localhost:5173
```

Log in with the seeded demo account (`demo` / `demopass123`) or register a new user from the UI.

## 4. Running in VS Code

1. Open the `finance-agent` folder in VS Code.
2. Open two integrated terminals:
   - Terminal 1: `cd backend && source venv/bin/activate && python manage.py runserver`
   - Terminal 2: `cd frontend && npm run dev`
3. Visit `http://localhost:5173`.

Recommended VS Code extensions: Python, Pylance, ES7+ React/Redux snippets, ESLint.

## 5. Key API endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register/` | Create an account |
| POST | `/api/auth/login/` | Get JWT access/refresh tokens |
| POST | `/api/auth/refresh/` | Refresh access token |
| GET | `/api/auth/me/` | Current user profile |
| GET/POST | `/api/transactions/` | List / create transactions (auto-categorized + anomaly-checked on create) |
| POST | `/api/transactions/bulk_import/` | Bulk-import a list of transactions |
| GET | `/api/transactions/summary/` | Income/expense/category summary |
| POST | `/api/transactions/rerun_anomaly_detection/` | Re-run the IsolationForest pass |
| GET/PATCH | `/api/transactions/alerts/` | List / mark-read anomaly alerts |
| GET/POST | `/api/budgets/` | Manage monthly category budgets |
| GET | `/api/chat/history/` | Chat history |
| POST | `/api/chat/ask/` | Ask the RAG assistant a question |
| DELETE | `/api/chat/clear/` | Clear chat history |

## 6. How the agentic pieces work

- `transactions/services/categorizer.py` — LangChain `ChatOpenAI` call with a strict JSON-output prompt; validated against the app's fixed category list; falls back to keyword rules on any error or missing API key.
- `transactions/services/anomaly.py` — builds per-user features (amount, day-of-week, category-relative deviation) and fits a `sklearn.ensemble.IsolationForest` on the fly; anomalous transactions get an LLM-written (or templated) natural-language alert.
- `transactions/services/pipeline.py` — orchestrates categorize → detect anomalies → create `Alert` rows; invoked automatically whenever a transaction is created.
- `chatbot/services/rag_engine.py` — converts transactions/budgets into short text documents, embeds them with `OpenAIEmbeddings`, builds an in-memory FAISS index per request, retrieves the most relevant documents for the question, and asks `ChatOpenAI` to answer grounded only in that context (RAG). Falls back to a deterministic pandas/ORM-based analytics answer without an API key.

## 7. Notes

- Default database is SQLite so the project runs immediately with zero external services; switch to PostgreSQL via the `.env` flags above for a production-like setup.
- All secrets live in `.env` files (gitignored) — never commit real API keys.

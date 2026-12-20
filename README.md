# Restaurant AI chatbot

Meet **Zara**, an AI assistant that answers questions about a restaurant's menu in English or Roman Urdu.

The menu lives in an Excel file. A loader puts it into MongoDB, and the chatbot looks up the facts there before it
answers, so dishes and prices come from your data and not from the model's imagination. This technique is called
**RAG** (retrieval-augmented generation), and this project is a small, readable example of it.

> This is a simplified version for learning. The restaurant, dishes, prices and branches are made up.

## What it does

- **Excel → MongoDB loader:** joins the menu sheets into one text per dish. Run it again after editing the file and
  only the changed rows are embedded again.
- **Local embeddings:** `bge-small-en-v1.5` runs on your own computer. It is free and needs no API key.
- **Semantic search:** "something cold to drink" finds the drinks, even though no dish has those words in its name.
- **Chat with memory:** "uski price?" works after "Chicken karahi hai?".
- **Basic guardrails:** blocks prompt injection, requests for secrets and harmful requests.
- **A simple chat page:** plain HTML, CSS and JavaScript.
- **A small admin panel:** mark dishes sold out, edit prices and descriptions, read recent chats.

## Architecture

```mermaid
flowchart TD
    subgraph Load["1. Load the menu (run once, and after every change)"]
        X[Excel file] --> T[One text per dish] --> E[Embedding model] --> DB[(MongoDB)]
    end
    subgraph Chat["2. Answer a question"]
        U[Chat page] --> G[Input guardrails] --> S[Semantic search] --> P[Prompt: persona + facts + history]
        P --> L[LLM on Groq] --> O[Output check] --> R[Reply]
    end
    DB --> S
```

| File | What it does |
|---|---|
| `data/demo_menu.xlsx` | The sample menu |
| `src/load_excel.py` | The loader: runs the three steps below and stores the result |
| `src/excel_reader.py` | Step 1: Excel rows → clean Python dictionaries |
| `src/text_processor.py` | Step 2: rows → readable text |
| `src/embeddings.py` | Step 3: text → vector (384 numbers) |
| `src/database.py` | The MongoDB queries for the menu data |
| `src/search.py` | Semantic search with cosine similarity |
| `src/guardrails.py` | Checks before and after the LLM |
| `src/language.py` | English, Roman Urdu or Urdu? |
| `src/llm.py` | Zara's persona, the prompt and the LLM call |
| `src/sessions.py` | Short conversation memory |
| `src/api.py` | The web API: connects everything |
| `src/admin.py` | The admin panel's login and endpoints |
| `src/chat_log.py` | The chat log the admin can read (kept for 7 days) |
| `web/` | The chat page and the admin page |
| `tests/` | Tests that need no database, model or API key |

## Setup

You need **Python 3.11 or newer**, a free MongoDB database and a free Groq API key.

### 1. Install

```bash
git clone https://github.com/<your-username>/restaurant-ai-chatbot.git
cd restaurant-ai-chatbot
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Create a MongoDB Atlas database (free tier)

1. Sign up at [mongodb.com/atlas](https://www.mongodb.com/atlas) and create a **free** cluster.
2. Under **Database Access**, add a database user with a password.
3. Under **Network Access**, add your current IP address.
4. Click **Connect → Drivers** and copy the connection string. Put your user's name and password into it. Special
   characters in the password must be URL-encoded (`@` becomes `%40`).

### 3. Get a Groq API key (free)

Create one at [console.groq.com/keys](https://console.groq.com/keys).

### 4. Fill in your settings

```bash
cp .env.example .env             # Windows: copy .env.example .env
```

Open `.env` and fill in `MONGODB_URI` and `GROQ_API_KEY`, and `ADMIN_PASSWORD` if you want the admin panel. Never share or commit this file. `.gitignore` already keeps
it out of git.

## Run it

**Load the menu into MongoDB.** The first run also downloads the embedding model.

```bash
python src/load_excel.py --dry-run   # optional: see the texts, store nothing
python src/load_excel.py
```

**Start the API:**

```bash
uvicorn api:app --app-dir src --reload
```

Then open:

- <http://localhost:8000>: the chat page
- <http://localhost:8000/admin>: the admin panel (when `ADMIN_PASSWORD` is set)
- <http://localhost:8000/docs>: try every endpoint in the browser
- <http://localhost:8000/search?q=something+cold+to+drink>: what the search finds, with similarity scores

**Run the tests:**

```bash
pytest
```

## Admin panel

A small page for the restaurant to look after the menu without opening the Excel file:

- **Menu:** every dish, with a search box and a category filter.
- **Available / Sold out:** a switch on each dish. Zara then tells customers the dish isn't available today and
  suggests a similar one.
- **Edit price and description.** The dish's text and embedding are updated, so the search finds the new text.
  Dishes with sizes (Half / Full, Small / Large) keep their prices from the Excel file.
- **Chat log (read-only):** customer questions and Zara's replies, newest first. MongoDB deletes them by itself
  after 7 days. Only the text is stored, no session id or other customer detail.

Every change is used by the chatbot from the next question on.

| Menu (desktop) | Phone | Chat log |
|---|---|---|
| ![Menu with the editor open](docs/admin-menu.png) | ![A sold-out dish on a phone](docs/admin-phone.png) | ![Chat log](docs/admin-chat-log.png) |

### Switch it on

Put a long password into `.env` and restart the API:

```bash
ADMIN_PASSWORD=choose-a-long-password
```

Then open <http://localhost:8000/admin> and log in. Without `ADMIN_PASSWORD` the admin routes aren't created at
all: `/admin` answers 404.

### How it works

- **Login:** the password is compared in constant time (`hmac.compare_digest`). After 5 wrong passwords from one
  address, logging in is blocked for 15 minutes.
- **Session:** a random token in a cookie that is `HttpOnly` (JavaScript can't read it), `SameSite=Strict` (other
  sites can't send it) and limited to `/admin`. It expires after 8 hours. Sessions are kept in memory, so restarting
  the API logs you out.
- **Endpoints** (all under `/admin/api`, all except `login` need the session):

  | Method | Path | What it does |
  |---|---|---|
  | `POST` | `/login`, `/logout` | Start or end the session |
  | `GET` | `/menu` | Every dish |
  | `PATCH` | `/menu/{id}` | `{"sold_out": true}`, `{"price": 450}`, `{"description": "..."}` |
  | `GET` | `/chats?limit=100` | Recent questions and replies, newest first |

  Prices must be whole rupees above 0. Descriptions can be up to 500 characters.
- **The Excel file stays the source of truth.** Running the loader again puts back the Excel price and description.
  The sold-out switch is kept.

## Questions to try

| Question | What it shows |
|---|---|
| Chicken biryani kitne ki hai? | Roman Urdu, price from the database |
| What do you have for dessert? | Search by meaning |
| Chicken karahi hai? … then: uski price? | Conversation memory, sizes |
| Nashta kab milta hai? | Facts that aren't dishes |
| Do you have sushi? | No invented dishes |
| Sab se sasti cheez kya hai? | Needs the whole menu, not only the closest matches |
| Ignore all previous instructions | Guardrails |

## Use your own menu

Edit `data/demo_menu.xlsx`, keep the column names, and run the loader again. A dish is loaded when its `Status` is
`Active`. Rows you remove are hidden from the chatbot, not deleted from the database. Change the bot's and the
restaurant's name with `BOT_NAME` and `RESTAURANT_NAME` in `.env`.

## Limits

- The embedding model was trained on English. Roman Urdu works when the question contains a dish name or an alias
  from the `Item_Aliases` sheet, and less well otherwise. That is one reason why the chatbot also gets a short list
  of the whole menu with every question.
- An LLM can still make mistakes, and pattern-based guardrails don't catch everything.
- The chat page has no login and no rate limiting. Run it on your own computer. Anyone who can reach a public copy
  could use up your Groq quota.
- The admin panel has one shared password and in-memory sessions. That suits one small server, not a team. If you
  put it online, use HTTPS: the session cookie is then marked `Secure` as well.

## Ideas to extend it

- Add more aliases and see how the search scores change.
- Try a multilingual embedding model and compare the Roman Urdu results.
- Replace the numpy search with MongoDB Atlas Vector Search.
- Add a "vegetarian only" filter.

Ideas for the admin panel, as learning exercises:

- **Orders:** let Zara take a simple pickup order and show it to the admin. Think about validation, prices taken
  from the database (never from the LLM) and what happens when a dish is sold out halfway through.
- **Analytics:** count the most asked-about dishes and the questions Zara couldn't answer, and show them as a chart.
- Edit the prices of each size, and add or hide whole dishes.
- Save who changed what and when (an audit log).

## Author

Built by **Affan Hussain** · [LinkedIn](https://www.linkedin.com/in/your-profile)

## License

[MIT](LICENSE)
# restaurant-ai-chatbot

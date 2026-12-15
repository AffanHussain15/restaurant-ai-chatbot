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
| `web/` | The chat page |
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

Open `.env` and fill in `MONGODB_URI` and `GROQ_API_KEY`. Never share or commit this file. `.gitignore` already keeps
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
- <http://localhost:8000/docs>: try every endpoint in the browser
- <http://localhost:8000/search?q=something+cold+to+drink>: what the search finds, with similarity scores

**Run the tests:**

```bash
pytest
```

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
- There is no login and no rate limiting. Run it on your own computer. Anyone who can reach a public copy could use
  up your Groq quota.

## Ideas to extend it

- Add more aliases and see how the search scores change.
- Try a multilingual embedding model and compare the Roman Urdu results.
- Replace the numpy search with MongoDB Atlas Vector Search.
- Add a "vegetarian only" filter.

## Author

Built by **Affan Hussain** · [LinkedIn](https://www.linkedin.com/in/your-profile)

## License

[MIT](LICENSE)
# restaurant-ai-chatbot

# Q&A Bot — Semantic RAG + Groq + DuckDuckGo

AI-powered Q&A bot using **Groq** (Llama 3 70B), **semantic RAG** with cosine similarity for routing, and **DuckDuckGo** web search when similarity is below threshold.

## Features

- **Groq inference**: Llama 3 70B via [Groq API](https://console.groq.com/docs) for fast answers.
- **Semantic RAG**: Knowledge base stored in JSON; each Q&A is embedded with **sentence-transformers** (`all-MiniLM-L6-v2`). Queries are embedded and matched by **cosine similarity**; above-threshold matches use the knowledge base as context.
- **DuckDuckGo fallback**: When best similarity is below the threshold, the bot uses **DuckDuckGo** web search and passes snippets to the LLM.
- **Frontend**: Single-page chat UI served by the backend.

## Project layout

```
mp/
├── data/
│   └── knowledge_base.json   # Q&A items (edit to extend)
├── backend/
│   ├── config.py             # GROQ_API_KEY, thresholds, paths
│   ├── rag.py                # Embeddings + cosine similarity + retrieval
│   ├── services.py           # Groq chat + DuckDuckGo search
│   └── main.py               # FastAPI app + /chat
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── requirements.txt
├── .env.example
└── README.md
```

## Setup

**For detailed step-by-step instructions (including fixing "Python was not found" on Windows), see [RUNNING.md](RUNNING.md).**

1. **Python 3.10+** and a virtualenv:

   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   # Or: venv\Scripts\activate
   # macOS/Linux:
   # source venv/bin/activate
   ```
   If `python` is not found, try `py -m venv venv` (Windows). See RUNNING.md for full details.

2. **Install dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

   (First run will download the sentence-transformers model.)

3. **Groq API key**:

   - Create a key at [console.groq.com/keys](https://console.groq.com/keys).
   - Copy `.env.example` to `.env` and set:

   ```env
   GROQ_API_KEY=your_key_here
   ```

## Run

From the project root:

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000** in a browser. The page is the chat UI; the backend serves it and handles `/chat` and `/health`.

## Configuration (optional)

In `.env` or environment:

| Variable | Default | Description |
|----------|---------|-------------|
| `GROQ_API_KEY` | (required) | Groq API key |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Chat model |
| `SIMILARITY_THRESHOLD` | `0.72` | Use knowledge base if best cosine similarity ≥ this |
| `TOP_K_RETRIEVAL` | `3` | Max number of KB chunks to pass as context |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model |

## Knowledge base

- Edit `data/knowledge_base.json`: add objects to `items` with `id`, `question`, and `answer`.
- Restart the app so it reloads the file and recomputes embeddings.

## API

- **POST /chat**  
  Body: `{ "message": "your question", "history": [] }`  
  Returns: `{ "answer": "...", "source": "knowledge_base" | "web_search", "similarity_score": 0.xx or null }`

- **GET /health**  
  Returns `{ "status": "ok" }`.

## Tech summary

- **Groq**: [Quickstart](https://console.groq.com/docs/quickstart), [API Reference](https://console.groq.com/docs/api-reference). Chat completions with `messages` and optional `documents`-style context (we pass context in the system message).
- **RAG**: [sentence-transformers](https://www.sbert.net/), cosine similarity for semantic routing; threshold decides KB vs web.
- **Web search**: [duckduckgo-search](https://pypi.org/project/duckduckgo-search/) (`DDGS().text()`); fallback when similarity is low.

# research-assistant

Ask questions about your own documents. Four agents work on each answer: one finds the relevant
passages, one writes a draft, one checks it against the source and one corrects it if needed.

```mermaid
graph LR
    question([question]) --> researcher
    researcher -->|found| summarizer
    researcher -->|nothing found| done([answer])
    summarizer --> critic
    critic -->|no gaps| done
    critic -->|gaps| editor
    editor --> done
```

| Agent | What it does |
| --- | --- |
| Researcher | Turns follow-up questions into standalone queries and searches the selected documents |
| Summarizer | Writes an answer using only the passages found |
| Critic | Looks for unsupported claims and missing information |
| Editor | Runs only when the critic finds gaps, and corrects the answer |

## Features

- PDF, DOCX, HTML and TXT files (scanned PDFs need OCR first)
- Search in all documents or only some of them
- Follow-up questions, with conversations stored in SQLite
- Each answer shows the passages it was based on and what the agents did
- The review step can be turned off for faster answers

## Stack

- **Backend:** Python, FastAPI, LangGraph, FAISS, SQLite, OpenAI (answers), NVIDIA NIM (embeddings)
- **Frontend:** Next.js, TypeScript, Tailwind CSS, TanStack Query
- **Deployment:** Docker Compose, with one image per service

## Setup

You need an [OpenAI API key](https://platform.openai.com/api-keys) for the answers and an
[NVIDIA API key](https://build.nvidia.com) for the embeddings. Copy `.env.example` to `.env` and set
`OPENAI_API_KEY` and `NVIDIA_API_KEY`.

### With Docker

```bash
docker compose up --build
```

Open http://localhost:3000. Documents and conversations are kept in a Docker volume, so they survive
restarts. `docker compose down` stops everything, and `docker compose down -v` also deletes the data.

### Without Docker

You need Python 3.12+ and Node.js 22+.

Backend, on http://localhost:8000:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend, on http://localhost:3000:

```bash
cd frontend
npm install
npm run dev
```

The full text of your documents is sent to NVIDIA to create embeddings, and the passages found for
each question are sent to OpenAI to write the answer. The indexes,
conversations and logs stay on your computer, in `backend/data` or in the Docker volume. The API has
no authentication, so do not expose it to the internet as it is.

## API

Interactive docs are at http://localhost:8000/docs.

| Endpoint | Description |
| --- | --- |
| `GET /documents` | List documents |
| `POST /documents` | Upload and index a file. The same filename replaces the previous one |
| `DELETE /documents/{doc_id}` | Delete a document |
| `POST /ask` | Ask a question |
| `GET /sessions`, `POST /sessions` | List or create conversations |
| `GET /sessions/{session_id}` | Conversation with its messages |
| `DELETE /sessions/{session_id}` | Delete a conversation |
| `GET /workflow/diagram` | Agent graph as a Mermaid diagram |
| `GET /stats` | Document and conversation totals |
| `GET /health` | Health check |

## Tests

They run offline, without API keys:

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

## Credits

Inspired by [AI-Research-Assistant](https://github.com/divyeshmutha12/AI-Research-Assistant) by
divyeshmutha12.

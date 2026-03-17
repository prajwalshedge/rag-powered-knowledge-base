# 🧠 AI Knowledge Workspace

A production-grade **Retrieval-Augmented Generation (RAG)** application that lets you upload documents and chat with them using OpenAI GPT-4o.

---

## ✨ Features

- **Document ingestion** — Upload PDF, DOCX, and TXT files
- **RAG pipeline** — Semantic search over your documents using FAISS + OpenAI embeddings
- **Streaming chat** — Real-time token streaming via Server-Sent Events
- **Source citations** — Every answer cites the exact document and page number
- **Query rewriting** — Resolves follow-up questions using conversation history
- **Auth** — JWT access + refresh tokens with DB-level revocation
- **Rate limiting** — Per-IP and per-user sliding window limits
- **Structured logging** — JSON logs with request-ID correlation
- **Docker** — One command to run the full stack

---

## 🏗️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI (Python 3.11) |
| Frontend | Next.js 14 (React, Tailwind CSS) |
| Database | PostgreSQL 16 |
| Vector DB | FAISS (abstracted — swap to Pinecone) |
| LLM | OpenAI GPT-4o |
| Embeddings | OpenAI text-embedding-3-small |
| Auth | JWT (python-jose + bcrypt) |
| Containerisation | Docker + Docker Compose |

---

## 🚀 Quick Start (Docker)

### 1. Clone the repo

```bash
git clone https://github.com/prajwalshedge/rag-powered-knowledge-base.git
cd rag-powered-knowledge-base
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and set at minimum:

```env
SECRET_KEY=your-long-random-secret
OPENAI_API_KEY=sk-your-openai-key
POSTGRES_PASSWORD=a-strong-password
```

### 3. Run

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/api/docs |
| PostgreSQL | localhost:5432 |

---

## 🛠️ Local Development (without Docker)

### Backend

```bash
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy and configure env
cp ../.env.example .env
# Edit .env — set DATABASE_URL to your local PostgreSQL instance

# Run
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend

npm install

# Copy env
echo "NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1" > .env.local

npm run dev
```

---

## 📁 Project Structure

```
rag-powered-knowledge-base/
├── backend/
│   ├── app/
│   │   ├── api/v1/routers/     # Auth, Documents, Chat endpoints
│   │   ├── core/               # Config, logging, exceptions, security
│   │   ├── db/                 # SQLAlchemy session + migrations
│   │   ├── middleware/         # Request logging, rate limiting
│   │   ├── models/             # SQLAlchemy ORM models
│   │   ├── rag/                # Parser, chunker, embedder, FAISS store
│   │   ├── schemas/            # Pydantic request/response schemas
│   │   ├── services/           # Business logic + RAG pipeline
│   │   └── main.py
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── app/                    # Next.js App Router pages
│   ├── components/             # React components
│   ├── services/api.js         # Axios client + all API calls
│   ├── store/                  # Zustand global state
│   └── Dockerfile
│
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 🔌 API Reference

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/register` | Create account |
| POST | `/api/v1/auth/login` | Login, get tokens |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| POST | `/api/v1/auth/logout` | Revoke refresh token |
| GET | `/api/v1/auth/me` | Get current user |
| POST | `/api/v1/documents/upload` | Upload document (async ingestion) |
| GET | `/api/v1/documents` | List documents |
| DELETE | `/api/v1/documents/{id}` | Delete document + vectors |
| POST | `/api/v1/chat/sessions` | Create chat session |
| GET | `/api/v1/chat/sessions` | List sessions |
| GET | `/api/v1/chat/sessions/{id}/messages` | Get message history |
| POST | `/api/v1/chat/sessions/{id}/message` | Send message (SSE stream) |
| DELETE | `/api/v1/chat/sessions/{id}` | Delete session |
| GET | `/api/v1/health` | Health check |

---

## 🧠 RAG Pipeline

```
User query
    │
    ▼
Query rewriting (gpt-4o-mini resolves follow-ups)
    │
    ▼
Embed query (text-embedding-3-small)
    │
    ▼
FAISS similarity search (top-k × 2 candidates)
    │
    ▼
Rerank (dedup + diversity + context budget)
    │
    ▼
Build prompt (structured context blocks + citations)
    │
    ▼
Stream GPT-4o response
    │
    ▼
Persist message + observability metadata
```

---

## 🔒 Security

- Passwords hashed with bcrypt
- JWT access tokens (15 min) + refresh tokens (7 days) with DB revocation
- Rate limiting: 60 req/min global, 20 req/min on chat endpoints
- API docs disabled in production (`ENVIRONMENT=production`)
- Non-root Docker containers
- `.env` never committed — use `.env.example` as template

---

## 📊 Observability

Every assistant message stores:
- `token_count` — LLM tokens used
- `latency_ms` — end-to-end response time
- `retrieval_score` — best FAISS similarity score
- `chunks_retrieved` — number of context chunks used
- `model_name` — which LLM model was used

Every HTTP request logs:
- Method, path, status, latency
- Client IP (X-Forwarded-For aware)
- `X-Request-ID` header for log correlation

---

## 📄 License

MIT

# AwaazAI — Real-Time Multilingual Voice AI Agent Platform

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React_%2B_Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![WebSockets](https://img.shields.io/badge/Streaming-WebSockets-010101?style=for-the-badge)](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API)
[![pgvector](https://img.shields.io/badge/Vector_Search-pgvector-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Gemini](https://img.shields.io/badge/AI-Gemini_%7C_Groq_%7C_OpenRouter-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://ai.google.dev/)

**AwaazAI** is a full-stack, real-time voice-streaming AI platform built for low-latency conversational voice agents in **English, Hindi, and Hinglish**. It combines bidirectional **WebSocket** audio streaming, a **Speech-to-Text (STT) → LLM → Text-to-Speech (TTS)** pipeline, **pgvector** knowledge retrieval (`gemini-embedding-001`), and a **multi-provider LLM fallback architecture** across **Google Gemini, Groq, OpenRouter, and Cloudflare** for high availability.

Live link: https://awaazai-voice-agent-platform.vercel.app/

---

## ✨ Key Features

- **Real-Time Bidirectional Voice Streaming:** Low-latency conversational audio pipeline over **WebSockets** supporting live speech-to-text, LLM reasoning, and natural text-to-speech synthesis.
- **Multilingual Support (English, Hindi & Hinglish):** Built to understand and respond fluidly across English, Hindi, and code-switched Hinglish conversations.
- **Multi-Provider LLM Fallback:** Automatic failover across **Google Gemini**, **Groq**, **OpenRouter**, and **Cloudflare Workers AI** to prevent downtime and absorb rate limits.
- **RAG Knowledge Grounding (`pgvector`):** Uses PostgreSQL with **`pgvector`** and **`gemini-embedding-001`** embeddings so voice agents answer accurately using custom domain knowledge.
- **Modular 3-Service Architecture:** Decoupled **Frontend** (`React + Vite`), **Backend API** (`FastAPI`), and dedicated **Voice Agent** worker (`FastAPI`) for independent scaling.

---

## 🏗️ System Architecture

```text
┌──────────────────────┐     WebSocket / REST      ┌──────────────────────────────────┐
│   Frontend (Vite)    │ ◄───────────────────────► │       Backend API (FastAPI)      │
│  Mic / Audio Stream  │                           │   Auth, Sessions & KB Management │
└──────────┬───────────┘                           └────────────────┬─────────────────┘
           │                                                        │
           │ Real-Time Audio Stream (STT ↔ LLM ↔ TTS)               │ Vector Search
           ▼                                                        ▼
┌──────────────────────────────────┐                       ┌──────────────────────────┐
│      VoiceAgent (FastAPI)        │ ◄───────────────────► │  PostgreSQL + pgvector   │
│    Bidirectional WebSockets      │   Context Retrieval   │ (gemini-embedding-001)   │
└──────────┬───────────────────────┘                       └──────────────────────────┘
           │
           │ Automatic Multi-Provider Fallback
           ▼
┌───────────────────────────────────────────────────────────┐
│   Google Gemini  ──►  Groq  ──►  OpenRouter  ──►  Cloudflare │
└───────────────────────────────────────────────────────────┘
```

### End-to-End Voice Pipeline
1. **Audio Capture & Streaming:** The Vite frontend streams microphone audio chunks over a persistent **WebSocket** connection to the **VoiceAgent** service.
2. **Speech-to-Text (STT):** Incoming audio is transcribed in real time across English, Hindi, or Hinglish.
3. **Semantic Retrieval (`pgvector`):** Queries are embedded using `gemini-embedding-001` and matched against stored knowledge-base vectors in PostgreSQL (`pgvector`).
4. **Resilient LLM Inference:** Context-enriched prompts are routed to the primary LLM (**Google Gemini**) with automatic fallback to **Groq**, **OpenRouter**, and **Cloudflare** on timeout or quota errors.
5. **Text-to-Speech (TTS) Playback:** Generated text responses are converted back to speech and streamed immediately to the client.

---

## 🛠️ Tech Stack

| Component | Technology | Role |
| :--- | :--- | :--- |
| **Frontend** | React, Vite, JavaScript/TypeScript, Web Audio API | Real-time audio capture, playback, and agent dashboard |
| **Backend API** | Python, FastAPI, Uvicorn, Pydantic | REST endpoints, agent configuration, knowledge ingestion |
| **Voice Agent** | Python, FastAPI, WebSockets | Low-latency STT → RAG/LLM → TTS streaming orchestrator |
| **Vector Store** | PostgreSQL + `pgvector` (`gemini-embedding-001`) | Semantic similarity search over domain knowledge |
| **LLM Providers** | Google Gemini, Groq, OpenRouter, Cloudflare | Primary inference + multi-provider fault-tolerant fallback |

---

## 📁 Project Structure

```text
AwaazAI/
├── Backend/                  # Core FastAPI service (REST APIs, KB ingestion, pgvector queries)
│   ├── requirements.txt      # Backend Python dependencies
│   └── .env.example          # Backend environment template
├── VoiceAgent/               # Real-time WebSocket voice pipeline (STT, LLM fallback, TTS)
│   ├── requirements.txt      # VoiceAgent Python dependencies
│   └── .env.example          # VoiceAgent environment template
├── Frontend/                 # React + Vite web client
│   ├── src/                  # Audio streaming hooks, UI components, API clients
│   ├── package.json          # Node dependencies & scripts
│   └── .env.example          # Frontend environment template
└── README.md
```

---

## 🚀 Local Setup & Installation

### Prerequisites
- **Node.js** (v18+)
- **Python** (3.10+)
- **PostgreSQL** with the **`pgvector`** extension enabled (e.g., Supabase or local Postgres)
- API keys for **Google Gemini** (and optional fallback keys for **Groq**, **OpenRouter**, and **Cloudflare**)

### 1. Clone the Repository
```bash
git clone [https://github.com/neha936/AwaazAI.git](https://github.com/neha936/AwaazAI.git)
cd AwaazAI
```

### 2. Backend Setup (FastAPI)
```bash
cd Backend
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

Create a `.env` file inside `Backend/`:
```env
DATABASE_URL=postgresql://user:password@localhost:5432/awaazai
GEMINI_API_KEY=your_gemini_api_key
EMBEDDING_MODEL=models/gemini-embedding-001
FRONTEND_URL=http://localhost:5173
```

Start the Backend server:
```bash
uvicorn main:app --reload --port 8000
```

### 3. VoiceAgent Setup (WebSocket Streaming Service)
Open a second terminal:
```bash
cd VoiceAgent
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

Create a `.env` file inside `VoiceAgent/`:
```env
BACKEND_URL=http://localhost:8000
GEMINI_API_KEY=your_gemini_api_key
GROQ_API_KEY=your_groq_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
CLOUDFLARE_ACCOUNT_ID=your_cloudflare_account_id
CLOUDFLARE_API_TOKEN=your_cloudflare_api_token
```

Start the VoiceAgent server:
```bash
uvicorn main:app --reload --port 8001
```

### 4. Frontend Setup (React + Vite)
Open a third terminal:
```bash
cd Frontend
npm install
```

Create a `.env` file inside `Frontend/`:
```env
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8001
```

Start the Vite dev server:
```bash
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## 🔒 Engineering & Reliability Highlights

- **Zero-Downtime Inference Routing:** Multi-provider fallback chain automatically switches providers upon HTTP 429 rate limits or transient upstream latency spikes.
- **Unified Relational + Vector Storage:** Using `pgvector` inside PostgreSQL eliminates dual-database sync complexity between metadata and embeddings.
- **Isolated Streaming Worker:** Separating `VoiceAgent` from the main `Backend` keeps stateful WebSocket audio streams isolated from standard CRUD/ingestion traffic.

---

## 👩‍💻 Author

**Neha Kumari**  
GitHub: [@neha936](https://github.com/neha936)

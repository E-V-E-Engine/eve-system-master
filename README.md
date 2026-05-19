<div align="center">

# ⚡ E.V.E. System

### **Execution Versatility Engine**

*An AI-orchestrated, distributed multi-worker software engine for intelligent task routing,  
real-time agent coordination, and multi-modal AI processing.*

<br/>

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/Aiven-PostgreSQL-336791?style=for-the-badge&logo=postgresql&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-LLaMA_3.3_70B-F55036?style=for-the-badge)
![Ollama](https://img.shields.io/badge/Ollama-Cloud-black?style=for-the-badge)

</div>

---

## 📐 System Architecture

```
╔══════════════════════════════════════════════════════════════════════════╗
║                        E.V.E. SYSTEM OVERVIEW                           ║
╚══════════════════════════════════════════════════════════════════════════╝

  ┌──────────────────────────────────┐
  │   React Frontend  (Vite)         │   :5173 dev  /  :8000 prod
  └──────────────────┬───────────────┘
                     │ REST API + JWT Cookies
                     ▼
  ┌──────────────────────────────────┐     ┌─────────────────────┐
  │   FastAPI Backend   (:8000)      │◄────│  Nginx Proxy  (:80) │
  │   Auth · Tasks · Workspace API  │     └─────────────────────┘
  │   Prometheus /metrics endpoint   │
  └──────────────────┬───────────────┘
                     │ X-Internal-Key
                     ▼
  ┌──────────────────────────────────────────────────────────────┐
  │            Master Controller  (:8001)                        │
  │  ┌─────────────────────────────────────────────────────┐    │
  │  │  IntelligentRouter                                  │    │
  │  │   ├─ TaskPlanner        ├─ AnswerValidator           │    │
  │  │   ├─ ContextManager     ├─ ConversationMemory        │    │
  │  │   ├─ WorkerHealthMonitor├─ ResponseCache (1hr)       │    │
  │  │   ├─ PerformanceTracker ├─ AgentQueueManager (FIFO)  │    │
  │  │   ├─ WorkspaceStorage   └─ DiskFileStorage           │    │
  │  └─────────────────────────────────────────────────────┘    │
  └──────────┬────────────────────────────────────────────────── ┘
             │  async httpx  /execute
  ┌──────────┼────────────────────────────────────────────────────────┐
  ▼          ▼                  ▼                  ▼                  ▼
:5001     :5002             :5003              :5007
Worker  Worker-Docs      Worker-Analysis   Operator-Alpha
Coding  gemma3:27b-cloud  qwen3.5:397b      kimi-k2.5:cloud
kimi-   + Groq fallback  + Groq fallback   (agentic + tools)
k2.5    + PDF/DOCX gen   + image gen        read/write/exec
+ NVIDIA

  ┌─────────────────────────┐     ┌──────────────────────────┐
  │  Prometheus  (:9090)    │────►│   Grafana  (:3001)       │
  │  scrapes /metrics       │     │   dashboards + alerts     │
  └─────────────────────────┘     └──────────────────────────┘
```

---

## 🗂️ Services & Ports

| Service | Container | Port | Description |
|:---|:---|:---:|:---|
| 🚀 FastAPI Backend | `eve-master-controller` | **8000** | API gateway, auth, workspace, metrics |
| 🧠 Master Controller | `eve-master-controller` | **8001** | AI orchestration & worker coordination |
| 🛡️ Nginx | `eve-security-shield` | **80** | Reverse proxy / edge guard |
| 📊 Prometheus | `eve-prometheus` | **9090** | Metrics scraping |
| 📈 Grafana | `eve-grafana` | **3001** | Monitoring dashboards |
| 💻 Worker-Coding | *(distributed laptop)* | **5001** | Code, debug, image generation |
| 📄 Worker-Documentation | *(distributed laptop)* | **5002** | Docs, PDF/DOCX generation |
| 🔍 Worker-Analysis | *(distributed laptop)* | **5003** | Reasoning, analysis, research |
| ⚙️ Operator-Alpha | *(distributed laptop)* | **5007** | Agentic local file operations |

---

## 🤖 AI Model Stack

| Component | Primary (Ollama Cloud) | Fallback 1 (Groq) | Fallback 2 |
|:---|:---:|:---:|:---|
| **Worker-Coding** | `kimi-k2.5:cloud` | `llama-3.3-70b-versatile` | NVIDIA `kimi-k2-instruct-0905` |
| **Worker-Documentation** | `gemma3:27b-cloud` | `llama-3.3-70b-versatile` | — |
| **Worker-Analysis** | `qwen3.5:397b-cloud` | `llama-3.3-70b-versatile` | — |
| **Operator-Alpha** | `kimi-k2.5:cloud` | — | — |
| **Master Router** | *(Ollama — urgent only)* | `llama-3.3-70b-versatile` (Key1 → Key2) | — |
| **eve-code CLI** | Any local Ollama model | — | — |

> Workers use **Ollama Cloud** as the primary AI provider and fall back to **Groq** automatically if Ollama is unavailable.

---

## 🔧 Workers

<details>
<summary><b>🖥️ Worker-Coding  (port 5001)</b></summary>

- Code generation, debugging, algorithms
- **Image generation** via Pollinations Flux (authenticated)
- **Vision** — multimodal image analysis via `kimi-k2.5:cloud`
- Parses uploaded `.pdf`, `.docx`, `.txt` files before responding
- Falls back: Ollama → Groq → NVIDIA

</details>

<details>
<summary><b>📄 Worker-Documentation  (port 5002)</b></summary>

- Technical writing, manuals, guides, reports
- Auto-generates downloadable **PDF** and **DOCX** files
- AI-powered document naming (Groq LLM extracts a 1–4 word title)
- **Vision** — image analysis via `gemma3:27b-cloud`
- Guard logic prevents generating a new file when input files are attached

</details>

<details>
<summary><b>🔬 Worker-Analysis  (port 5003)</b></summary>

- Multi-step logical reasoning, evaluations, comparisons, research
- Supports `.pdf`, `.docx`, `.txt`, images, and data files
- **Vision** — chart/image reading via `qwen3.5:397b-cloud`
- Groq fallback with automatic rate-limit retry (15s wait + retry)

</details>

<details>
<summary><b>⚙️ Operator-Alpha  (port 5007)</b></summary>

- **Agentic local file worker** powered by the `eve-code` module
- Native Ollama tool-calling with **persistent multi-turn session memory**
- Up to **15 reasoning iterations** per task
- Produces rich Markdown `FINAL:` summaries

**Available tools:**

| Tool | Description |
|:---|:---|
| `read_file` | Read any file on disk |
| `write_file` | Create or overwrite files |
| `list_dir` | List directory contents |
| `run_command` | Execute shell/terminal commands |
| `fetch_url` | Fetch HTML/text from any URL |
| `search_web` | Real-time DuckDuckGo web search |

</details>

---

## 🧠 Master Controller Subsystems

| Subsystem | Description |
|:---|:---|
| **IntelligentRouter** | Central brain — classifies and routes tasks to master or worker |
| **TaskPlanner** | Breaks complex tasks into ordered multi-step sub-tasks |
| **AnswerValidator** | Quality-scores responses; retry triggered for scores below **6/10** |
| **ContextManager** | Injects conversation history into worker prompts |
| **ConversationMemory** | Rolling Groq-powered context summary per conversation |
| **WorkerHealthMonitor** | Real-time health tracking: `healthy` / `degraded` / `dead` |
| **ResponseCache** | 1-hour TTL, 1000 entries, **user-scoped** (no cross-user leaks) |
| **PerformanceTracker** | ML-enhanced disk-persistent worker scoring per capability |
| **AgentQueueManager** | Per-capability FIFO queue (max 500 tasks, work-stealing enabled) |
| **WorkspaceStorage** | 20-file disk workspace per conversation (24hr auto-clean) |
| **DiskFileStorage** | Generated PDF/DOCX persistence (24hr auto-clean) |
| **FileProcessor** | Secure upload handler — 10 MB limit, MIME allowlist |
| **WorkerExecutor** | Async non-blocking `httpx` caller — 600s timeout |

---

## 🖼️ Frontend

Built with **React 19 + Vite 7 + TailwindCSS v4**

| Component | Description |
|:---|:---|
| **Chat / Dashboard** | Main AI chat — markdown rendering, file upload, response streaming |
| **AgentTerminal** | Live worker log viewer (real-time activity feed) |
| **MasterDashboard** | System health, worker status, performance metrics |
| **UserProfile** | Avatar upload, display name, account settings |
| **Auth** | Login, register, email verification, forgot password |
| **About / Home** | Landing and about pages |

**Key libraries:** `react-markdown`, `recharts`, `lucide-react`, `react-hot-toast`, `@radix-ui/*`, `react-router-dom v7`

---

## 🖥️ eve-code (Local CLI Coding Agent)

`eve-code` is a **standalone CLI agentic assistant** running 100% locally via Ollama. It also powers **Operator-Alpha** on the web.

**Installation:**
```bat
cd eve-code
install.bat
```
*(Or manually run `pip install -e .`)*

**Commands:**
```bash
# Fast Q&A Mode (qwen2.5-coder:3b, 4K context)
eve-code chat

# Overdrive / Agentic Mode (qwen2.5-coder:7b, 8K+ context)
eve-code deep

# Cloud Protocol (kimi-k2.5:cloud, 128K context)
eve-code cloud

# Hybrid Mode: Background API Worker + Local Foreground REPL
eve-code operator

# Single question mode
eve-code ask "How do I list files in Python?"
```

> Similar to Claude Code or GitHub Copilot CLI — reads, writes, and executes on your filesystem.

---

## 🔌 API Routers

| Router | Prefix | Description |
|:---|:---|:---|
| `auth` | `/auth` | Register, login, JWT cookie management |
| `tasks` | `/tasks` | Submit tasks, poll results, workspace ops |
| `logs` | `/logs` | Agent terminal / subprocess log streaming |
| `profile` | `/profile` | User profile, avatar upload |
| `feedback` | `/feedback` | User feedback submission |
| `forgot_password` | `/auth/forgot-password` | Password reset via email |
| `verify_email` | `/auth/verify` | Email verification flow |
| `system` | `/system` | Kill switch (graceful full shutdown) |

---

## ✅ Prerequisites

- **Python 3.10+**
- **Node.js 18+**
- **Docker + Docker Compose** *(recommended)*
- **PostgreSQL** — local or [Aiven Cloud](https://aiven.io)
- **[Ollama Desktop App](https://ollama.com/download)** — must be running for cloud models

---

## 🔑 Environment Variables

Add these to `backend/.env`:

### AI API Keys

| Variable | Source | Purpose |
|:---|:---|:---|
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com) | Master router + all worker fallbacks |
| `GROQ_API_KEY_2` | [console.groq.com](https://console.groq.com) | Master rate-limit backup key |
| `OLLAMA_API_KEY` | [ollama.com](https://ollama.com) | Primary LLM — all workers (cloud models) |
| `NVIDIA_API_KEY` | [build.nvidia.com](https://build.nvidia.com) | Coding worker tertiary fallback |
| `POLLINATIONS_API_KEY` | [pollinations.ai](https://pollinations.ai) | Image generation (Flux, authenticated) |
| `OPENROUTER_API_KEY` | [openrouter.ai](https://openrouter.ai) | Optional legacy analysis fallback |

### System Configuration

| Variable | Description |
|:---|:---|
| `INTERNAL_API_KEY` | Secret for backend ↔ master communication (`X-Internal-Key` header) |
| `SECRET_KEY` | JWT signing secret |
| `MASTER_HOST` | Master bind address (default: `0.0.0.0`) |
| `MASTER_PORT` | Master port (default: `8001`) |

### Database (Aiven PostgreSQL)

| Variable | Description |
|:---|:---|
| `DB_HOST` | Aiven host |
| `DB_PORT` | Aiven port |
| `DB_USER` / `DB_PASSWORD` / `DB_NAME` | Credentials |
| `DB_SSL_CA` | Path to `ca.pem` SSL certificate |

### SMTP (Email)

| Variable | Description |
|:---|:---|
| `SMTP_HOST` / `SMTP_PORT` | e.g. `smtp.gmail.com` / `587` |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | Gmail app password |
| `FEEDBACK_TO` | Feedback destination email |

---

## 🚀 How To Run

### Option 1 — Docker *(Recommended)*

```bat
REM Start the full stack (one click)
START_EVE_DOCKER.bat
```

Or manually:

```bash
docker-compose up -d --build
```

This boots all 4 services:

| Service | URL |
|:---|:---|
| App (FastAPI + Frontend) | http://localhost:8000 |
| Nginx proxy | http://localhost:80 |
| Grafana | http://localhost:3001  *(admin / admin)* |
| Prometheus | http://localhost:9090 |

```bat
REM Stop cleanly
STOP_EVE_DOCKER.bat
```

> **Note:** The frontend is served directly by FastAPI in Docker. Run `npm run build` inside `frontend/` before building the image if you made UI changes.

---

### Option 2 — Local Development

**Backend:**
```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate
# Linux / Mac
source venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

> `main.py` auto-launches `start_system.py` as a subprocess — the Master Controller starts on **port 8001** automatically.

**Frontend:**
```bash
cd frontend
npm install
npm run dev        # → http://localhost:5173
```

---

### Option 3 — Adding a Worker Laptop (Distributed)

On each worker machine:

```bash
# 1. Copy backend/ to the laptop
# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the desired worker
cd backend/workers
python coding_worker.py       # port 5001
python doc_worker.py          # port 5002
python analysis_worker.py     # port 5003
python operator_worker.py     # port 5007
```

Each worker **auto-discovers its LAN IP** and registers with the Master on startup. Heartbeats are sent every 30 seconds.

> **Wrong IP?** Override with:
> ```bash
> set WORKER_HOST=192.168.x.x
> python coding_worker.py
> ```
> **Firewall:** Allow inbound TCP on the worker's port through Windows Defender Firewall.

**LAN node resolution** is configured in `docker-compose.yml` under `extra_hosts`. Add each worker machine's hostname and IP there so containers can resolve them by name:

```yaml
# docker-compose.yml → eve-master service
extra_hosts:
  - "worker-laptop-1:192.168.x.x"
  - "worker-laptop-2:192.168.x.x"
  - "host.docker.internal:host-gateway"
```

---

## 📊 Monitoring

| Dashboard | URL |
|:---|:---|
| Grafana | http://localhost:3001 |
| Prometheus | http://localhost:9090 |
| FastAPI metrics | http://localhost:8000/metrics |
| Master health | http://localhost:8001/health |
| Worker list | http://localhost:8001/list_workers |

---

## ✨ Key Features

| Feature | Status |
|:---|:---:|
| AI-powered task routing (coding / docs / analysis / general) | ✅ |
| Multi-step task planning with sequential specialist routing | ✅ |
| Quality validation — retry on scores below 6/10 | ✅ |
| Persistent conversation memory — rolling Groq summaries | ✅ |
| Distributed worker architecture — LAN auto-registration | ✅ |
| ML-enhanced worker selection via PerformanceTracker | ✅ |
| Per-capability FIFO task queue with work-stealing | ✅ |
| User-scoped response cache — 1hr TTL, no cross-user leaks | ✅ |
| PDF & DOCX generation with AI-powered naming | ✅ |
| Image generation — Pollinations Flux (authenticated) | ✅ |
| File upload & parsing — `.pdf`, `.docx`, `.txt`, images | ✅ |
| Vision / multimodal image analysis via Ollama Cloud | ✅ |
| 20-file persistent workspace per conversation (disk-backed) | ✅ |
| Operator-Alpha agentic worker — file R/W, shell, web search | ✅ |
| Nginx reverse proxy edge guard | ✅ |
| Prometheus + Grafana observability stack | ✅ |
| Agent Terminal — live worker log streaming in UI | ✅ |
| JWT cookie-based auth + email verification + password reset | ✅ |
| Frontend Kill Switch — instant full system shutdown from UI | ✅ |
| Internal API key security (`X-Internal-Key`) | ✅ |
| Worker CPU + RAM hardware monitoring in dashboards | ✅ |
| Docker-first deployment with one-click `.bat` scripts | ✅ |

---

## 📁 Project Structure

```
eve-system/
│
├── 📂 backend/
│   ├── main.py                    # FastAPI entry (:8000) — auto-launches start_system.py
│   ├── start_system.py            # Boots Master Controller + worker subprocesses
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── .env                       # All secrets and config (never commit!)
│   ├── ca.pem                     # Aiven SSL certificate
│   │
│   ├── 📂 api/routers/            # auth · tasks · logs · profile · feedback · system
│   │
│   ├── 📂 core/
│   │   ├── database.py            # All DB ops — agents, users, tasks, conversations
│   │   ├── config.py              # Environment loading
│   │   ├── security.py            # JWT helpers
│   │   └── console_capture.py    # Log capture for Agent Terminal
│   │
│   ├── 📂 master_controller/
│   │   ├── master_controller.py   # Master v9.6 — the central brain
│   │   ├── task_planner.py
│   │   ├── answer_validator.py
│   │   ├── context_manager.py
│   │   ├── worker_health_monitor.py
│   │   ├── response_cache.py
│   │   ├── performance_tracker.py
│   │   ├── task_queue.py
│   │   └── ai_router.py
│   │
│   ├── 📂 workers/
│   │   ├── worker_base.py         # BaseWorker: heartbeat, registration, hardware stats
│   │   ├── coding_worker.py       # :5001 — kimi-k2.5 + Groq + NVIDIA
│   │   ├── doc_worker.py          # :5002 — gemma3 + Groq + PDF/DOCX
│   │   ├── analysis_worker.py     # :5003 — qwen3.5 + Groq
│   │   ├── operator_worker.py     # :5007 — agentic, powered by eve-code
│   │   ├── document_parser.py     # PDF / DOCX / TXT parsing
│   │   ├── file_generator.py      # PDF / DOCX output generation
│   │   └── image_analyzer.py
│   │
│   ├── 📂 workspace/              # Per-conversation uploaded files (Docker volume mount)
│   └── 📂 static/generated_files/ # Generated PDF/DOCX output (24hr auto-clean)
│
├── 📂 eve-code/                   # Standalone local CLI coding agent
│   ├── agent.py                   # Ollama agentic REPL + tool executor
│   ├── tools.py                   # read_file · write_file · run_command · fetch_url · search_web
│   └── main.py                    # CLI entry (chat / cloud / deep / operator modes)
│
├── 📂 frontend/
│   ├── 📂 src/
│   │   ├── 📂 components/         # Chat · AgentTerminal · MasterDashboard · Auth · UserProfile
│   │   ├── 📂 api/                # Frontend API client functions
│   │   ├── 📂 pages/              # Route-level pages
│   │   ├── 📂 context/            # React context providers
│   │   └── 📂 state/              # Global state management
│   ├── package.json
│   └── vite.config.js
│
├── 📂 nginx/nginx.conf            # Reverse proxy config
├── 📂 prometheus/prometheus.yml   # Scrape config
├── 📂 grafana/provisioning/       # Dashboard & datasource provisioning
│
├── docker-compose.yml             # Full stack definition
├── START_EVE_DOCKER.bat           # One-click start (Windows)
└── STOP_EVE_DOCKER.bat            # One-click stop (Windows)
```

---

## ⚙️ Technology Stack

| Layer | Technologies |
|:---|:---|
| **Backend API** | Python 3.10+, FastAPI, Uvicorn, Pydantic |
| **Frontend** | React 19, Vite 7, TailwindCSS v4, React Router v7 |
| **Database** | PostgreSQL — Aiven Cloud managed |
| **AI / LLM** | Ollama Cloud, Groq, NVIDIA NIM, Pollinations (Flux) |
| **Async HTTP** | `httpx` — non-blocking worker calls |
| **Observability** | Prometheus, Grafana, `prometheus-fastapi-instrumentator` |
| **Containerization** | Docker, Docker Compose |
| **Reverse Proxy** | Nginx |
| **Document Output** | `python-docx`, `reportlab` / `fpdf2` |
| **Document Parsing** | `PyMuPDF`, `python-docx` |
| **Auth** | JWT (HS256), HTTP-only cookies, bcrypt |
| **Email** | SMTP via Gmail app password |
| **Networking** | LAN auto-IP discovery, `psutil`, `socket` |

---

<div align="center">

*E.V.E. — Part of an active research and development project. Architecture and features evolve continuously.*

</div>

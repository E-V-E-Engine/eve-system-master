<p align="center">
  <img src="assets/eve-master-banner.svg" alt="E.V.E. System — Execution Versatility Engine (Master Node)" width="100%" />
</p>

<p align="center">
  <strong>Execution Versatility Engine — an AI-orchestrated, distributed multi-worker platform.</strong><br/>
  Intelligent task routing · Durable PostgreSQL job queues · Real-time React 19 UI · Full observability stack.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11" />
  <img src="https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=000A18" alt="React 19" />
  <img src="https://img.shields.io/badge/PostgreSQL-16-336791?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker Compose" />
  <img src="https://img.shields.io/badge/Nginx-Edge%20Proxy-009639?style=flat-square&logo=nginx&logoColor=white" alt="Nginx" />
  <img src="https://img.shields.io/badge/Observability-Prometheus%20%2B%20Grafana-F46800?style=flat-square&logo=grafana&logoColor=white" alt="Prometheus & Grafana" />
</p>

---

## ✨ Overview

**E.V.E. System (`eve-system-master`)** is the control plane and web interface for the **Execution Versatility Engine**. It owns the API gateway, task planner, durable PostgreSQL job queue, real-time chat workspace, monitoring stack, and local CLI tooling — coordinating specialized remote or local execution nodes from the companion **[eve-system-worker](https://github.com/E-V-E-Engine/eve-system-worker)** repository.

> **Docs:** [Project Synopsis](docs/Synopsis.pdf) · [Entity-Relationship Diagram](docs/er.pdf) · [Completion Report](docs/COMPLETION_REPORT.md) · [Worker Repository](https://github.com/E-V-E-Engine/eve-system-worker)

---

## 🏗️ Architecture

<p align="center">
  <img src="assets/eve-architecture.svg" alt="E.V.E. System Distributed Architecture" width="100%" />
</p>

### Reliability & Execution Flow

```mermaid
flowchart LR
    Chat["React 19 Chat UI"] --> API["FastAPI API (:8000)"]
    API --> Master["Master Controller (:8001)"]
    API --> Jobs[("PostgreSQL<br/>jobs & deadlines")]
    Master --> Jobs
    Master --> Coding["Coding Worker (:5001)"]
    Master --> Docs["Docs Worker (:5002)"]
    Master --> Analysis["Analysis Worker (:5003)"]
    Coding --> C[("Local SQLite<br/>receipts")]
    Docs --> D[("Local SQLite<br/>receipts")]
    Analysis --> A[("Local SQLite<br/>receipts")]
```

| Service | Container | Port | Responsibility |
| :--- | :--- | :---: | :--- |
| **React Frontend** | *(built into `frontend/dist`)* | `5173` / `8000` | AI chat, agent hub, live terminal, dashboards, profile |
| **FastAPI Gateway** | `eve-master-controller` | `8000` | Auth (JWT cookies), tasks, workspace uploads, `/metrics` |
| **Master Controller** | `eve-master-controller` | `8001` | Intelligent routing, planning, health monitoring, failover |
| **Nginx Edge Proxy** | `eve-security-shield` | `80` | Reverse proxy and edge protection |
| **Prometheus** | `eve-prometheus` | `9090` | Authenticated metrics scraping |
| **Grafana** | `eve-grafana` | `3001` | Pre-provisioned system & queue dashboards |
| **Coding Worker** | *(from `eve-system-worker`)* | `5001` | Code generation, debugging, vision analysis |
| **Docs Worker** | *(from `eve-system-worker`)* | `5002` | Technical writing, PDF & DOCX generation |
| **Analysis Worker** | *(from `eve-system-worker`)* | `5003` | Multi-step reasoning, evaluations, research |

---

## 🧩 Master Controller Subsystems

| Subsystem | Role |
| :--- | :--- |
| **`IntelligentRouter`** | Classifies incoming requests and dispatches them to the best worker or master path |
| **`TaskPlanner`** | Decomposes complex prompts into ordered multi-step subtasks |
| **`AnswerValidator`** | Scores responses and triggers retries when quality falls below threshold |
| **`ContextManager`** | Injects conversation history and workspace context into worker prompts |
| **`WorkerHealthMonitor`** | Tracks live node state (`healthy` / `degraded` / `dead`) via heartbeats |
| **`ResponseCache`** | User-scoped 1-hour TTL cache (1,000 entries, zero cross-user leakage) |
| **`PerformanceTracker`** | Persistent per-capability scoring to optimize worker selection |
| **`TaskQueue`** | Durable FIFO task scheduling with deadline tracking & cancellation |

---

## 🖥️ Frontend & User Experience

Built with **React 19**, **Vite 7**, and **Tailwind CSS v4** in a deep midnight-navy palette (`#000a18`) accented with electric cyan (`#00b4d8`) and magenta (`#ff14a5`).

| Page / Module | Highlights |
| :--- | :--- |
| **Dashboard / Chat** | Streaming-style AI chat, Markdown + GFM rendering, multi-file upload cards, Stop/Cancel control, reconnect on reload |
| **Agents Hub** | Dedicated views for **Coding**, **Documentation**, **Analysis**, and **Misc** agents |
| **Live Agent Terminal** | Real-time worker log viewer backed by server console capture |
| **Auth & Profile** | JWT HTTP-only cookie sessions, email verification, password reset, avatar uploads |

**Key frontend packages:** `react-router-dom v7`, `recharts`, `react-markdown`, `remark-gfm`, `lucide-react`, `@radix-ui/*`, `react-hot-toast`.

---

## 🔌 API Routers

| Router | Prefix | Description |
| :--- | :--- | :--- |
| `auth` | `/auth` | Registration, login, JWT cookie session management |
| `tasks` | `/tasks` | Task submission, progress polling, cancellation, workspace ops |
| `logs` | `/logs` | Agent terminal & subprocess log streaming |
| `profile` | `/profile` | User profile metadata and avatar upload |
| `feedback` | `/feedback` | User feedback submission via SMTP |
| `verify_email` | `/auth/verify` | Email verification flow |
| `forgot_password` | `/auth/forgot-password` | Password reset flow |
| `system` | `/system` | Graceful system control / shutdown |

---

## 🤝 Master & Workers Submodule

This repository pins the worker revision used for single-PC mode and integration tests at `runtime/worker`.

```bash
# Fresh clone with worker submodule
git clone --recurse-submodules https://github.com/E-V-E-Engine/eve-system-master.git

# After switching branches or pulling updates
git submodule update --init -- runtime/worker
```

- When local workers are selected, Python startup automatically initializes a missing submodule (first checkout requires Git + network; later runs use local files).
- Configure local workers in `backend/.env` at the master root. Execution receipts persist in `backend/.receipts`.
- **Master-only mode** (remote workers only) does not require the submodule.

---

## 🚀 Quick Start

### 1. Prerequisites
- **Python 3.11+**
- **Node.js 18+**
- **Docker + Docker Compose** *(recommended)*
- **PostgreSQL 16** (local or [Aiven Cloud](https://aiven.io))

### 2. Configure Environment
Create `backend/.env` with your keys and database settings (never commit secrets):

| Variable | Purpose |
| :--- | :--- |
| `INTERNAL_API_KEY` | Shared rotated secret for backend ↔ master ↔ worker calls (`X-Internal-Key`) |
| `SECRET_KEY` | JWT signing secret for user sessions |
| `GROQ_API_KEY` | Primary LLM routing & worker fallback key |
| `GROQ_API_KEY_2` | Optional backup Groq key for rate-limit failover |
| `OLLAMA_API_KEY` | Cloud LLM access for specialized workers |
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | PostgreSQL connection settings |
| `DB_SSL_CA` | Path to SSL certificate (`ca.pem`) when using managed Postgres |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USERNAME` / `SMTP_PASSWORD` | Optional email verification, reset & feedback |

### 3. Run with Docker Compose *(Recommended)*

```bash
# Build frontend assets served by FastAPI
cd frontend && npm ci && npm run build && cd ..

# Start the full stack
docker compose up -d --build
```

| Endpoint | URL |
| :--- | :--- |
| **Application (FastAPI + UI)** | `http://localhost:8000` |
| **Nginx Reverse Proxy** | `http://localhost:80` |
| **Prometheus** | `http://localhost:9090` |
| **Grafana** | `http://localhost:3001` |
| **Master Health** | `http://localhost:8001/health` |
| **Metrics Scrape** | `http://localhost:8000/metrics` |

### 4. Local Development (Without Docker)

```bash
# Backend (:8000 API + :8001 Master)
cd backend
python -m venv venv
venv\Scripts\activate          # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Frontend (:5173)
cd frontend
npm install
npm run dev
```

---

## 🧪 Reliability Demo & Automated CI

Submit a request with independent coding and analysis steps, follow each worker's live status in chat, refresh the tab to reconnect, and click **Stop** to cancel active work. For a repeatable offline crash test using disposable PostgreSQL and simulated providers, see [COMPLETION_REPORT.md](docs/COMPLETION_REPORT.md#reproducing-the-crash-test).

[EVE CI](.github/workflows/ci.yml) runs three independent jobs on pushes, pull requests, and manual dispatch (no secrets or local Docker required):

- **Backend** — Python 3.11 unittest discovery against disposable PostgreSQL 16 (skipped tests fail the job).
- **Frontend** — builds locked dependencies and verifies progress, reload recovery, cancellation, and multi-file cards in headless Chrome.
- **Docker** — verifies single-PC startup, builds the pinned worker image, checks Nginx proxy routing, confirms all three worker registrations, checks Grafana health, and queries Prometheus for fresh queue metrics.

---

## 📁 Project Structure

```text
eve-system-master/
├── assets/
│   ├── eve-master-banner.svg     # Vector hero banner
│   └── eve-architecture.svg      # Vector architecture diagram
├── backend/
│   ├── main.py                   # FastAPI entry (:8000)
│   ├── start_system.py           # Master Controller & local worker bootstrap
│   ├── Dockerfile                # Master container image
│   ├── requirements.txt
│   ├── api/routers/              # auth, tasks, logs, profile, feedback, system, verify, reset
│   ├── core/                     # config, database, security, env_loader, console_capture
│   ├── master_controller/        # router, planner, validator, health monitor, cache, queue
│   ├── schemas/                  # Pydantic models
│   └── workers/                  # Shared worker integration helpers
├── frontend/
│   ├── public/                   # Brand assets & media
│   └── src/
│       ├── api/                  # REST client modules
│       ├── components/           # Chat, AgentTerminal, Auth, Profile UI
│       ├── pages/                # DashBoard, AgentsHub, Coding, Docs, Analysis, Misc
│       ├── context/ & state/     # Shared app state
│       └── routes/               # Client-side routing
├── eve-code/                     # Standalone local CLI coding agent
├── runtime/worker/               # Pinned Git submodule (eve-system-worker)
├── docs/                         # Synopsis.pdf, er.pdf, COMPLETION_REPORT.md
├── nginx/                        # Edge reverse proxy configuration
├── prometheus/                   # Metrics scrape configuration
├── grafana/                      # Dashboard & datasource provisioning
├── docker-compose.yml            # Full stack orchestration
└── .github/workflows/ci.yml      # Automated Backend, Frontend & Docker CI
```

---

<p align="center">
  Part of the <strong>E.V.E. Engine</strong> organization · Companion repo: <a href="https://github.com/E-V-E-Engine/eve-system-worker">eve-system-worker</a>
</p>

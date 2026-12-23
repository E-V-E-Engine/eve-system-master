# E.V.E. System 🤖

> **Execution Versatility Engine** — AI-powered multi-worker system with distributed task processing

## Master and workers

This repository owns the API, scheduler, chat and monitoring. The [worker repository](https://github.com/E-V-E-Engine/eve-system-worker) owns coding, documentation and analysis. A Git submodule at `runtime/worker` pins the worker revision used for single-PC mode and integration tests. See the [project synopsis](docs/Synopsis.pdf) and [database diagram](docs/er.pdf).

For a new installation use `git clone --recurse-submodules https://github.com/E-V-E-Engine/eve-system-master.git`. After switching branches or pulling an update, run the following from the repository root before starting Docker or running tests.

~~~sh
git submodule update --init -- runtime/worker
~~~

Python startup initializes a missing submodule when local workers are selected. The first checkout requires Git and network access. Later starts use the local files. Keep the submodule on its pinned commit and configure local workers in `backend/.env` at the master root. Existing execution receipts stay in `backend/.receipts`. Master-only mode with no local workers does not require the submodule.

## Automated checks

[EVE CI](.github/workflows/ci.yml) runs on pushes, pull requests and manual dispatch. The three jobs run independently on hosted Linux runners. No repository secrets or local Docker installation are required.

- **Backend** installs Python 3.11 dependencies and runs unittest discovery with disposable PostgreSQL 16. Skipped tests fail the job.
- **Frontend** builds the locked dependencies and opens the production build in Chrome. Simulated API responses exercise progress, reload, cancellation and multiple file cards.
- **Docker** checks single-PC startup, builds a separate image from the pinned worker source, starts PostgreSQL, checks the API through Nginx, verifies all three worker registrations, checks Grafana health and queries Prometheus for a fresh queue metric. CI generates temporary credentials and uses the same authenticated scrape configuration as the local stack.

These checks do not deploy services, publish images, or call live model providers. The Docker job runs on a clean hosted runner and uses disposable data. Keep local credentials out of the checkout.

## Reliability demo

Submit a request with independent coding and analysis steps. In chat, follow each worker's name and status. Refresh the tab after the first update to reconnect. Use Stop to cancel active work. For a repeatable offline demo, follow the [crash test instructions](docs/COMPLETION_REPORT.md#reproducing-the-crash-test). The test uses separate processes, a disposable PostgreSQL database and simulated provider replies.

```mermaid
flowchart LR
    Chat --> API --> Master
    Master --> Jobs[(PostgreSQL jobs and deadlines)]
    API --> Jobs
    Master --> Coding
    Master --> Analysis
    Master --> Documents
    Coding --> C[(Local receipts)]
    Analysis --> A[(Local receipts)]
    Documents --> D[(Local receipts)]
```

## Architecture

```
React Frontend (5173)  →  FastAPI Backend (8000)  →  Master Controller (8001) ACTIVE
                              ↑ smart discovery         Master Controller (8002) STANDBY
                              ↑ from DB                       ↓  (auto-failover)
                                     ┌─────────────────────────┼─────────────────────┐
                                     ↓                         ↓                     ↓
                             Coding Worker            Doc Worker           Analysis Worker
                               (5001)                  (5002)                (5003)
```

- **FastAPI Backend** — Auth, routing, user management, smart master discovery (Port 8000)
- **Master Controller** — AI task planning, context memory, worker coordination (Port 8001 active, 8002 standby)
- **Coding Worker** — Code generation, debugging, algorithms (Port 5001)
- **Documentation Worker** — Technical writing, PDF/DOCX generation (Port 5002)
- **Analysis Worker** — Logical reasoning, data analysis, image generation (Port 5003)

## Prerequisites

- **Python 3.11** for the backend and workers
- **Node.js 20.19+ or 22.12+** for the frontend
- **PostgreSQL** database (local or Aiven cloud)
- **API Keys** (add to `backend/.env`):
  - `GROQ_API_KEY` — [console.groq.com](https://console.groq.com) (primary LLM for master + worker fallback)
  - `CEREBRAS_API_KEY` — [cerebras.ai](https://cerebras.ai) (master AI fallback)
  - `POLLINATIONS_API_KEY` — for image generation
  - `NVIDIA_API_KEY` — optional NVIDIA fallback for coding

## Local setup

1. Create an empty PostgreSQL database named eve_db. Give its user permission to create tables. The master initializes the schema.
2. For a fresh checkout, copy `backend/.env.example` to `backend/.env`. Preserve existing settings on upgrades. Fill in the database connection and GROQ_API_KEY. Run `python -c "import secrets; print(secrets.token_hex(32))"` twice. Use one value for SECRET_KEY and the other for INTERNAL_API_KEY. Only share the internal key with trusted EVE services. Never commit these values.
3. From the repository root, start the backend. Activate the environment after creating it with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on Linux and macOS.

    ~~~sh
    cd backend
    python -m venv .venv
    # Activate the environment here.
    python -m pip install -r requirements.txt
    python -m uvicorn main:app --host 127.0.0.1 --port 8000
    ~~~

4. In another terminal at the repository root, start the chat and open http://localhost:5173. Development defaults to http://localhost:8000. Production builds use their own origin. Set VITE_API_URL before building to override this.

    ~~~sh
    cd frontend
    npm ci
    npm run dev
    ~~~

The API starts the processes listed by `EVE_ROLE`. Use `all` for a single-machine run, `master` for a master with remote workers, or `worker` for worker-only mode. Older environment files without `EVE_ROLE` retain the analysis-worker default. `EVE_WORKERS` optionally selects a comma-separated subset of `analysis,coding,documentation`. Set `EVE_AUTOSTART=false` when a supervisor launches these services separately.

### Docker Compose on one PC

Use recent Docker Compose v2 with [environment-backed secrets](https://docs.docker.com/reference/compose-file/secrets/). The default stack expects an existing PostgreSQL server. For PostgreSQL on the host, set DEV_DB_HOST to host.docker.internal in backend/.env and allow the Docker network to reach that database. Set EVE_ROLE to all and leave MASTER_PORT at 8001. Build the web client from frontend with npm ci and npm run build. Set VITE_API_URL to / for that build if a frontend environment file overrides the default.

Set GRAFANA_ADMIN_PASSWORD in your shell to a separate strong password. Run these commands from the repository root.

~~~sh
docker compose --env-file backend/.env config --quiet
docker compose --env-file backend/.env up -d --build
~~~

Open EVE at http://localhost, Grafana at http://localhost:3001 and Prometheus at http://localhost:9090. Sign in to Grafana as admin with the supplied password. Check the Prometheus target eve-master and query eve_jobs_queued. The [Prometheus scrape configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) reads the internal header from a mounted secret. The stack binds to loopback by default. Use TLS and restrict access to trusted machines before exposing any services. After changing the internal key, recreate the containers and restart separate workers.

### LAN Deployment (Multi-Device)

To run the master/backend on one machine and access it from others on your network:

1. On the API and master machine, set `EVE_ROLE=master` and bind the API to the trusted LAN interface. Set EVE_ALLOWED_ORIGINS to the exact browser origins, separated by commas, including scheme and port. Use `MASTER_ADVERTISE_HOST` if the API must discover the master at a LAN address.
2. **Frontend Machine (or other devices)**: Create a `.env` file in the `frontend/` directory and set the API URL to the backend machine's IP:
   ```env
   VITE_API_URL=http://<BACKEND_IP>:8000
   ```
3. On separate worker machines, follow the [standalone worker setup](https://github.com/E-V-E-Engine/eve-system-worker/tree/141ae946054c59359d20247abe2a865515c54d5e) for the tested revision. Use the same INTERNAL_API_KEY and a WORKER_HOST reachable from the master. Worker ports are 5001 for coding, 5002 for documentation and 5003 for analysis.
4. Run the frontend with `npm run dev -- --host` only on a trusted network.

Windows launchers live in [scripts](scripts). For Docker start and stop, set GRAFANA_ADMIN_PASSWORD in the current shell and run the corresponding batch file.

### Tests

```bash
python -m unittest discover -s backend/tests -v
```

Run from the repository root with the backend environment active. Set EVE_TEST_PG_BIN to the PostgreSQL bin directory containing initdb and pg_ctl to include crash recovery. This test creates a separate temporary database. The HTTP tests use loopback processes and simulated provider replies. See [the implementation report](docs/COMPLETION_REPORT.md) for verification and remaining integration work.

### Models and costs

The master and regular workers use the configured Groq account. Coding can fall back to NVIDIA and documentation can fall back to Cerebras when configured. Check your provider limits before running requests. No live provider credentials are needed for CI.

Set GROQ_VISION_MODEL on a worker to opt into sending attached images to a compatible Groq model. Without that setting, image input returns a configuration error. Image generation uses Pollinations separately.

The optional eve-code CLI and operator use a locally installed Ollama model via loopback, without cloud credentials. They are separate from the standard coding, analysis and documentation workers.

## Key Features

- ✅ Multi-worker task routing with AI-powered planning
- ✅ Conversation memory with thread-level context tracking
- ✅ **LAN Deployment Ready** — supports distributed processing across multiple machines on a Local Area Network.
- ✅ **Multi-master failover** — standby master auto-promotes if active dies
- ✅ **Smart master discovery** — backend auto-routes to the active master via DB
- ✅ **Master AI fallback** — Groq → Cerebras cascade for routing & direct answers
- ✅ **Frontend Kill Switch** — safely and instantly terminate the entire backend system directly from the UI.
- ✅ PDF/DOCX document generation
- ✅ Image generation (Pollinations API)
- ✅ File upload and analysis
- ✅ Response caching with intelligent invalidation
- ✅ Worker hardware monitoring (CPU, RAM, temperature)
- ✅ JWT cookie-based authentication
- ✅ Persistent file storage (survives restarts)
- ✅ Internal API key security between services

## Technologies

- **Backend**: Python, FastAPI, Uvicorn
- **Frontend**: React, Vite, TailwindCSS
- **Database**: PostgreSQL (Aiven Cloud)
- **AI/LLM**: Groq, Cerebras, NVIDIA, Pollinations
- **Architecture**: Microservices, Master-Worker Pattern, Multi-Master Failover

---

**Note**: This system is part of an ongoing research/development project. Features and architecture may change.

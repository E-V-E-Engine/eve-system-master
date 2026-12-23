# Connect a worker to EVE

Start the API and master first. Use a trusted private network or an encrypted tunnel. Each worker needs an address and port the master can reach.

## Worker configuration

On a new worker, copy `backend/.env.example` to `backend/.env`. Keep the file private. Give this machine only its required provider credentials and the shared INTERNAL_API_KEY. Keep the API session key and database password on the API host.

- Set EVE_ROLE to worker and EVE_WORKERS to the role below.
- Set MASTER_HOST to the master's reachable hostname or IP and MASTER_PORT to 8001. Use EVE_MASTER_URL for a custom base URL.
- Set WORKER_HOST to the worker machine's reachable hostname or IP. The master calls this address to dispatch work.
- For Docker, set WORKER_SCRIPT and WORKER_PORT together.

| EVE_WORKERS | WORKER_SCRIPT | WORKER_PORT |
| --- | --- | --- |
| analysis | analysis_worker.py | 5003 |
| coding | coding_worker.py | 5001 |
| documentation | doc_worker.py | 5002 |

## Start a worker

For Python, install the backend dependencies as described in the [README](README.md#local-setup). Run `python start_system.py` from backend with the virtual environment active.

For Docker, run from the repository root.

~~~sh
docker compose --env-file backend/.env -f docker-compose.worker.yml up -d --build
docker compose --env-file backend/.env -f docker-compose.worker.yml logs --tail 50
~~~

Check the worker's /health endpoint on its configured port. A healthy process should have a non-null agent_id after registration. If registration fails, verify the shared key, firewall and host addresses. Restrict the published worker port to trusted master machines.

## Restart and key rotation

Keep backend/.receipts on persistent storage. Removing it loses the worker's execution history. After rotating INTERNAL_API_KEY, update every trusted service, restart native processes and recreate containers with the new environment. Never include environment files in an archive for distribution.

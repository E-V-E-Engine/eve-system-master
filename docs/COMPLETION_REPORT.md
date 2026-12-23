# EVE implementation report

## First implementation pass

The local working tree was the source for the changes. The missing `frontend/public/home.mp4` was restored from `eve-system-master` at `145bf5b89` and its SHA-256 matched the upstream copy.
Login throttling and account lockout were also brought over from that revision and adapted to check limits before opening a database connection.

| Area | Current status |
| --- | --- |
| Startup | The launcher supports explicit master, worker, and combined modes. A missing role retains the local analysis-worker default. The API stops the launcher it started. |
| Scheduling | The live master reserves eligible idle workers before dispatching. Waiting work uses a bounded in-memory FIFO per capability. A worker serves one execution at a time. |
| Dependencies | The planner can return an explicit graph. The executor starts independent steps concurrently and skips dependent steps whose prerequisites fail validation. Legacy plans run in their original order. |
| Result handling | The master records completion after validation. Failed executions and malformed artifacts are prevented from appearing as successful. Chat continues to carry a single artifact per response. |
| Access controls | Conversation reads and writes are scoped by user. Worker execution and log ingestion require the internal key. Operational logs and shutdown require administrator access. The API serves avatars from a dedicated static mount. |
| Recovery | A worker can re-register after its record disappears. The API avoids automatically replaying work after ambiguous HTTP failures. Existing master election code remains in place. |

## Verification

- `python -m unittest discover -s backend/tests -v` passed nine tests on Python 3.11 with the pinned dependencies. The two loopback workers exercised authentication, capacity and attachment forwarding. The master also dispatched a real HTTP request and recorded a failed worker response as a failed attempt. These tests use deterministic execution and replace model and database calls.
- FastAPI `TestClient` verified API health and that unauthenticated requests to operational logs, worker status, shutdown, and log ingestion receive HTTP 401.
- `npm ci` and `npm run build` passed in an isolated frontend checkout on Windows. Vite reported a bundle-size warning.
- `eslint src` still reports the 31 errors and 2 warnings found before this implementation pass.

## Master restart recovery

The master creates `eve_jobs` and `eve_steps` when initializing PostgreSQL. A request enters the durable queue after planning, when its inputs, attachments, conversation context, plan and user message commit together. The active master claims up to four jobs concurrently. PostgreSQL row locks prevent two masters claiming the same row. A claim lasts 12 seconds and renews every four seconds. The next active master can reclaim expired work.

Each step records the assigned worker before sending a request. After a restart the master reads the original worker's receipt over authenticated HTTP. It reuses completed steps and resumes pending steps. An accepted result and its step checkpoint commit together. The final assistant message and the job result commit together. A quality retry is a separate attempt.

Clients can send a UUID in the `request_id` form field of `POST /api/tasks/message`. Reuse it for a transport retry of the same input. A new ID creates a new job. The signed-in owner can check `GET /api/tasks/jobs/{request_id}`. The chat API waits for a saved job if the master connection breaks.

### Simultaneous master and worker restart

Workers commit an execution ID and input fingerprint to SQLite before starting work. Completed results are stored before returning the HTTP response. Replaying the same ID returns the stored result. Changed inputs with that ID receive HTTP 409. Each worker needs a stable ID, reachable address and persistent writable directory. The default is `backend/.receipts`. Set `EVE_RECEIPT_DIR` to move it to a private persistent volume. The files may include generated text and documents, so restrict access to the worker account.

The documentation worker saves the generated body before requesting a filename. A master recovering this checkpoint can start rendering on the restarted worker. If title generation was interrupted, the renderer uses a default filename. The worker claims the rendering stage atomically. A second request cannot claim the same stage. The master polls the original worker with backoff for up to 100 seconds during reconciliation.

### Recovery limits

Coding and analysis checkpoint the prepared prompt and any vision inputs before the provider call. Image generation saves the request prompt. Each worker consumes its checkpoint atomically before contacting the provider. Completed responses are replayable. If a process dies after claiming the provider stage and before recording the result, the system requires review to avoid repeating a potentially billable call.

- If a process dies during an operation with no saved result or safe continuation, EVE marks the attempt failed for review. This includes interrupted external calls, rendering already in progress, and a crash between dispatch recording and worker acceptance. Receipt contents older than 24 hours are pruned when new work starts. IDs and fingerprints remain to prevent re-execution. Losing the worker disk also loses that worker's local deduplication history.
- A direct model call interrupted before its result was saved requires review. Work interrupted before the initial queue commit requires resubmission.
- Job input and intermediate checkpoints are cleared on completion. Final results remain in the database for owner retrieval. Existing historical tasks without a saved plan cannot be resumed.

### Reproducing the crash test

The coding and analysis extension passed all 10 tests in 82.463 seconds. A single parallel request included a text attachment. The test stopped the master and both production worker classes after input preparation, restarted all three, and verified the attachment content reached both simulated providers. Each provider was called once across recovery, replay of the full request and repeat resume requests. A separate local check verified vision input forwarding and replay for both classes.

The expanded suite passed all 10 tests in 64.616 seconds. The test killed both processes during a document checkpoint, restarted the master and then the worker, opened the recovered DOCX, and verified one render. It repeated the crashes during an operation with an uncertain outcome, restarting the worker first. That attempt was flagged for review. Four distinct requests produced four worker starts across the suite's crash scenario, including API and direct worker replays. The test uses deterministic model output and real DOCX rendering.

The local Python 3.11 run passed all 10 tests in 37.094 seconds with PostgreSQL 19. The API, master, and worker ran in separate processes. The test replaced model calls with deterministic outputs and injected test user identities. It killed the master while the worker held the first job and a second job waited, then waited for the restarted master to reclaim the first job before releasing the worker. Both jobs recovered before client replay. A concurrent duplicate and later replays yielded two worker executions total, two successful database results and four chat messages. The original API call received the first answer. A different user received HTTP 404 for both result IDs. Reusing a request ID with different content was rejected.

Set `EVE_TEST_PG_BIN` to a local directory containing PostgreSQL's `initdb`, `pg_ctl` and `postgres`. With the backend dependencies installed, run `python -m unittest discover -s backend/tests -v` from the project root. The integration test creates and removes its own loopback database and uses independent processes. Without that variable, the crash test is skipped.

## Live task progress and cancellation

While a chat request is active, the dashboard checks its status about once per second. Each step shows its capability, worker when assigned, and current state. Stop retries during planning until the master records the job. After the first successful status check, the tab stores the request ID under the signed-in user. Refreshing reconnects without resubmitting. A refresh during initial planning can still lose the link.

Only the job owner can cancel it. Cancellation and completion lock the same job row, so the first terminal result wins. EVE asks active workers to stop and rejects late results. External calls already sent may still finish. The restart test checks queued and running cancellation, access control, repeated requests and saved outcomes after restart.

## Deadlines, output files and monitoring

The master stores an absolute deadline when accepting a job. Set EVE_JOB_TIMEOUT_SECONDS to a positive integer on the master. The default is 270 seconds including queue time. Changing the setting does not extend saved deadlines. An active master checks overdue work every second, records a timed_out result, and requests a cooperative stop. If every master is offline, cleanup waits for leadership to return. Provider calls and external side effects may outlive the deadline.

Successful multi-step jobs expose all validated documents in files and keep the last document in file for older clients. History checks conversation ownership and returns the latest 50 messages by default. Outputs persist in PostgreSQL alongside messages and job results. Do not assume a hidden conversation erases stored data.

The master exposes GET /metrics with the same X-Internal-Key protection as dispatch. Keep it on a trusted network and inject the header via a secret store. In Prometheus check eve_jobs_queued, eve_jobs_claimed and eve_jobs_overdue. All masters observe the same database, so use max across replicas for each gauge in Grafana. A sustained overdue count warrants checking master leadership and database connectivity.

## Remaining work

- More resumable stages for workers and provider-specific reconciliation of interrupted calls.
- Configurable retention for saved outputs and cleanup of all duplicate copies.
- Live model-provider runs and multi-machine testing, including worker loss during work.
- Docker deployment and Prometheus/Grafana verification. The published master stack is a reference and has its own configuration. Its full deployment was not imported or tested here.

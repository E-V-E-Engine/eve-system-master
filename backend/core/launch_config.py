"""Select the EVE processes to start on this machine."""

from pathlib import Path
import subprocess


WORKER_BACKEND = Path(__file__).resolve().parents[2] / "runtime" / "worker" / "backend"


def ensure_workers(targets, backend=WORKER_BACKEND):
    """Only initialize a missing submodule when this host runs workers."""
    if not targets:
        return
    if not (backend / "workers").is_dir() and (backend.parents[2] / ".git").exists():
        try:
            subprocess.run(
                ["git", "submodule", "update", "--init", "--", "runtime/worker"],
                cwd=backend.parents[2], check=True, timeout=120,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("Could not initialize the worker checkout. Run git submodule update --init runtime/worker") from exc
    for _, rel in targets:
        if not (backend / rel).is_file():
            raise RuntimeError(f"Missing {rel}. Run git submodule update --init runtime/worker before startup.")


WORKER_SCRIPTS = {
    "analysis": ("Analysis Worker", "workers/analysis_worker.py"),
    "coding": ("Coding Worker", "workers/coding_worker.py"),
    "documentation": ("Documentation Worker", "workers/doc_worker.py"),
}


def launch_targets(env, master_port):
    role = env.get("EVE_ROLE", "worker").strip().lower()
    if role not in {"master", "worker", "all"}:
        raise ValueError("EVE_ROLE must be master, worker, or all")

    masters = [(env.get("MASTER_ID", "master-1"), master_port)] if role != "worker" else []
    defaults = {"master": "", "worker": "analysis", "all": ",".join(WORKER_SCRIPTS)}
    names = list(dict.fromkeys(
        name.strip().lower() for name in env.get("EVE_WORKERS", defaults[role]).split(",")
        if name.strip()
    ))
    for name in names:
        if name not in WORKER_SCRIPTS:
            raise ValueError(f"Unknown EVE_WORKERS entry: {name}")
    if not masters and not names:
        raise ValueError("Worker mode requires at least one worker")
    return masters, [WORKER_SCRIPTS[name] for name in names]

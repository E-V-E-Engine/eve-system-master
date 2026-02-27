from fastapi import APIRouter
import os
import signal
import sys
import psutil

router = APIRouter(prefix="/api/system", tags=["System"])

@router.post("/kill")
async def kill_system():
    """
    Kill the entire backend system instantly (FastAPI server + all workers).
    This intentionally does not gracefully shut down.
    """
    try:
        print("\n\n#################################################################")
        print("KILL SWITCH ACTIVATED: Forcing immediate backend shutdown...")
        print("#################################################################\n\n")

        # Get the current process (uvicorn/FastAPI)
        current_process = psutil.Process(os.getpid())
        
        # Kill all child processes (the master controller and its workers)
        children = current_process.children(recursive=True)
        for child in children:
            try:
                child.kill()
            except Exception:
                pass
        
        # Finally, kill this process itself
        # sys.exit(0) might get caught by uvicorn's error handling, so we use os._exit
        os._exit(0)
        
        return {"status": "success", "message": "System shutdown initiated"}
    except Exception as e:
        print(f"Error during system kill: {e}")
        return {"status": "error", "message": str(e)}

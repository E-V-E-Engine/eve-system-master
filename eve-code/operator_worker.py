import os
import sys
import asyncio
import json

from pathlib import Path

backend = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(backend))
from core.launch_config import WORKER_BACKEND, ensure_workers
from dotenv import load_dotenv

load_dotenv(backend / ".env")
os.environ.setdefault("EVE_RECEIPT_DIR", str(backend / ".receipts"))
ensure_workers([("Operator", "workers/worker_base.py")])
sys.path.insert(0, str(WORKER_BACKEND / "workers"))

from worker_base import BaseWorker
from agent import local_client, TOOLS, _execute_tool, SYSTEM_PROMPT

class OperatorWorker(BaseWorker):
    def __init__(self):
        worker_id = os.getenv("OPERATOR_NAME", "Operator-Alpha")
        super().__init__(worker_id=worker_id, specialization="operator", port=5007)
        self.model = os.getenv("EVE_OPERATOR_MODEL", "qwen2.5-coder:7b")

        # Initialize persistent session memory (restored eve-code feature requested by user)
        system_prompt = SYSTEM_PROMPT.format(cwd=os.getcwd())
        system_prompt += (
            "\n\nCRITICAL DIRECTIVE FOR OPERATOR:"
            "\n- By default, ALWAYS use the `write_file` tool to create/modify files on disk. Do not just talk about code."
            "\n- DO NOT output the word 'FINAL:' if you have not successfully fulfilled the user request (e.g., by calling `write_file`)."
            "\n- When you are 100% finished resolving the user request, YOU MUST end your turn with 'FINAL:' followed by a RICH MARKDOWN summary."
            "\n- Your summary MUST be beautiful and highly structured. Use emojis, headings (like `### ⚡ Local Operations Component`), bullet points, and syntax-highlighted markdown code blocks to preview the code you created."
            "\n- Example: `FINAL: \n### ⚡ Code Generated\nI have successfully executed your task.\n\n**File Created:** `print_255.py`\n\n```python\nprint(255)\n````"
        )
        self.messages = [{"role": "system", "content": system_prompt}]

    async def execute_task(self, prompt, files=None):
        self.dashboard_log("Operator-Alpha booting up native Ollama session...")

        try:
            client = local_client(self.model)
        except Exception as e:
            msg = f"Failed to initialize Ollama client: {e}"
            self.dashboard_log(msg)
            return {"result": msg}

        # Append user prompt to persistent memory
        self.messages.append({"role": "user", "content": prompt})

        iterations = 0
        max_iterations = 15

        while iterations < max_iterations:
            iterations += 1
            self.dashboard_log("Thinking with the local model...")

            try:
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None,
                    lambda: client.chat(
                        model=self.model,
                        messages=self.messages,
                        tools=TOOLS,
                        options={"temperature": 0.2}
                    )
                )
            except Exception as e:
                self.dashboard_log(f"LLM API Error: {e}")
                return {"result": f"Error communicating with Ollama LLM: {e}"}

            full_content = response.message.content or ""
            tool_calls = response.message.tool_calls or []

            self.messages.append(response.message)

            if "FINAL:" in full_content:
                final_answer = full_content.split("FINAL:")[1].strip()
                if not final_answer:
                    final_answer = "Task complete."
                return {"result": final_answer}

            if full_content:
                # Store the internal reasoning but don't spam it to the user dashboard!
                clean_ui_msg = full_content
                if "```json" in clean_ui_msg:
                    clean_ui_msg = clean_ui_msg.split("```json")[0].strip()
                # We intentionally DO NOT send self.dashboard_log(clean_ui_msg) here
                # because the UI should only show 'FINAL:' output and running tools.

            # Fallback manual parsing for models that output JSON text directly instead of tool_calls array
            if not tool_calls and "```json" in full_content:
                try:
                    json_str = full_content.split("```json")[1].split("```")[0].strip()
                    tool_call = json.loads(json_str)

                    import types
                    mock_func = types.SimpleNamespace(
                        name=tool_call.get("name"),
                        arguments=tool_call.get("arguments", {})
                    )
                    mock_tc = types.SimpleNamespace(function=mock_func)
                    tool_calls = [mock_tc]
                except Exception:
                    pass

            if not tool_calls and not full_content:
                 self.messages.append({"role": "user", "content": "You returned empty. Please output FINAL: <msg> or use a tool."})
                 continue

            if tool_calls:
                for tc in tool_calls:
                    func_name = getattr(tc.function, "name", None)
                    args = getattr(tc.function, "arguments", {})
                    if not func_name:
                        continue

                    self.dashboard_log(f"⚙️ Running Tool: {func_name}")

                    try:
                        # Make sure args is passed as a dict to _execute_tool
                        kwargs = args if isinstance(args, dict) else dict(args)
                        result = _execute_tool(func_name, kwargs)
                    except Exception as e:
                        result = f"Error executing tool: {e}"

                    self.messages.append({
                        "role": "tool",
                        "content": str(result),
                        "name": func_name
                    })

            elif "FINAL:" not in full_content:
                self.messages.append({"role": "user", "content": "You didn't use a tool or output FINAL:. What do you want to do next? Remember to output FINAL: <msg> when finished."})

        self.dashboard_log("Max iterations reached.")
        return {"result": "Task abruptly stopped: Reached max iteration limit."}

if __name__ == "__main__":
    worker = OperatorWorker()
    worker.start()

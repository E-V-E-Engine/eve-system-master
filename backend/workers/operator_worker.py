import os
import sys
import asyncio
import json

# Tell sys.path to find eve-code modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "eve-code")))

from worker_base import BaseWorker
from agent import get_ollama_client, TOOLS, _execute_tool, SYSTEM_PROMPT

class OperatorWorker(BaseWorker):
    def __init__(self):
        worker_id = os.getenv("OPERATOR_NAME", "Operator-Alpha")
        super().__init__(worker_id=worker_id, specialization="operator", port=5007)
        self.model = "kimi-k2.5:cloud"  
        self.use_cloud = True
        
        # Initialize persistent session memory (restored eve-code feature requested by user)
        system_prompt = SYSTEM_PROMPT.format(cwd=os.getcwd())
        system_prompt += (
            "\n\nCRITICAL DIRECTIVES FOR OPERATOR:"
            "\n- You are a general-purpose AI assistant that can also execute tools on this computer."
            "\n\n== WHEN THE USER ASKS A GENERAL QUESTION (no file/code/system task) =="
            "\n- Answer directly and helpfully. Do NOT use any tools."
            "\n- Do NOT wrap the answer in 'FINAL:'. Just respond naturally."
            "\n- Example: 'what is 2+2?' → '2 + 2 = **4**'"
            "\n- Example: 'temp in delhi?' → 'Current temperature in Delhi is approximately X°C...'"
            "\n\n== WHEN THE USER GIVES A FILE/CODE/SYSTEM TASK =="
            "\n- ALWAYS use the `write_file` tool to actually create/modify files. Do not just talk about code."
            "\n- DO NOT output 'FINAL:' unless you have successfully completed the task (e.g., called `write_file`)."
            "\n- When 100% finished, end with 'FINAL:' followed by a structured Markdown summary:"
            "\n  Use emojis, headings, bullet points, and code blocks showing what was created."
            "\n  Example: 'FINAL:\n### ⚡ Code Generated\n**File Created:** `hello.py`\n```python\nprint(255)\n```'"
        )
        self.messages = [{"role": "system", "content": system_prompt}]

    async def execute_task(self, prompt, files=None):
        self.dashboard_log("Operator-Alpha booting up native Ollama session...")
        
        try:
            client = get_ollama_client(self.use_cloud)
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
            self.dashboard_log(f"Thinking via Ollama (cloud={self.use_cloud})...")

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

            # ── Direct Q&A: model gave a plain text answer with no tools ──────
            # If there are no tool calls AND no FINAL: marker, the model is
            # answering a general question directly. Return it as-is instead of
            # nagging it to wrap the answer in FINAL: boilerplate.
            if not tool_calls and full_content and "FINAL:" not in full_content:
                return {"result": full_content.strip()}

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
                # Only nudge about FINAL: if we actually ran tools (so the model
                # knows it needs to summarise what it did, not just answer Q&A).
                if any(True for tc in tool_calls if getattr(tc.function, "name", None)):
                    self.messages.append({"role": "user", "content": "Good progress. When you are fully done, output FINAL: <rich summary>."})


        self.dashboard_log("Max iterations reached.")
        return {"result": "Task abruptly stopped: Reached max iteration limit."}

if __name__ == "__main__":
    worker = OperatorWorker()
    worker.start()

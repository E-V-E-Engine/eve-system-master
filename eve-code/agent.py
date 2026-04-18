from rich.console import Console
from rich.markdown import Markdown
from rich.rule import Rule
from rich.panel import Panel
import os
import time
import atexit
import signal
import json
import re
from types import SimpleNamespace
from dotenv import load_dotenv

# ── Environment & API Setup ───────────────────────────────────────────────────
# Make it portable: Try local .env first, then fallback to backend .env
local_env = os.path.join(os.path.dirname(__file__), ".env")
backend_env = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))

if os.path.exists(local_env):
    load_dotenv(local_env)
else:
    load_dotenv(backend_env)

import ollama
from ollama import Client as _OllamaClient

def get_ollama_client(use_cloud=False):
    if not use_cloud:
        return ollama  # Use default local module for chat/deep
        
    api_key = os.getenv("OLLAMA_API_KEY")
    timeout_sec = 600.0  # Allow up to 10 minutes for massive files in 128K context window
    if api_key:
        try:
            return _OllamaClient(timeout=timeout_sec, headers={"Authorization": f"Bearer {api_key}"})
        except TypeError:
            return _OllamaClient(timeout=timeout_sec)
    return _OllamaClient(timeout=timeout_sec)


from tools import read_file, list_dir, write_file, run_command, fetch_url, search_web

console = Console()

# ── Native Ollama Tool Schemas ───────────────────────────────────────────────
TOOLS = [
    {
        'type': 'function',
        'function': {
            'name': 'read_file',
            'description': 'Read the contents of a file on disk and return it as text.',
            'parameters': {
                'type': 'object',
                'properties': {
                    'file_path': {
                        'type': 'string',
                        'description': 'Path to the file to read'
                    }
                },
                'required': ['file_path']
            }
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'list_dir',
            'description': 'List all files and folders inside a directory.',
            'parameters': {
                'type': 'object',
                'properties': {
                    'directory_path': {
                        'type': 'string',
                        'description': 'Path to directory. Use "." for current directory.'
                    }
                },
                'required': []
            }
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'write_file',
            'description': 'Create a new file or overwrite an existing file with given content.',
            'parameters': {
                'type': 'object',
                'properties': {
                    'file_path': {
                        'type': 'string',
                        'description': 'Path to the file to create or overwrite'
                    },
                    'content': {
                        'type': 'string',
                        'description': 'The full content to write into the file'
                    }
                },
                'required': ['file_path', 'content']
            }
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'run_command',
            'description': 'Execute a terminal/shell command and return its output.',
            'parameters': {
                'type': 'object',
                'properties': {
                    'command': {
                        'type': 'string',
                        'description': 'The shell command to run'
                    }
                },
                'required': ['command']
            }
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'fetch_url',
            'description': 'Fetch the HTML or text content of any URL from the internet.',
            'parameters': {
                'type': 'object',
                'properties': {
                    'url': {
                        'type': 'string',
                        'description': 'The full URL to fetch, e.g. https://example.com'
                    }
                },
                'required': ['url']
            }
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'search_web',
            'description': 'Search the internet for real-time information, latest documentation, or general web queries via DuckDuckGo.',
            'parameters': {
                'type': 'object',
                'properties': {
                    'query': {
                        'type': 'string',
                        'description': 'The search term or question to look up.'
                    }
                },
                'required': ['query']
            }
        }
    }
]

# ── System Prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are eve-code, a local AI coding assistant — part of the E.V.E. System.
You run 100% offline via Ollama. You are similar to Claude Code or GitHub Copilot CLI.

Current Working Directory: {cwd}

Tools available: read_file, list_dir, write_file, run_command, fetch_url.
Use tools whenever the user asks you to interact with files, directories, commands, or URLs.
For greetings or casual questions, reply in 1-2 sentences. Be concise.

RULES (follow strictly):
- Never print JSON or code blocks to show tool calls. Just CALL the tool immediately.
- Never explain what you are about to do. Just do it.
- Never refuse. Never say "I can't" or "I'm sorry". Make a reasonable assumption and act.
- If asked to improve/edit a file: call read_file first, then call write_file with the improved version.
- Never show improved code in chat without saving it. Always call write_file to save.
"""


# ── Tool Executor ─────────────────────────────────────────────────────────────
def _execute_tool(func_name: str, func_args: dict) -> str:
    try:
        if func_name == "read_file":
            return str(read_file(func_args.get("file_path", "")))
        elif func_name == "list_dir":
            return str(list_dir(func_args.get("directory_path", ".")))
        elif func_name == "write_file":
            return str(write_file(
                func_args.get("file_path", ""),
                func_args.get("content", "")
            ))
        elif func_name == "run_command":
            return str(run_command(func_args.get("command", "")))
        elif func_name == "fetch_url":
            return str(fetch_url(func_args.get("url", "")))
        elif func_name == "search_web":
            return str(search_web(func_args.get("query", "")))
        else:
            return f"Unknown tool: {func_name}"
    except Exception as e:
        return f"Error executing {func_name}: {e}"


# ── Model Lifecycle ───────────────────────────────────────────────────────────
def _unload_model(model: str, client):
    try:
        client.chat(model=model, messages=[], keep_alive=0)
    except Exception:
        pass


# ── Main REPL ─────────────────────────────────────────────────────────────────
def start_repl(model: str, ctx: int = 4096, use_cloud: bool = False, mode: str = "chat"):
    client = get_ollama_client(use_cloud)
    system_prompt = SYSTEM_PROMPT.format(cwd=os.getcwd())
    messages = [{"role": "system", "content": system_prompt}]

    # Define mode-specific visual identity
    if mode == "cloud":
        accent = "#D200FF"
        spinner = f"[bold {accent}]☁️ Synthesizing...[/]"
        role_label = f"\n[bold {accent}]☁️  E.V.E. Cloud[/]"
    elif mode == "deep":
        accent = "#00B4D8"
        spinner = f"[bold {accent}]⚡ Deep Processing...[/]"
        role_label = f"\n[bold {accent}]⚡ E.V.E. Overdrive[/]"
    elif mode == "operator":
        accent = "#FF3366"
        spinner = f"[bold {accent}]⚡ Hybrid Operator Processing...[/]"
        role_label = f"\n[bold {accent}]⚡ E.V.E. Operator[/]"
    else:
        accent = "#C77DFF"
        spinner = f"[bold {accent}]✦ Thinking...[/]"
        role_label = f"\n[bold {accent}]✦ E.V.E. Assistant[/]"

    atexit.register(_unload_model, model, client)
    signal.signal(signal.SIGTERM, lambda *_: (_unload_model(model, client), exit(0)))
    signal.signal(signal.SIGINT, lambda *_: None)

    while True:
        try:
            user_input = console.input(f"\n[bold white]You[/bold white] [bold {accent}]❯[/] ")

            if user_input.strip().lower() in ["exit", "quit"]:
                _unload_model(model, client)
                break
            if not user_input.strip():
                continue

            turn_start = time.time()
            messages.append({"role": "user", "content": user_input})
            console.print("")

            # ── Agentic loop: repeat until no more tool calls ─────────────────
            while True:

                # 1. Call model behind spinner (no streaming = no JSON bleed)
                full_content = ""
                tool_calls = []

                with console.status(
                    spinner,
                    spinner="dots2", speed=1.5
                ):
                    response = client.chat(
                        model=model,
                        messages=messages[-14:],
                        tools=TOOLS,
                        options={
                            "num_ctx": ctx,
                            "temperature": 0.2,
                            "repeat_penalty": 1.15,
                            "think": False,   # disable qwen3 thinking mode (faster)
                        },
                        keep_alive=-1
                    )

                full_content = response.message.content or ""
                tool_calls = list(response.message.tool_calls or [])
                # 2. Fallback: extract any JSON tool calls the model printed as text
                extracted_spans = []
                if not tool_calls and full_content:
                    decoder = json.JSONDecoder()
                    valid_tools = {"read_file", "list_dir", "write_file", "run_command", "fetch_url"}
                    scan_idx = 0
                    while scan_idx < len(full_content):
                        try:
                            brace = full_content.index('{', scan_idx)
                        except ValueError:
                            break
                        try:
                            obj, end_pos = decoder.raw_decode(full_content, brace)
                            if isinstance(obj, dict):
                                name = obj.get("name", "")
                                args = obj.get("arguments", {})
                                if name in valid_tools and isinstance(args, dict):
                                    tool_calls.append(SimpleNamespace(
                                        function=SimpleNamespace(name=name, arguments=args)
                                    ))
                                    extracted_spans.append((brace, end_pos))
                            scan_idx = end_pos
                        except json.JSONDecodeError:
                            scan_idx = brace + 1

                # 3. Build clean text: strip JSON blobs and empty fences
                real_tool_calls = [tc for tc in tool_calls if not isinstance(tc, SimpleNamespace)]
                clean = full_content
                for s, e in sorted(extracted_spans, reverse=True):
                    clean = clean[:s] + clean[e:]
                clean = re.sub(r'```(?:json)?\s*\{[^`]*\}\s*```', '', clean, flags=re.DOTALL)
                clean = re.sub(r'```(?:json)?\s*```', '', clean)
                clean = re.sub(r'\{[\s\S]*?"name"[\s\S]*?"arguments"[\s\S]*?\}', '', clean)
                clean = clean.strip()

                if clean:
                        console.print(role_label)
                        console.print(Markdown(clean))

                # 4. Save to message history
                messages.append({
                    "role": "assistant",
                    "content": full_content,
                    "tool_calls": real_tool_calls or None
                })

                # 5. No tool calls = turn complete
                if not tool_calls:
                     total_time = time.time() - turn_start
                     console.print(f"\n[italic #555555]⏱️ latency: {total_time:.2f}s[/]")
                     console.print(Rule(style="#333333"))
                     break

                # 6. Execute each tool call
                for tc in tool_calls:
                    func_name = tc.function.name
                    func_args = tc.function.arguments

                    # Generate a clean, human-readable action string
                    action_msg = f"Using {func_name}..."
                    if func_name == "read_file":
                        action_msg = f"Reading file: {func_args.get('file_path', '')}"
                    elif func_name == "write_file":
                        action_msg = f"Writing to file: {func_args.get('file_path', '')}"
                    elif func_name == "list_dir":
                        action_msg = f"Scanning directory: {func_args.get('directory_path', '.')}"
                    elif func_name == "run_command":
                        action_msg = f"Running command: {func_args.get('command', '')}"
                    elif func_name == "fetch_url":
                        action_msg = f"Fetching URL: {func_args.get('url', '')}"
                    elif func_name == "search_web":
                        action_msg = f"Searching web for: {func_args.get('query', '')}"

                    with console.status(f"[bold cyan]🤖 {action_msg}[/bold cyan]", spinner="dots2"):
                        result = _execute_tool(func_name, func_args)

                    if len(result) > 6000:
                        result = result[:6000] + "\n...[TRUNCATED]"

                    # Print a clean success confirmation instead of full JSON and previews
                    console.print(f"[dim green]✅ {action_msg}[/dim green]")

                    messages.append({"role": "tool", "content": result})

        except KeyboardInterrupt:
            console.print(
                "\n[bold yellow]Interrupted. Type 'exit' to quit.[/bold yellow]"
            )
            continue
        except Exception as e:
            console.print(f"[bold red]Error:[/] {e}")
            break

    console.print("[bold cyan]Goodbye![/bold cyan]")


def run_single_prompt(prompt: str, model: str, use_cloud: bool = False, mode: str = "chat"):
    """Run a single one-shot prompt without a loop."""
    client = get_ollama_client(use_cloud)
    
    if mode == "cloud":
        accent, label = ("#D200FF", "☁️  Cloud")
    elif mode == "deep":
        accent, label = ("#00B4D8", "⚡ Overdrive")
    else:
        accent, label = ("#C77DFF", "✦ Chat")

    try:
        with console.status(f"[bold {accent}]{label} Processing...[/]", spinner="dots2"):
            response = client.chat(
                model=model,
                messages=[{"role": "user", "content": prompt}]
            )
        content = response.message.content or ""
        if content:
            console.print(f"\n[bold {accent}]{label} Assistant[/]")
            console.print(Markdown(content))
            console.print(Rule(style="#444444"))
    except Exception as e:
        console.print(f"[bold red]Error:[/] {e}")

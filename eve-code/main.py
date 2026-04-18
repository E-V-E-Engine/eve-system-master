import typer
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.align import Align
from rich.rule import Rule

from agent import start_repl

app = typer.Typer(help="eve-code: A local lightweight AI agent")
console = Console()

ASCII_LOGO = """
 ███████╗ ██╗   ██╗ ███████╗         ██████╗  ██████╗  ██████╗  ███████╗ 
 ██╔════╝ ██║   ██║ ██╔════╝        ██╔════╝ ██╔═══██╗ ██╔══██╗ ██╔════╝ 
 █████╗   ██║   ██║ █████╗  █████╗  ██║      ██║   ██║ ██║  ██║ █████╗   
 ██╔══╝   ╚██╗ ██╔╝ ██╔══╝  ╚════╝  ██║      ██║   ██║ ██║  ██║ ██╔══╝   
 ███████╗  ╚████╔╝  ███████╗        ╚██████╗ ╚██████╔╝ ██████╔╝ ███████╗ 
 ╚══════╝   ╚═══╝   ╚══════╝         ╚═════╝  ╚═════╝  ╚═════╝  ╚══════╝ 
"""

def print_awesome_banner(model: str, mode: str = "chat", ctx: int = 4096):
    console.print()

    if mode == "deep":
        ctx_label = f"{ctx // 1024}K"
        badge = Text(f" ⚡ E.V.E. Code  ·  OVERDRIVE PROTOCOL  ·  {ctx_label} CONTEXT ", style="bold #CAF0F8 on #010D26")
        logo_colors = ["#CAF0F8", "#90E0EF", "#00B4D8", "#0096C7", "#0077B6", "#023E8A"]
        rule_color = "#0096C7"
        mode_line = f"  [bold #00B4D8]⚡ Overdrive Protocol[/bold #00B4D8] [dim]·[/dim] ctx: [bold #CAF0F8]{ctx_label}[/bold #CAF0F8] [dim]·[/dim] model: [bold #90E0EF]{model}[/bold #90E0EF]"
    elif mode == "cloud":
        ctx_label = f"{ctx // 1024}K"
        badge = Text(" ☁️ E.V.E. Code  ·  CLOUD PROTOCOL ", style="bold #FFFFFF on #D200FF")
        logo_colors = ["#00F0FF", "#00AFFF", "#4F6FFF", "#963BFF", "#D200FF", "#FF00E4"]
        rule_color = "#D200FF"
        mode_line = f"  [bold #D200FF]☁️ Cloud Protocol[/bold #D200FF] [dim]·[/dim] ctx: [bold #00F0FF]{ctx_label}[/bold #00F0FF] [dim]·[/dim] model: [bold #00AFFF]{model}[/bold #00AFFF]"
    elif mode == "operator":
        ctx_label = f"{ctx // 1024}K"
        badge = Text(" ⚡ E.V.E. Operator  ·  HYBRID PROTOCOL ", style="bold #FFFFFF on #FF3366")
        logo_colors = ["#FF5E7E", "#FF3366", "#E60039", "#B3002D", "#800020", "#4D0013"]
        rule_color = "#FF3366"
        mode_line = f"  [bold #FF3366]⚡ Hybrid Protocol[/bold #FF3366] [dim]·[/dim] ctx: [bold #FF5E7E]{ctx_label}[/bold #FF5E7E] [dim]·[/dim] model: [bold #E60039]{model}[/bold #E60039]"
    else:
        badge = Text(" ✦ E.V.E. Code  ·  Chat Terminal ", style="bold #D4BBFF on #0D0025")
        logo_colors = ["#C77DFF", "#B14AED", "#9D4EDD", "#7B2FBE", "#5F27CD", "#4B0082"]
        rule_color = "#7B2FBE"
        mode_line = f"  [bold #C77DFF]✦ Chat Mode[/bold #C77DFF] [dim]·[/dim] ctx: [bold #B14AED]4K[/bold #B14AED] [dim]·[/dim] model: [bold #9D4EDD]{model}[/bold #9D4EDD]"

    console.print(Align.center(badge))
    console.print()

    lines = ASCII_LOGO.strip("\n").split("\n")
    for i, line in enumerate(lines):
        color = logo_colors[i % len(logo_colors)]
        console.print(Align.center(f"[{color}][bold]{line}[/bold][/{color}]"))

    console.print()
    console.print(mode_line)
    console.print(f"  [dim]Type 'exit' to detach from session.[/dim]")
    console.print()
    console.print(Rule(style=rule_color))
    console.print()

@app.command()
def chat(
    model: str = typer.Option("qwen2.5-coder:3b", "--model", "-m", help="Ollama model to use"),
    ctx: int = typer.Option(4096, "--ctx", "-c", help="Context window size. Higher = more RAM. (4096 default, 32768 for big files)")
):
    """Start the interactive AI terminal session"""
    print_awesome_banner(model, mode="chat")
    start_repl(model, ctx, use_cloud=False, mode="chat")

@app.command()
def deep(
    model: str = typer.Option("qwen2.5-coder:7b", "--model", "-m"),
    ctx: int = typer.Option(8192, "--ctx", "-c", help="Context size: 8192 (fast) or 32768 (large files)")
):
    """Start with qwen2.5-coder:7b for complex coding and agentic tasks"""
    print_awesome_banner(model, mode="deep", ctx=ctx)
    start_repl(model, ctx=ctx, use_cloud=False, mode="deep")

@app.command()
def cloud(
    model: str = typer.Option("kimi-k2.5:cloud", "--model", "-m"),
    ctx: int = typer.Option(131072, "--ctx", "-c", help="Context size: 131072 (128K) since it is running in the cloud")
):
    """Start with kimi-k2.5:cloud (Ollama Cloud) via backend OLLAMA_API_KEY"""
    print_awesome_banner(model, mode="cloud", ctx=ctx)
    start_repl(model, ctx=ctx, use_cloud=True, mode="cloud")

@app.command()
def ask(
    prompt: str, 
    model: str = typer.Option("qwen2.5-coder:3b", "--model", "-m"),
    use_cloud: bool = typer.Option(False, "--cloud", help="Use cloud configuration"),
    mode: str = typer.Option("chat", "--mode", help="Visual mode to use")
):
    """Ask a single question and exit"""
    from agent import run_single_prompt
    run_single_prompt(prompt, model, use_cloud=use_cloud, mode=mode)

@app.command()
def operator(
    model: str = typer.Option("kimi-k2.5:cloud", "--model", "-m"),
    ctx: int = typer.Option(131072, "--ctx", "-c", help="Context size")
):
    """Start the E.V.E. Autonomous Operator in Hybrid Mode (Background API + Local Foreground REPL)"""
    import sys, subprocess, os, threading
    from dotenv import load_dotenv
    
    # Force load the backend/.env if it exists so keys are present regardless of where CLI is run
    backend_env = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))
    if os.path.exists(backend_env):
        load_dotenv(backend_env)
        
    # Start the worker silently in the background so the Master Controller can connect to it
    script_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend", "workers", "operator_worker.py"))
    
    def run_worker():
        subprocess.run(
            [sys.executable, script_path], 
            cwd=os.path.dirname(script_path), 
            stdout=subprocess.DEVNULL, 
            stderr=subprocess.DEVNULL
        )
        
    worker_thread = threading.Thread(target=run_worker, daemon=True)
    worker_thread.start()
    
    # Start the interactive UI in the foreground so the developer can use it natively too!
    print_awesome_banner(model, mode="operator", ctx=ctx)
    try:
        start_repl(model, ctx=ctx, use_cloud=True, mode="operator")
    except KeyboardInterrupt:
        print("\nOperator Worker disabled.")
        
if __name__ == "__main__":
    app()

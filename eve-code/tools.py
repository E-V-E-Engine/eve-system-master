import os
import subprocess
import urllib.request
import urllib.parse
import urllib.error
import re

def read_file(file_path: str) -> str:
    """Read the contents of a file. Returns file contents as a string."""
    try:
        if not os.path.exists(file_path):
            return f"Error: File '{file_path}' not found."
        size = os.path.getsize(file_path)
        if size > 80_000:  # ~80KB cap to protect the context window
            return f"Error: File '{file_path}' is too large ({size // 1024}KB). Use read_file on a specific section or summarise manually."
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {e}"


def list_dir(directory_path: str = ".") -> str:
    """List contents of a directory with file/folder indicators and sizes."""
    try:
        path = directory_path or "."
        if not os.path.exists(path):
            return f"Error: Directory '{path}' not found."
        entries = []
        for name in sorted(os.listdir(path)):
            full = os.path.join(path, name)
            if os.path.isdir(full):
                entries.append(f"📁 {name}/")
            else:
                size = os.path.getsize(full)
                size_str = f"{size}B" if size < 1024 else f"{size // 1024}KB"
                entries.append(f"📄 {name} ({size_str})")
        return "\n".join(entries) if entries else "Directory is empty."
    except Exception as e:
        return f"Error listing directory: {e}"


def write_file(file_path: str, content: str) -> str:
    """Create or overwrite a file with the given content."""
    try:
        abs_path = os.path.abspath(file_path)
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)
        with open(abs_path, "w", encoding="utf-8") as f:
            f.write(content)
        size = os.path.getsize(abs_path)
        return f"✅ Written: {abs_path} ({size // 1024}KB, {len(content.splitlines())} lines)"
    except Exception as e:
        return f"Error writing file: {e}"


def run_command(command: str) -> str:
    """Execute a shell command in the current working directory and return output."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            cwd=os.getcwd()  # Always run in the user's CWD
        )
        output = (result.stdout + result.stderr).strip()
        return output if output else f"Command ran successfully with no output."
    except subprocess.TimeoutExpired:
        return f"Error: Command timed out after 30s."
    except Exception as e:
        return f"Error running command: {e}"


def fetch_url(url: str) -> str:
    """Fetch the HTML/text content of a URL. Useful for inspecting real websites."""
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read()
            text = raw.decode("utf-8", errors="replace")
            # Cap at 30KB to protect context window
            if len(text) > 30_000:
                text = text[:30_000] + "\n...[TRUNCATED — content too large]"
            return text
    except urllib.error.HTTPError as e:
        return f"HTTP Error {e.code}: {e.reason} — site may block bots."
    except Exception as e:
        return f"Error fetching URL: {e}"

def search_web(query: str) -> str:
    """Search the internet (via DuckDuckGo) and return the top 5 results, including URLs and text snippets."""
    try:
        data = urllib.parse.urlencode({'q': query}).encode('utf-8')
        req = urllib.request.Request(
            'https://html.duckduckgo.com/html/', 
            data=data, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode('utf-8', errors='replace')
            
        results = []
        snippets = re.findall(r'<a class="result__snippet[^>]*>(.*?)</a>', html, re.IGNORECASE | re.DOTALL)
        urls = re.findall(r'<a class="result__url" href="([^"]+)"[^>]*>(.*?)</a>', html, re.IGNORECASE | re.DOTALL)
        
        for i in range(min(5, len(snippets))):
            snippet = re.sub(r'<[^>]+>', '', snippets[i]).strip()
            # Clean up HTML entities
            snippet = snippet.replace('&#x27;', "'").replace('&quot;', '"').replace('<b>', '').replace('</b>', '')
            
            url_match = urls[i] if i < len(urls) else ("#", "")
            url = url_match[0]
            if 'uddg=' in url:
                url = urllib.parse.unquote(url.split('uddg=')[1].split('&')[0])
                
            results.append(f"Result {i+1}: {url}\n{snippet}\n")
            
        return "\n".join(results) if results else "No results found for that query."
    except Exception as e:
        return f"Search error: {e}"


AVAILABLE_TOOLS = [read_file, list_dir, write_file, run_command, fetch_url, search_web]

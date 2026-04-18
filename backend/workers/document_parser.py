"""
Document Parser Utility for E.V.E. Workers
Extracts text from various file formats: .docx, .pdf, .txt, code files

FIXES:
- Truncation limit raised from 3000 → 15000 chars per file so large documents
  (reports, manuals, code files) are not silently cut to a useless snippet.
- Truncation warning now shows exactly how many chars were dropped.
"""

import base64
import io
from docx import Document
from PyPDF2 import PdfReader

# How many characters to include per file before truncating.
# 15000 chars ≈ ~10 pages of dense text — enough for most real documents
# without blowing up the context window.
MAX_CHARS_PER_FILE = 15000

# Max parallel workers for file parsing (safely handles 20 files at once)
MAX_PARSE_WORKERS = 10

# Map file extensions → Markdown code fence language hints
_EXT_LANG_MAP = {
    '.py':    'python',
    '.js':    'javascript',
    '.ts':    'typescript',
    '.jsx':   'jsx',
    '.tsx':   'tsx',
    '.java':  'java',
    '.cpp':   'cpp',
    '.c':     'c',
    '.h':     'c',
    '.cs':    'csharp',
    '.go':    'go',
    '.rs':    'rust',
    '.rb':    'ruby',
    '.sh':    'bash',
    '.bat':   'batch',
    '.sql':   'sql',
    '.html':  'html',
    '.css':   'css',
    '.xml':   'xml',
    '.yaml':  'yaml',
    '.yml':   'yaml',
    '.json':  'json',
    '.md':    'markdown',
    '.txt':   'text',
    '.csv':   'csv',
}


def _get_code_fence(filename: str) -> str:
    """Return the Markdown language hint for a given filename."""
    for ext, lang in _EXT_LANG_MAP.items():
        if filename.lower().endswith(ext):
            return lang
    return ''




def parse_document(filename: str, base64_content: str) -> str:
    """
    Parse document and extract readable text.

    Args:
        filename: Name of the file (determines parsing method)
        base64_content: Base64 encoded file content

    Returns:
        Extracted text content
    """

    try:
        file_bytes = base64.b64decode(base64_content)
    except Exception as e:
        return f"❌ Failed to decode file: {e}"

    file_lower = filename.lower()

    # ── Word documents (.docx) ────────────────────────────────────────────────
    if file_lower.endswith('.docx'):
        try:
            doc = Document(io.BytesIO(file_bytes))
            text_content = []

            for para in doc.paragraphs:
                if para.text.strip():
                    text_content.append(para.text)

            for table in doc.tables:
                for row in table.rows:
                    row_data = [cell.text for cell in row.cells]
                    text_content.append(" | ".join(row_data))

            return "\n".join(text_content) if text_content else "❌ Document appears to be empty"

        except Exception as e:
            return f"❌ Failed to parse Word document: {e}"

    # ── PDF documents ─────────────────────────────────────────────────────────
    elif file_lower.endswith('.pdf'):
        try:
            pdf_reader = PdfReader(io.BytesIO(file_bytes))
            text_content = []

            for page_num, page in enumerate(pdf_reader.pages, 1):
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    text_content.append(f"--- Page {page_num} ---\n{page_text}")

            return "\n\n".join(text_content) if text_content else "❌ PDF appears to be empty or unreadable"

        except Exception as e:
            return f"❌ Failed to parse PDF: {e}"

    # ── Plain text / code files ───────────────────────────────────────────────
    elif any(file_lower.endswith(ext) for ext in [
        '.txt', '.md', '.json', '.csv',
        '.py', '.js', '.ts', '.jsx', '.tsx',
        '.java', '.cpp', '.c', '.h', '.cs',
        '.html', '.css', '.xml', '.yaml', '.yml',
        '.sh', '.bat', '.sql', '.rb', '.go', '.rs'
    ]):
        try:
            return file_bytes.decode('utf-8')
        except UnicodeDecodeError:
            try:
                return file_bytes.decode('latin-1')
            except Exception as e:
                return f"❌ Failed to decode text file: {e}"

    # ── Images ────────────────────────────────────────────────────────────────
    elif any(file_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.webp']):
        return "[Image Data Attached for AI Vision Analysis]"

    # ── Unsupported ───────────────────────────────────────────────────────────
    else:
        return (
            f"⚠️ File type not supported for text extraction: {filename}\n"
            "(Supported: .docx, .pdf, images, code files, and text files)"
        )


def process_uploaded_files(files: list) -> str:
    """
    Process a list of uploaded files and return formatted content.
    Files are parsed in parallel using a thread pool for speed.

    Args:
        files: List of dicts with 'filename', 'content' (base64), 'mime_type'

    Returns:
        Formatted string with all file contents
    """
    if not files:
        return ""

    from concurrent.futures import ThreadPoolExecutor, as_completed

    def parse_single(idx_file):
        """Parse one file and return its formatted section."""
        idx, file = idx_file
        filename = file.get('filename', f'file_{idx}')
        base64_content = file.get('content', '')
        size = file.get('size', 0)

        lang = _get_code_fence(filename)
        fence_open  = f"```{lang}" if lang else "```"
        fence_close = "```"

        section = [f"\n### File {idx}: `{filename}` ({format_size(size)})\n"]

        parsed_content = parse_document(filename, base64_content)

        if parsed_content == "[Image Data Attached for AI Vision Analysis]":
            section.append(f"**Content:** {parsed_content}\n")
        else:
            section.append(f"**Content:**\n{fence_open}")
            if len(parsed_content) > MAX_CHARS_PER_FILE:
                dropped = len(parsed_content) - MAX_CHARS_PER_FILE
                section.append(parsed_content[:MAX_CHARS_PER_FILE])
                section.append(
                    f"\n\n... [{dropped:,} characters truncated — upload a smaller file or "
                    f"ask about a specific section]"
                )
            else:
                section.append(parsed_content)
            section.append(f"{fence_close}\n")

        return idx, "\n".join(section)

    result = ["📎 **Uploaded Workspace Files:**\n"]

    # Parse all files in parallel — safe fallback to sequential if anything goes wrong
    try:
        indexed_files = list(enumerate(files, 1))
        sections = {}

        with ThreadPoolExecutor(max_workers=min(len(files), MAX_PARSE_WORKERS)) as executor:
            futures = {executor.submit(parse_single, item): item[0] for item in indexed_files}
            for future in as_completed(futures):
                idx, section_text = future.result()
                sections[idx] = section_text

        # Reassemble in original file order (parallel can finish out of order)
        for idx in sorted(sections.keys()):
            result.append(sections[idx])

    except Exception:
        # Safe sequential fallback — identical behavior to original code
        for idx, file in enumerate(files, 1):
            filename = file.get('filename', f'file_{idx}')
            base64_content = file.get('content', '')
            size = file.get('size', 0)

            lang = _get_code_fence(filename)
            fence_open  = f"```{lang}" if lang else "```"
            fence_close = "```"

            result.append(f"\n### File {idx}: `{filename}` ({format_size(size)})\n")

            parsed_content = parse_document(filename, base64_content)

            if parsed_content == "[Image Data Attached for AI Vision Analysis]":
                result.append(f"**Content:** {parsed_content}\n")
            else:
                result.append(f"**Content:**\n{fence_open}")
                if len(parsed_content) > MAX_CHARS_PER_FILE:
                    dropped = len(parsed_content) - MAX_CHARS_PER_FILE
                    result.append(parsed_content[:MAX_CHARS_PER_FILE])
                    result.append(
                        f"\n\n... [{dropped:,} characters truncated — upload a smaller file or "
                        f"ask about a specific section]"
                    )
                else:
                    result.append(parsed_content)
                result.append(f"{fence_close}\n")



    return "\n".join(result)


def format_size(size_bytes: int) -> str:
    """Format file size in human-readable format."""
    if size_bytes < 1024:
        return f"{size_bytes} bytes"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


if __name__ == "__main__":
    print("Document Parser Utility")
    print("=" * 50)
    print(f"Max chars per file: {MAX_CHARS_PER_FILE:,}")
    print("Supported formats:")
    print("  - Word documents (.docx)")
    print("  - PDF files (.pdf)")
    print("  - Text files (.txt, .md, .json, .csv)")
    print("  - Code files (.py, .js, .ts, .java, .cpp, etc.)")
    print("\nReady to parse documents!")
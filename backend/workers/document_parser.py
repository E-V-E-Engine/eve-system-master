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

    Args:
        files: List of dicts with 'filename', 'content' (base64), 'mime_type'

    Returns:
        Formatted string with all file contents
    """
    if not files:
        return ""

    result = ["\n\n📎 **Uploaded Files:**\n"]

    for idx, file in enumerate(files, 1):
        filename = file.get('filename', f'file_{idx}')
        base64_content = file.get('content', '')
        size = file.get('size', 0)

        result.append(f"\n### File {idx}: {filename} ({format_size(size)})\n")

        parsed_content = parse_document(filename, base64_content)

        if parsed_content == "[Image Data Attached for AI Vision Analysis]":
            result.append(f"**Content:** {parsed_content}\n")
        else:
            result.append("**Content:**\n```")
            if len(parsed_content) > MAX_CHARS_PER_FILE:
                dropped = len(parsed_content) - MAX_CHARS_PER_FILE
                result.append(parsed_content[:MAX_CHARS_PER_FILE])
                result.append(
                    f"\n\n... [{dropped:,} characters truncated — upload a smaller file or "
                    f"ask about a specific section]"
                )
            else:
                result.append(parsed_content)
            result.append("```\n")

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
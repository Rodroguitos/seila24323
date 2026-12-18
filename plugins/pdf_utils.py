"""
PDF utilities: merge PDFs, split by range, summarize, convert Markdown to PDF.
Uses pypdf and reportlab (optional but light).
"""

import subprocess
from pathlib import Path

PLUGIN = {
    "name": "pdf_utils",
    "description": (
        "PDF tools: merge multiple PDFs, split by page range, summarize PDF content, "
        "convert Markdown to PDF. Say 'merge file1.pdf and file2.pdf', 'split pages 10-20', "
        "'summarize report.pdf', or 'markdown to PDF readme.md'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'merge', 'split', 'summarize', 'markdown_to_pdf'."
            },
            "files": {
                "type": "STRING",
                "description": "Files to process (comma-separated)."
            },
            "output": {
                "type": "STRING",
                "description": "Output file name."
            },
            "pages": {
                "type": "STRING",
                "description": "Page range: '10-20' or '1,3,5'."
            },
        },
        "required": ["action"],
    },
}


def _merge_pdfs(files_str: str, output: str = None) -> str:
    """Merge multiple PDFs."""
    try:
        from pypdf import PdfMerger
    except ImportError:
        return "pypdf not installed. Run: pip install pypdf"
    
    files = [Path(f.strip()).expanduser() for f in files_str.split(",")]
    
    # Validate all files exist
    for f in files:
        if not f.exists():
            return f"File not found: {f}"
    
    if not output:
        output = "merged.pdf"
    
    output_path = Path(output).expanduser()
    
    try:
        merger = PdfMerger()
        for pdf in files:
            merger.append(str(pdf))
        
        merger.write(str(output_path))
        merger.close()
        
        return f"✓ Merged {len(files)} PDFs to {output_path.name}"
    except Exception as e:
        return f"Error merging: {e}"


def _split_pdf(pdf_file: str, pages: str, output: str = None) -> str:
    """Split PDF by page range."""
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        return "pypdf not installed. Run: pip install pypdf"
    
    pdf_path = Path(pdf_file).expanduser()
    if not pdf_path.exists():
        return f"File not found: {pdf_file}"
    
    # Parse page range: "10-20" or "1,3,5"
    if "-" in pages:
        try:
            start, end = pages.split("-")
            page_indices = range(int(start) - 1, int(end))
        except ValueError:
            return "Invalid range format. Use '10-20'."
    else:
        try:
            page_indices = [int(p) - 1 for p in pages.split(",")]
        except ValueError:
            return "Invalid page format. Use '1,3,5' or '10-20'."
    
    if not output:
        output = f"split_{pages}.pdf"
    
    output_path = Path(output).expanduser()
    
    try:
        reader = PdfReader(str(pdf_path))
        writer = PdfWriter()
        
        for idx in page_indices:
            if 0 <= idx < len(reader.pages):
                writer.add_page(reader.pages[idx])
        
        with open(output_path, "wb") as f:
            writer.write(f)
        
        return f"✓ Extracted {len(page_indices)} pages to {output_path.name}"
    except Exception as e:
        return f"Error splitting: {e}"


def _summarize_pdf(pdf_file: str) -> str:
    """Summarize PDF content."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return "pypdf not installed. Run: pip install pypdf"
    
    pdf_path = Path(pdf_file).expanduser()
    if not pdf_path.exists():
        return f"File not found: {pdf_file}"
    
    try:
        reader = PdfReader(str(pdf_path))
        num_pages = len(reader.pages)
        
        # Extract first page text
        text = reader.pages[0].extract_text()[:500] if num_pages > 0 else ""
        
        result = f"📄 PDF Summary:\n"
        result += f"  Pages: {num_pages}\n"
        result += f"  First page preview: {text}...\n"
        
        # Try to use gemini for actual summary
        try:
            from core import gemini
            summary = gemini.text(f"Summarize this PDF text: {text}", tier=gemini.FAST, timeout_ms=5000)
            result += f"\n{summary}"
        except Exception:
            pass
        
        return result
    except Exception as e:
        return f"Error reading PDF: {e}"


def _markdown_to_pdf(markdown_file: str, output: str = None) -> str:
    """Convert Markdown to PDF."""
    try:
        import markdown
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    except ImportError:
        return "markdown2 and reportlab not installed. Run: pip install markdown2 reportlab"
    
    md_path = Path(markdown_file).expanduser()
    if not md_path.exists():
        return f"File not found: {markdown_file}"
    
    if not output:
        output = md_path.stem + ".pdf"
    
    output_path = Path(output).expanduser()
    
    try:
        with open(md_path, "r", encoding="utf-8") as f:
            md_text = f.read()
        
        # Simple markdown to text conversion (not full HTML)
        text = md_text.replace("#", "").replace("*", "").strip()
        
        # Create PDF
        doc = SimpleDocTemplate(str(output_path), pagesize=letter)
        elements = []
        
        for paragraph in text.split("\n\n"):
            if paragraph.strip():
                elements.append(Paragraph(paragraph.strip(), getSampleStyleSheet()["Normal"]))
                elements.append(Spacer(1, 12))
        
        doc.build(elements)
        
        return f"✓ Converted to PDF: {output_path.name}"
    except Exception as e:
        return f"Error converting: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute PDF utility command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        files = parameters.get("files", "").strip()
        output = parameters.get("output", "").strip()
        pages = parameters.get("pages", "").strip()
        
        if action == "merge":
            if not files:
                return outcome.failed("pdf_utils", "need files to merge")
            result = _merge_pdfs(files, output)
        elif action == "split":
            if not files or not pages:
                return outcome.failed("pdf_utils", "need file and page range")
            result = _split_pdf(files, pages, output)
        elif action == "summarize":
            if not files:
                return outcome.failed("pdf_utils", "need PDF file")
            result = _summarize_pdf(files)
        elif action == "markdown_to_pdf":
            if not files:
                return outcome.failed("pdf_utils", "need markdown file")
            result = _markdown_to_pdf(files, output)
        else:
            return outcome.failed("pdf_utils", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("pdf_utils", action=action)
    
    except Exception as e:
        return outcome.failed("pdf_utils", str(e))

"""
Paper2Notebook — FastAPI Server
Main API server for ArXiv paper → Google Colab notebook conversion.
"""

import asyncio
import json
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.arxiv import extract_arxiv_id, fetch_paper_metadata, download_pdf
from app.pdf_extractor import extract_text_from_pdf
from app.gemini import generate_notebook_sections
from app.notebook_builder import build_notebook

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("paper2notebook")

app = FastAPI(title="Paper2Notebook", version="1.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static frontend files from project root (parent of app/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ── Helper: SSE formatter ──────────────────────────────────

def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


# ── Routes ──────────────────────────────────────────────────

@app.post("/api/generate")
async def generate_notebook(request: Request):
    """Generate a Colab notebook from an ArXiv paper (SSE stream)."""
    body = await request.json()
    arxiv_url: str = body.get("arxivUrl", "")
    api_key: str = body.get("apiKey", "")
    mode: str = body.get("mode", "deep")
    audience: str = body.get("audience", "graduate")

    if not arxiv_url:
        return JSONResponse({"error": "ArXiv URL or paper ID is required."}, 400)
    if not api_key:
        return JSONResponse({"error": "Gemini API key is required."}, 400)

    async def event_stream():
        try:
            # Step 1 — extract ID
            yield _sse({"type": "progress", "step": 1, "message": "Extracting ArXiv paper ID…", "progress": 5})
            arxiv_id = extract_arxiv_id(arxiv_url)
            yield _sse({"type": "progress", "step": 1, "message": f"Found paper ID: {arxiv_id}", "progress": 10})

            # Step 2 — metadata
            yield _sse({"type": "progress", "step": 2, "message": "Fetching paper metadata from ArXiv…", "progress": 15})
            metadata = await fetch_paper_metadata(arxiv_id)
            yield _sse({"type": "progress", "step": 2, "message": f"Found: \"{metadata.title}\"", "progress": 25})

            # Send metadata preview
            meta_dict = {
                "arxivId": metadata.arxiv_id,
                "title": metadata.title,
                "abstract": metadata.abstract,
                "authors": metadata.authors,
                "categories": metadata.categories,
                "published": metadata.published,
                "pdfUrl": metadata.pdf_url,
            }
            yield _sse({"type": "metadata", "metadata": meta_dict})

            # Step 3 — download PDF
            yield _sse({"type": "progress", "step": 3, "message": "Downloading paper PDF…", "progress": 30})
            pdf_bytes = await download_pdf(metadata.pdf_url)
            size_mb = len(pdf_bytes) / 1024 / 1024
            yield _sse({"type": "progress", "step": 3, "message": f"PDF downloaded ({size_mb:.1f} MB)", "progress": 40})

            # Step 4 — extract text
            yield _sse({"type": "progress", "step": 4, "message": "Extracting text from PDF…", "progress": 45})
            result = extract_text_from_pdf(pdf_bytes)
            paper_text = result["text"]
            num_pages = result["num_pages"]
            yield _sse({
                "type": "progress", "step": 4,
                "message": f"Extracted text from {num_pages} pages ({len(paper_text):,} chars)",
                "progress": 55,
            })

            # Step 5 — AI generation
            yield _sse({"type": "progress", "step": 5, "message": "Generating educational notebook with Gemini AI…", "progress": 60})
            yield _sse({"type": "progress", "step": 5, "message": "This may take 30-60 seconds…", "progress": 65})
            sections = await generate_notebook_sections(metadata, paper_text, api_key, mode=mode, audience=audience)
            yield _sse({"type": "progress", "step": 5, "message": f"Generated {len(sections)} notebook sections", "progress": 85})

            # Step 6 — assemble notebook
            yield _sse({"type": "progress", "step": 6, "message": "Assembling Colab notebook…", "progress": 90})
            notebook = build_notebook(metadata, sections)
            yield _sse({"type": "progress", "step": 6, "message": "Notebook ready!", "progress": 95})

            # Send complete notebook
            yield _sse({"type": "complete", "notebook": notebook, "metadata": meta_dict})
            yield _sse({"type": "progress", "step": 7, "message": "Done! Your notebook is ready to download.", "progress": 100})
            yield "data: [DONE]\n\n"

        except Exception as exc:
            logger.exception("Generation error")
            yield _sse({"type": "error", "error": str(exc)})
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/api/preview")
async def preview_paper(request: Request):
    """Quick preview — fetch metadata only."""
    body = await request.json()
    arxiv_url: str = body.get("arxivUrl", "")

    if not arxiv_url:
        return JSONResponse({"error": "ArXiv URL or paper ID is required."}, 400)

    try:
        arxiv_id = extract_arxiv_id(arxiv_url)
        metadata = await fetch_paper_metadata(arxiv_id)
        return {
            "success": True,
            "metadata": {
                "arxivId": metadata.arxiv_id,
                "title": metadata.title,
                "abstract": metadata.abstract,
                "authors": metadata.authors,
                "categories": metadata.categories,
                "published": metadata.published,
                "pdfUrl": metadata.pdf_url,
            },
        }
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, 503)


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": "1.0.0"}


# Mount static files AFTER API routes so /api/* is not intercepted
app.mount("/", StaticFiles(directory=PROJECT_ROOT, html=True), name="static")

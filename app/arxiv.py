"""
ArXiv API Integration Module
Fetches paper metadata and PDF content from ArXiv.
"""

import asyncio
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Optional

import httpx

logger = logging.getLogger("paper2notebook.arxiv")

ARXIV_API_URL = "https://export.arxiv.org/api/query"
ATOM_NS = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"

_USER_AGENT = "Paper2Notebook/1.0 (Educational Tool; mailto:paper2notebook@example.com)"
_MAX_RETRIES = 3
_INITIAL_BACKOFF = 5  # seconds


@dataclass
class PaperMetadata:
    arxiv_id: str
    title: str
    abstract: str
    authors: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    published: Optional[str] = None
    updated: Optional[str] = None
    pdf_url: str = ""
    doi: Optional[str] = None
    comment: Optional[str] = None


async def _request_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    max_retries: int = _MAX_RETRIES,
    initial_backoff: float = _INITIAL_BACKOFF,
    **kwargs,
) -> httpx.Response:
    """Make an HTTP request with exponential backoff on 429 / 5xx errors."""
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            resp = await client.request(method, url, **kwargs)
            if resp.status_code == 429 or resp.status_code >= 500:
                wait = initial_backoff * (2 ** attempt)
                logger.warning(
                    "ArXiv returned %s, retrying in %.1fs (attempt %d/%d)",
                    resp.status_code, wait, attempt + 1, max_retries + 1,
                )
                await asyncio.sleep(wait)
                continue
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError:
            raise
        except httpx.HTTPError as exc:
            last_exc = exc
            wait = initial_backoff * (2 ** attempt)
            logger.warning(
                "Request error: %s — retrying in %.1fs (attempt %d/%d)",
                exc, wait, attempt + 1, max_retries + 1,
            )
            await asyncio.sleep(wait)

    raise last_exc or httpx.HTTPError("Max retries exceeded for ArXiv request")


def extract_arxiv_id(user_input: str) -> str:
    """Extract ArXiv paper ID from various URL formats or plain ID."""
    text = user_input.strip()

    # URL patterns: arxiv.org/abs/XXXX.XXXXX, arxiv.org/pdf/XXXX.XXXXX
    url_match = re.search(
        r"arxiv\.org/(?:abs|pdf|e-print)/(\d{4}\.\d{4,5}(?:v\d+)?)", text, re.I
    )
    if url_match:
        return url_match.group(1)

    # Old-style URL: arxiv.org/abs/hep-th/9901001
    old_url_match = re.search(
        r"arxiv\.org/(?:abs|pdf)/([a-z-]+/\d{7}(?:v\d+)?)", text, re.I
    )
    if old_url_match:
        return old_url_match.group(1)

    # Plain new-style ID: 2401.12345 or 2401.12345v2
    if re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", text):
        return text

    # Plain old-style ID: hep-th/9901001
    if re.fullmatch(r"[a-z-]+/\d{7}(?:v\d+)?", text):
        return text

    raise ValueError(
        f'Could not extract ArXiv ID from: "{text}". '
        "Please provide a valid ArXiv URL or paper ID."
    )


async def fetch_paper_metadata(arxiv_id: str) -> PaperMetadata:
    """Fetch paper metadata from the ArXiv Atom API."""
    # Polite delay before hitting ArXiv (they request ≤ 1 req / 3 s)
    await asyncio.sleep(3)

    params = {"id_list": arxiv_id}

    async with httpx.AsyncClient(
        timeout=30,
        follow_redirects=True,
        headers={"User-Agent": _USER_AGENT},
    ) as client:
        resp = await _request_with_retry(client, "GET", ARXIV_API_URL, params=params)

    root = ET.fromstring(resp.text)
    entry = root.find(f"{ATOM_NS}entry")
    if entry is None:
        raise ValueError(f"No paper found for ArXiv ID: {arxiv_id}")

    title = (entry.findtext(f"{ATOM_NS}title") or "").replace("\n", " ").strip()
    if not title:
        raise ValueError(f"Could not parse metadata for ArXiv ID: {arxiv_id}")

    abstract = (entry.findtext(f"{ATOM_NS}summary") or "No abstract available.").strip()
    published = entry.findtext(f"{ATOM_NS}published")
    updated = entry.findtext(f"{ATOM_NS}updated")

    authors = [
        name_el.text.strip()
        for author_el in entry.findall(f"{ATOM_NS}author")
        if (name_el := author_el.find(f"{ATOM_NS}name")) is not None and name_el.text
    ]

    categories = list(
        dict.fromkeys(
            el.get("term", "")
            for el in entry.findall(f"{ATOM_NS}category")
            if el.get("term")
        )
    )

    # PDF link
    pdf_url = f"http://arxiv.org/pdf/{arxiv_id}"
    for link_el in entry.findall(f"{ATOM_NS}link"):
        if link_el.get("title") == "pdf":
            pdf_url = link_el.get("href", pdf_url)
            break

    doi_el = entry.find(f"{ARXIV_NS}doi")
    doi = doi_el.text.strip() if doi_el is not None and doi_el.text else None

    comment_el = entry.find(f"{ARXIV_NS}comment")
    comment = comment_el.text.strip() if comment_el is not None and comment_el.text else None

    return PaperMetadata(
        arxiv_id=arxiv_id,
        title=title,
        abstract=abstract,
        authors=authors,
        categories=categories,
        published=published,
        updated=updated,
        pdf_url=pdf_url,
        doi=doi,
        comment=comment,
    )


async def download_pdf(pdf_url: str) -> bytes:
    """Download PDF binary content from ArXiv (with rate-limit-friendly delay)."""
    await asyncio.sleep(3)  # ArXiv asks for ≤ 1 req / 3 s

    async with httpx.AsyncClient(
        timeout=60,
        follow_redirects=True,
        headers={"User-Agent": _USER_AGENT},
    ) as client:
        resp = await _request_with_retry(client, "GET", pdf_url)
        return resp.content

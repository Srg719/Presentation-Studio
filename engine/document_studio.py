"""Lightweight Document-to-Slides Extractor for Presentation Studio.

Adapted from Presenton's documents_loader + ScoreBasedChunker using
already-installed PyMuPDF (``fitz``) and ``python-docx`` — zero extra heavy
runtimes, OCR daemons, or vector stores required.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pymupdf as fitz
from docx import Document

ALLOWED_DOC_EXTS = {".pdf", ".docx", ".txt", ".md"}
MAX_DOC_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_PDF_PAGES = 60

_NUMBERED_HEAD_RE = re.compile(r"^(?:chapter\s+\d+[:.\-\s]|\d+(?:\.\d+){0,2}[.)]\s+[A-Z])", re.IGNORECASE)


def extract_document_text(filepath: Path) -> tuple[str, dict[str, Any]]:
    """Extract readable text (preserving heading hints) from PDF, DOCX, TXT, or MD."""
    filepath = Path(filepath)
    if not filepath.exists() or not filepath.is_file():
        raise ValueError("Document file not found")
    if filepath.stat().st_size > MAX_DOC_BYTES:
        raise ValueError("Document exceeds 25 MB limit")

    ext = filepath.suffix.lower()
    if ext not in ALLOWED_DOC_EXTS:
        raise ValueError("Only .pdf, .docx, .txt, and .md documents are supported")

    chunks: list[str] = []
    pages_or_sections = 0

    if ext == ".pdf":
        try:
            with fitz.open(str(filepath)) as doc:
                if len(doc) == 0:
                    raise ValueError("Uploaded PDF has no pages")
                pages_or_sections = min(len(doc), MAX_PDF_PAGES)
                for i in range(pages_or_sections):
                    txt = (doc[i].get_text("text") or "").strip()
                    if txt:
                        chunks.append(txt)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Could not read PDF document: {exc}") from exc
    elif ext == ".docx":
        try:
            doc = Document(str(filepath))
            for p in doc.paragraphs:
                txt = p.text.strip()
                if not txt:
                    continue
                style_name = (getattr(p.style, "name", "") or "").lower()
                if "title" in style_name or "heading 1" in style_name:
                    chunks.append(f"# {txt}")
                    pages_or_sections += 1
                elif "heading 2" in style_name:
                    chunks.append(f"## {txt}")
                    pages_or_sections += 1
                elif "heading" in style_name:
                    chunks.append(f"### {txt}")
                    pages_or_sections += 1
                else:
                    chunks.append(txt)
            for tbl in doc.tables:
                for row in tbl.rows:
                    cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip()]
                    if cells:
                        chunks.append(" | ".join(cells))
            pages_or_sections = max(1, pages_or_sections)
        except Exception as exc:
            raise ValueError(f"Could not read Word document: {exc}") from exc
    else:
        try:
            raw = filepath.read_text(encoding="utf-8", errors="replace").strip()
        except Exception as exc:
            raise ValueError(f"Could not read text document: {exc}") from exc
        if raw:
            chunks.append(raw)
        pages_or_sections = max(1, len(re.findall(r"(?m)^#{1,3}\s+", raw)) or 1)

    full_text = "\n\n".join(chunks).strip()
    words = len(full_text.split())
    if words < 5:
        raise ValueError("Document contains little or no extractable text (scanned PDFs are not supported offline)")

    return full_text, {
        "pages_or_sections": pages_or_sections,
        "words": words,
        "ext": ext.lstrip("."),
    }


def _clean_heading_text(raw: str) -> str:
    txt = re.sub(r"^#{1,6}\s*", "", str(raw or "").strip())
    txt = re.sub(r"\s+", " ", txt).strip(" -:\t")
    return txt[:68] if txt else "Key Section"


def _summarize_body_to_bullets(body: str, max_bullets: int = 3) -> list[str]:
    """Turn raw section text into concise slide-ready bullets (no heavy LLM required)."""
    raw_lines = [ln.strip() for ln in str(body or "").splitlines() if ln.strip()]
    bullets: list[str] = []

    for ln in raw_lines:
        clean = re.sub(r"^[\-\*\u2022\u25aa\d\.\)]+\s*", "", ln).strip()
        if len(clean) < 10:
            continue
        if len(clean) > 130:
            parts = re.split(r"(?<=[.!?])\s+", clean)
            for part in parts:
                part = part.strip()
                if len(part) >= 12:
                    bullets.append(part[:135])
                    if len(bullets) >= max_bullets:
                        return bullets
        else:
            bullets.append(clean)
            if len(bullets) >= max_bullets:
                return bullets

    if not bullets and body.strip():
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", body.strip())) if len(s.strip()) >= 10]
        bullets = [s[:135] for s in sentences[:max_bullets]]
    return bullets or ["Key findings extracted from the uploaded document."]


def _score_sections(sections: list[dict[str, Any]]) -> list[float]:
    """Score heading sections by hierarchy level, richness, and spacing (Presenton-inspired)."""
    scores: list[float] = []
    for i, sec in enumerate(sections):
        lvl = int(sec.get("level") or 2)
        score = max(1.0, 10.0 - (lvl - 1) * 2.0)
        if i == 0:
            score += 4.0
        body_words = len(str(sec.get("body") or "").split())
        if body_words >= 15:
            score += min(4.0, body_words / 40.0)
        else:
            score -= 2.0
        if i > 0:
            score += 0.5
        scores.append(score)
    return scores


def _parse_sections(raw_text: str) -> list[dict[str, Any]]:
    lines = raw_text.splitlines()
    sections: list[dict[str, Any]] = []
    cur_head: str | None = None
    cur_lvl = 2
    cur_body: list[str] = []

    def _flush() -> None:
        if cur_head is not None or cur_body:
            body_txt = "\n".join(cur_body).strip()
            if cur_head or body_txt:
                sections.append({
                    "heading": _clean_heading_text(cur_head or (body_txt.splitlines()[0][:64] if body_txt else "Overview")),
                    "level": cur_lvl,
                    "body": body_txt,
                })

    for raw_ln in lines:
        ln = raw_ln.strip()
        if not ln:
            if cur_body and cur_body[-1] != "":
                cur_body.append("")
            continue
        if ln.startswith("#"):
            _flush()
            cur_lvl = min(6, len(ln) - len(ln.lstrip("#")))
            cur_head = ln
            cur_body = []
        elif len(ln) <= 78 and not ln.endswith(".") and _NUMBERED_HEAD_RE.match(ln):
            _flush()
            cur_lvl = 2
            cur_head = ln
            cur_body = []
        else:
            cur_body.append(ln)
    _flush()

    # Fallback: if document had no headings (e.g. flat PDF text), chunk evenly by paragraphs
    if len(sections) <= 1:
        paras = [p.strip() for p in re.split(r"\n\s*\n+", raw_text) if len(p.strip()) >= 20]
        if len(paras) >= 2:
            sections = []
            for p in paras:
                first_line = re.split(r"(?<=[.!?])\s+", p.replace("\n", " "))[0]
                head = first_line[:58].rstrip(".,;:")
                sections.append({"heading": _clean_heading_text(head), "level": 2, "body": p})
    return sections


def chunk_document_to_slides(
    raw_text: str,
    fallback_topic: str = "Document Presentation",
    slide_count: int = 8,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Select the top `slide_count` evenly spaced sections and format as an editable script."""
    target_n = max(2, min(24, int(slide_count or 8)))
    sections = _parse_sections(raw_text)
    if not sections:
        sections = [{"heading": fallback_topic, "level": 1, "body": raw_text[:800]}]

    if len(sections) > target_n:
        scores = _score_sections(sections)
        ranked = sorted(range(len(sections)), key=lambda i: (-scores[i], i))
        chosen_idx = sorted(ranked[:target_n])
        selected = [sections[i] for i in chosen_idx]
    elif len(sections) < target_n:
        # Split long sections so requested slide count stays natural
        selected = list(sections)
        while len(selected) < target_n:
            longest_i = max(range(len(selected)), key=lambda i: len(selected[i]["body"]))
            longest = selected[longest_i]
            words = longest["body"].split()
            if len(words) < 30:
                break
            mid = len(words) // 2
            left_body = " ".join(words[:mid])
            right_body = " ".join(words[mid:])
            longest["body"] = left_body
            selected.insert(longest_i + 1, {
                "heading": f"{longest['heading'][:48]} (cont.)",
                "level": longest["level"],
                "body": right_body,
            })
    else:
        selected = sections

    blocks: list[str] = []
    for idx, sec in enumerate(selected, start=1):
        bullets = _summarize_body_to_bullets(sec["body"], max_bullets=3)
        block_lines = [f"Slide {idx}: {sec['heading']}"] + bullets
        blocks.append("\n".join(block_lines))

    suggested_topic = _clean_heading_text(selected[0]["heading"] if selected else fallback_topic)
    if suggested_topic.lower() in ("introduction", "overview", "abstract", "key section"):
        suggested_topic = _clean_heading_text(fallback_topic)

    own_script = "\n\n---\n\n".join(blocks)
    m = meta or {}
    return {
        "topic": suggested_topic,
        "slide_count": len(selected),
        "own_script": own_script,
        "word_count": int(m.get("words") or len(raw_text.split())),
        "pages_or_sections": int(m.get("pages_or_sections") or len(selected)),
        "ext": str(m.get("ext") or "txt"),
        "preview_excerpt": re.sub(r"\s+", " ", raw_text).strip()[:240],
    }

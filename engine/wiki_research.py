"""Zero-Key Wikipedia Knowledge & Verified Image Research Engine.

When no Gemini or OpenAI API key is connected, Presentation Studio uses this
lightweight stdlib-only module (zero local GPU, zero extra dependencies) to:
1. Find the most relevant Wikipedia article for the user's topic + subtitle
   (filtering out "List of...", disambiguation pages, and irrelevant hits).
2. Extract real factual section headings, concise bullets, and natural spoken
   scripts stripped of citation brackets.
3. Return verified images directly attached to that article (no random keyword
   hallucinations, no watermarks).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import image_studio as img_studio

_USER_AGENT = "PresentationStudio/1.6 (Academic Presentation Builder; https://github.com)"
_WIKI_API = "https://en.wikipedia.org/w/api.php"
_COMMONS_API = "https://commons.wikimedia.org/w/api.php"

_BAD_TITLE_PREFIXES = (
    "list of ",
    "outline of ",
    "index of ",
    "timeline of ",
    "category:",
    "template:",
    "portal:",
    "glossary of ",
)

_SKIP_SECTIONS = {
    "see also",
    "references",
    "further reading",
    "external links",
    "notes",
    "bibliography",
    "gallery",
    "sources",
    "footnotes",
    "citations",
    "works cited",
    "explanatory notes",
}

_BAD_IMAGE_WORDS = (
    "logo",
    "flag",
    "coat_of_arms",
    "coat of arms",
    "emblem",
    "icon",
    "stub",
    "commons-logo",
    "wiki",
    "pictogram",
    "symbol",
    "sign_at_",
    "sign at ",
    "garbage_can",
    "garbage can",
    "map_of_",
    "map of ",
    "wappen",
    "wordmark",
    "corrective statement",
    "banner",
    "seal_of_",
    "badge",
)

_EFFECT_INTENT_WORDS = {"effect", "effects", "harm", "harms", "impact", "impacts", "risk", "risks", "health", "abuse", "danger", "dangers"}
_STOP_TOKENS = {"the", "and", "for", "with", "from", "that", "this", "what", "how", "why", "into", "about", "effect", "effects"}
_RASTER_EXTS = (".jpg", ".jpeg", ".png", ".webp")


def _api_get_json(base_url: str, params: dict[str, str], timeout_s: int = 10) -> dict[str, Any]:
    url = f"{base_url}?{urlencode(params)}"
    req = Request(url, headers={"User-Agent": _USER_AGENT})
    with urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if len(w) >= 3]


def _is_bad_title(title: str) -> bool:
    low = str(title or "").strip().lower()
    if not low or "(disambiguation)" in low:
        return True
    return any(low.startswith(pref) for pref in _BAD_TITLE_PREFIXES)


def _score_article_title(candidate: str, topic: str, subtitle: str) -> float:
    cand_low = candidate.lower()
    cand_toks = set(_tokenize(candidate))
    topic_toks = [t for t in _tokenize(topic) if t not in _STOP_TOKENS]
    sub_toks = [t for t in _tokenize(subtitle) if t not in _STOP_TOKENS]
    all_raw = set(_tokenize(f"{topic} {subtitle}"))

    score = 0.0
    if topic.strip().lower() == cand_low:
        score += 30.0
    elif topic.strip().lower() in cand_low:
        score += 12.0

    for t in topic_toks:
        if t in cand_toks:
            score += 10.0
        elif t in cand_low:
            score += 4.0

    for t in sub_toks:
        if t in cand_toks:
            score += 4.0
        elif t in cand_low:
            score += 1.5

    # Strongly prefer "Health effects of..." / "Effects of..." when user asks about effects/harms
    if all_raw & _EFFECT_INTENT_WORDS:
        if "health effects" in cand_low or "effects of" in cand_low:
            score += 24.0
        elif "passive " in cand_low or "secondhand" in cand_low:
            score += 5.0
        if "ban" in cand_low and "ban" not in all_raw:
            score -= 14.0
        if "tax" in cand_low or "law" in cand_low:
            score -= 10.0

    # Slight preference for concise encyclopedic titles
    score -= max(0, len(cand_toks) - 4) * 1.2
    return score


def find_best_article(topic: str, subtitle: str = "", timeout_s: int = 8) -> Optional[str]:
    """Search English Wikipedia and return the best non-list article title."""
    clean_topic = re.sub(r"\s+", " ", str(topic or "")).strip()
    clean_sub = re.sub(r"\s+", " ", str(subtitle or "")).strip()
    if not clean_topic:
        return None

    queries = []
    if clean_sub:
        queries.append(f"{clean_topic} {clean_sub}")
    # Boost health-effect phrasing explicitly for queries like "Smoking effect"
    if set(_tokenize(f"{clean_topic} {clean_sub}")) & _EFFECT_INTENT_WORDS:
        core_words = [w for w in _tokenize(clean_topic) if w not in _EFFECT_INTENT_WORDS]
        if core_words:
            queries.append(f"Health effects of {' '.join(core_words)}")
    queries.append(clean_topic)

    candidates: list[str] = []
    seen: set[str] = set()
    for q in queries:
        try:
            data = _api_get_json(_WIKI_API, {
                "action": "query",
                "list": "search",
                "srsearch": q,
                "srlimit": "8",
                "format": "json",
            }, timeout_s=timeout_s)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError):
            continue
        for hit in (data.get("query") or {}).get("search") or []:
            title = str(hit.get("title") or "").strip()
            if _is_bad_title(title) or title in seen:
                continue
            seen.add(title)
            candidates.append(title)
        if len(candidates) >= 8 and clean_topic.lower() in {c.lower() for c in candidates}:
            break

    if not candidates:
        return None
    best = max(candidates, key=lambda t: _score_article_title(t, clean_topic, clean_sub))
    return best


def _clean_wiki_text(text: str) -> str:
    txt = re.sub(r"\[\d+\]", "", str(text or ""))
    txt = re.sub(r"\[citation needed\]", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\{\{[^}]*\}\}", "", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def _split_sentences(text: str) -> list[str]:
    clean = _clean_wiki_text(text)
    if not clean:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", clean)
    return [p.strip() for p in parts if 22 <= len(p.strip()) <= 260]


def _trim_bullet(sent: str, max_len: int = 122) -> str:
    s = sent.strip()
    if len(s) <= max_len:
        return s
    cut = s[:max_len].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{cut}..."


def _parse_wiki_sections(extract: str) -> list[dict[str, str]]:
    """Split Wikipedia explaintext output into lead overview + level-2 sections."""
    lines = str(extract or "").splitlines()
    sections: list[dict[str, str]] = []
    cur_title = "Overview"
    cur_lines: list[str] = []

    def _flush() -> None:
        raw_body = "\n".join(cur_lines).strip()
        # Strip level-3 subheadings inside body to keep prose readable
        raw_body = re.sub(r"(?m)^===+.*===+$", "", raw_body).strip()
        if cur_title.strip().lower() in _SKIP_SECTIONS:
            return
        sents = _split_sentences(raw_body)
        if sents:
            sections.append({"title": cur_title.strip(), "body": " ".join(sents[:6])})

    for ln in lines:
        m = re.match(r"^==\s*([^=]+?)\s*==$", ln.strip())
        if m:
            _flush()
            cur_title = m.group(1).strip()
            cur_lines = []
        elif not ln.strip().startswith("==="):
            cur_lines.append(ln)
    _flush()
    return sections


def _filter_article_image_titles(raw_images: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for img in raw_images or []:
        title = str(img.get("title") or "").strip()
        low = title.lower()
        if not title or title in seen:
            continue
        if not low.endswith(_RASTER_EXTS):
            continue
        if any(bad in low for bad in _BAD_IMAGE_WORDS):
            continue
        seen.add(title)
        out.append(title)
    return out


def fetch_wikipedia_research(
    topic: str,
    subtitle: str = "",
    slide_count: int = 8,
    script_level: str = "university",
    vocab_level: str = "academic_uk",
    assignments: list[dict[str, Any]] | None = None,
    timeout_s: int = 10,
) -> Optional[dict[str, Any]]:
    """Fetch real encyclopedic slides and verified article image titles for a topic."""
    title = find_best_article(topic, subtitle=subtitle, timeout_s=min(timeout_s, 8))
    if not title:
        return None

    try:
        data = _api_get_json(_WIKI_API, {
            "action": "query",
            "titles": title,
            "redirects": "1",
            "prop": "extracts|images",
            "explaintext": "1",
            "exsectionformat": "wiki",
            "imlimit": "35",
            "format": "json",
        }, timeout_s=timeout_s)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    pages = (data.get("query") or {}).get("pages") or {}
    if not pages:
        return None
    page = next(iter(pages.values()))
    if page.get("missing") is not None:
        return None

    resolved_title = str(page.get("title") or title).strip()
    extract = str(page.get("extract") or "")
    sections = _parse_wiki_sections(extract)
    if len(sections) < 2:
        return None

    # Pick slide_count evenly spaced sections (always include lead overview first)
    target_n = max(2, min(24, int(slide_count or 8)))
    if len(sections) > target_n:
        if target_n == 1:
            selected = [sections[0]]
        else:
            step = (len(sections) - 1) / float(target_n - 1)
            indices = sorted({int(round(i * step)) for i in range(target_n)})
            selected = [sections[i] for i in indices]
            while len(selected) < target_n:
                for sec in sections:
                    if sec not in selected:
                        selected.append(sec)
                        if len(selected) >= target_n:
                            break
    else:
        selected = list(sections)

    def _owner_for(num: int) -> dict[str, Any]:
        for a in (assignments or []):
            if a.get("start", 1) <= num <= a.get("end", 999):
                return a
        return (assignments[0] if assignments else {"name": "Presenter", "id": ""})

    # Choose motion diagram fallback key based on topic
    t_low = f"{topic} {resolved_title}".lower()
    if any(k in t_low for k in ("smok", "tobacco", "lung", "health", "cancer", "heart", "disease", "medical", "drug")):
        diag_seq = ["kpi_bars", "system_pipeline", "bci_eeg", "neural_network"]
    elif any(k in t_low for k in ("cyber", "security", "network", "attack", "firewall")):
        diag_seq = ["cyber_radar", "system_pipeline", "kpi_bars", "neural_network"]
    elif any(k in t_low for k in ("econ", "market", "demand", "supply", "price", "gdp")):
        diag_seq = ["econ_supply_demand", "kpi_bars", "system_pipeline"]
    elif any(k in t_low for k in ("sort", "algorithm", "dsa", "graph", "tree", "code")):
        diag_seq = ["sorting_dsa", "system_pipeline", "kpi_bars", "neural_network"]
    else:
        diag_seq = ["system_pipeline", "kpi_bars", "neural_network", "econ_supply_demand"]

    slides: list[dict[str, Any]] = []
    for idx, sec in enumerate(selected[:target_n]):
        sents = _split_sentences(sec["body"])
        bullets = [_trim_bullet(s) for s in sents[:3]]
        if not bullets:
            bullets = [f"Key findings regarding {sec['title'].lower()} in {resolved_title}."]

        owner = _owner_for(idx + 1)
        next_owner = _owner_for(idx + 2) if idx + 1 < len(selected[:target_n]) else None
        next_name = next_owner["name"] if (next_owner and next_owner["name"] != owner["name"]) else None

        spoken_parts = sents[:2] if script_level == "school" else sents[:3]
        spoken = " ".join(spoken_parts).strip()
        if next_name:
            spoken = f"{spoken} Next, {next_name} will cover {selected[idx + 1]['title']}."

        slide_title = (
            f"{topic}: {sec['title']}"
            if idx == 0 and sec["title"].lower() == "overview" and len(f"{topic}: {sec['title']}") <= 64
            else sec["title"][:64]
        )
        slides.append({
            "num": idx + 1,
            "section": sec["title"][:24],
            "title": slide_title,
            "bullets": bullets,
            "spoken": spoken or bullets[0],
            "presenter_name": owner.get("name", "Presenter"),
            "presenter_id": owner.get("id", ""),
            "motion_key": diag_seq[idx % len(diag_seq)],
        })

    # If Wikipedia had fewer sections than requested slides, top up with clean summary slide
    while len(slides) < target_n:
        num = len(slides) + 1
        owner = _owner_for(num)
        lead_sents = _split_sentences(sections[0]["body"])
        bullets = [_trim_bullet(s) for s in lead_sents[1:4]] or [f"Summary of key findings on {resolved_title}."]
        slides.append({
            "num": num,
            "section": "Summary",
            "title": f"Key Takeaways: {topic}"[:64],
            "bullets": bullets,
            "spoken": " ".join(bullets),
            "presenter_name": owner.get("name", "Presenter"),
            "presenter_id": owner.get("id", ""),
            "motion_key": "kpi_bars",
        })

    img_titles = _filter_article_image_titles(page.get("images") or [])
    return {
        "article_title": resolved_title,
        "slides": slides,
        "image_titles": img_titles,
    }


def fetch_verified_article_images(
    image_titles: list[str],
    save_dir: Path,
    limit: int = 10,
    timeout_s: int = 12,
) -> list[dict[str, str]]:
    """Batch-resolve Wikipedia article image titles and download verified raster thumbnails."""
    clean_titles = [t for t in (image_titles or []) if t.startswith("File:")][:20]
    if not clean_titles:
        return []

    try:
        data = _api_get_json(_COMMONS_API, {
            "action": "query",
            "titles": "|".join(clean_titles),
            "prop": "imageinfo",
            "iiprop": "url|mime|size",
            "iiurlwidth": "900",
            "format": "json",
        }, timeout_s=timeout_s)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError):
        return []

    pages = (data.get("query") or {}).get("pages") or {}
    downloaded: list[dict[str, str]] = []
    for page in pages.values():
        if len(downloaded) >= limit:
            break
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get("mime") or "").lower()
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        w = int(info.get("width") or 0)
        h = int(info.get("height") or 0)
        if w < 300 or h < 200:
            continue
        ratio = w / float(h)
        if ratio < 0.55 or ratio > 2.6:
            continue
        thumb_url = str(info.get("thumburl") or info.get("url") or "").strip()
        if not thumb_url.startswith("https://"):
            continue
        raw_title = str(page.get("title") or "Article visual")
        try:
            meta = img_studio.download_wikimedia_image(thumb_url, raw_title, save_dir=save_dir, timeout_s=timeout_s)
            downloaded.append(meta)
        except Exception:
            continue
    return downloaded

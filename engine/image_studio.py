"""Zero-GPU Hybrid Image Studio for Presentation Studio.

Enables users on low-end, GPU-less PCs (e.g., Intel Dual Core, 4–8 GB RAM)
to attach crisp slide visuals with near-zero local CPU usage:

1. Tier 1 — BYOK Gemini (``gemini-nano-banana-2.1``) and ChatGPT/OpenAI
   (``gpt-image-1`` / ``dall-e-3``) when a session-only API key is supplied
   (never logged or saved to disk). Falls back cleanly to Tier 2.
2. Tier 2 — Free zero-key cloud AI via Pollinations.ai.
3. Tier 3 — Free Wikimedia Commons photo/diagram search with strict SSRF allowlisting.
4. Tier 4 — Per-slide custom image upload (.png/.jpg/.jpeg/.webp/.gif).
"""

from __future__ import annotations

import base64
import hashlib
import io
import ipaddress
import json
import math
import os
import re
import time
from pathlib import Path
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

from PIL import Image, ImageOps
from werkzeug.utils import secure_filename

TARGET_W = 900
TARGET_H = 560
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB per slide image
ALLOWED_UPLOAD_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
ALLOWED_WIKI_MIMES = {"image/jpeg", "image/png", "image/svg+xml", "image/webp"}
_USER_AGENT = "PresentationStudio/1.0 (Academic Presentation Builder; https://github.com)"

IMAGE_STYLES: dict[str, dict[str, str]] = {
    "editorial": {
        "name": "Editorial illustration",
        "directive": (
            "clean editorial vector illustration, minimalist academic design, "
            "balanced composition, no text, no watermark"
        ),
    },
    "photorealistic": {
        "name": "Photorealistic",
        "directive": (
            "high-resolution natural photography, clean studio lighting, "
            "sharp focus, editorial framing, no text, no watermark"
        ),
    },
    "scientific": {
        "name": "Scientific diagram",
        "directive": (
            "clean scientific technical illustration, crisp lines, textbook "
            "infographic clarity, high contrast, no cluttered text, no watermark"
        ),
    },
    "minimal_3d": {
        "name": "Minimal 3D",
        "directive": (
            "minimalist matte 3D isometric illustration, soft diffused studio "
            "lighting, clean backdrop, modern presentation graphic, no text, no watermark"
        ),
    },
}

IMAGE_STYLE_META: list[dict[str, str]] = [
    {"key": k, "name": v["name"]} for k, v in IMAGE_STYLES.items()
]


def _hex_luminance(hex_color: str) -> float:
    s = (hex_color or "F6F1E4").strip().lstrip("#")
    if len(s) != 6:
        return 0.9
    try:
        r = int(s[0:2], 16) / 255.0
        g = int(s[2:4], 16) / 255.0
        b = int(s[4:6], 16) / 255.0
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    except ValueError:
        return 0.9


def build_styled_prompt(
    prompt: str,
    style: str = "editorial",
    canvas_hex: str = "#F6F1E4",
    primary_hex: str = "#2743D8",
) -> str:
    """Append style directive and slide-canvas lighting mood so visuals match the deck."""
    clean_prompt = re.sub(r"\s+", " ", str(prompt or "")).strip()
    directive = IMAGE_STYLES.get(style, IMAGE_STYLES["editorial"])["directive"]
    mood = (
        "dark moody background palette"
        if _hex_luminance(canvas_hex) < 0.35
        else "clean bright light background palette"
    )
    accent = (primary_hex or "#2743D8").strip().lstrip("#")
    if re.fullmatch(r"[0-9A-Fa-f]{6}", accent):
        accent_cue = f"subtle #{accent.upper()} accent tones"
    else:
        accent_cue = "restrained academic accent tones"
    return f"{clean_prompt}, {directive}, {mood}, {accent_cue}"


def _save_fitted_jpeg(raw_bytes: bytes, dest: Path) -> None:
    """Validate image bytes with Pillow and center-fit to 900x560 optimized JPEG."""
    with Image.open(io.BytesIO(raw_bytes)) as im:
        im.load()
        if im.mode in ("RGBA", "LA", "P"):
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[3])
            rgb = bg
        else:
            rgb = im.convert("RGB")
        fitted = ImageOps.fit(
            rgb,
            (TARGET_W, TARGET_H),
            method=Image.Resampling.LANCZOS,
        )
        dest.parent.mkdir(parents=True, exist_ok=True)
        fitted.save(str(dest), format="JPEG", quality=90, optimize=True)


_DEFAULT_GEMINI_BASE = "https://generativelanguage.googleapis.com"
_DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"


def _fetch_bytes(url: str, timeout_s: int) -> bytes:
    req = Request(url, headers={"User-Agent": _USER_AGENT})
    with urlopen(req, timeout=timeout_s) as resp:
        return resp.read()


def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout_s: int = 40,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json", "User-Agent": _USER_AGENT}
    req_headers.update(headers)
    req = Request(url, data=body, headers=req_headers, method="POST")
    with urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def validate_ai_base_url(raw_url: str, default_url: str) -> str:
    """Validate and normalize a custom AI endpoint URL (strict public HTTPS SSRF guard)."""
    cleaned = str(raw_url or "").strip()
    if not cleaned:
        return default_url
    try:
        parsed = urlparse(cleaned)
    except ValueError as exc:
        raise ValueError("Custom AI endpoint URL must be a public https:// URL") from exc
    if parsed.scheme != "https":
        raise ValueError("Custom AI endpoint URL must be a public https:// URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Custom AI endpoint URL must be a public https:// URL")
    host = (parsed.hostname or "").strip().lower()
    if not host or host == "localhost" or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError("Custom AI endpoint URL must be a public https:// URL")
    try:
        ip_obj = ipaddress.ip_address(host)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        ):
            raise ValueError("Custom AI endpoint URL must be a public https:// URL")
    except ValueError as exc:
        if "public https://" in str(exc):
            raise

    path = parsed.path.rstrip("/")
    for suffix in ("/images/generations", "/chat/completions", "/interactions"):
        if path.lower().endswith(suffix):
            path = path[: -len(suffix)].rstrip("/")
    if default_url == _DEFAULT_OPENAI_BASE and path == "":
        path = "/v1"

    port_part = f":{parsed.port}" if parsed.port else ""
    return f"https://{host}{port_part}{path}"


def format_http_error(exc: Exception, provider_label: str = "AI provider") -> str:
    """Turn HTTPError/network exceptions into clear, key-safe user diagnostics."""
    if isinstance(exc, HTTPError):
        code = int(getattr(exc, "code", 0) or 0)
        raw_msg = ""
        err_code = ""
        try:
            body_txt = exc.read().decode("utf-8", errors="replace")
            parsed = json.loads(body_txt)
            err_obj = parsed.get("error") if isinstance(parsed, dict) else None
            if isinstance(err_obj, dict):
                raw_msg = str(err_obj.get("message") or "").strip()
                err_code = str(err_obj.get("code") or err_obj.get("status") or "").strip()
            elif isinstance(parsed, dict) and parsed.get("message"):
                raw_msg = str(parsed["message"]).strip()
            else:
                raw_msg = body_txt[:220].strip()
        except Exception:
            raw_msg = str(exc.reason or "").strip()

        low = f"{err_code} {raw_msg}".lower()
        if "free tier" in low and ("image" in low or "not available" in low or "limit: 0" in low):
            return (
                f"{provider_label}: Free Tier supports script generation, but AI image generation "
                "requires Paid Tier billing on Google AI Studio. Use 'Fill free vector icon visuals' "
                "or 'Copy prompt' + 'Upload image' in Review all."
            )
        if code == 429 and "limit: 0" in low and "gemini" in provider_label.lower():
            return (
                f"{provider_label}: Free Tier image quota is 0 (requires Paid Tier billing on Google AI Studio). "
                "Use 'Fill free vector icon visuals' or 'Copy prompt' + 'Upload image' in Review all."
            )
        if code == 401 or "invalid_api_key" in low or "api_key_invalid" in low or "invalid x-api-key" in low:
            return f"{provider_label}: Invalid API key (HTTP {code or 401}). Check for extra spaces or generate a new key."
        if code == 429 and any(k in low for k in ("insufficient_quota", "billing", "exceeded your current quota", "credit")):
            return (
                f"{provider_label}: No API credits / quota exceeded (HTTP 429). "
                "Note: ChatGPT Free/Plus web plans do not include OpenAI API credits — "
                "add API billing, or use a free Gemini / Groq / OpenRouter key."
            )
        if code == 429:
            return f"{provider_label}: Rate limit reached (HTTP 429). Wait a few seconds and try again."
        if code == 403 and any(k in low for k in ("quota", "billing", "permission", "not enabled", "leaked")):
            detail = raw_msg[:160] or "Access denied"
            return f"{provider_label}: Access denied (HTTP 403) — {detail}"
        short = raw_msg[:180] or str(exc.reason or "Request failed")
        return f"{provider_label}: HTTP {code} — {short}"

    return f"{provider_label}: {str(exc)[:180]}"


def _extract_gemini_image_b64(data: dict[str, Any]) -> Optional[str]:
    """Extract base64 image payload from a Gemini Interactions / generateContent JSON response."""
    top = data.get("output_image")
    if isinstance(top, dict) and top.get("data"):
        return str(top["data"])
    for out_item in (data.get("outputs") or []):
        if isinstance(out_item, dict) and out_item.get("type") == "image" and out_item.get("data"):
            return str(out_item["data"])
    for step in (data.get("steps") or []):
        if not isinstance(step, dict):
            continue
        for key in ("content", "parts"):
            items = step.get(key)
            if not isinstance(items, list):
                continue
            for item in items:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "image" and item.get("data"):
                    return str(item["data"])
                inline = item.get("inlineData") or item.get("inline_data")
                if isinstance(inline, dict) and inline.get("data"):
                    return str(inline["data"])
    for cand in (data.get("candidates") or []):
        if not isinstance(cand, dict):
            continue
        for part in ((cand.get("content") or {}).get("parts") or []):
            if not isinstance(part, dict):
                continue
            inline = part.get("inlineData") or part.get("inline_data")
            if isinstance(inline, dict) and inline.get("data"):
                return str(inline["data"])
    return None


DEFAULT_IMAGE_SIZE = "1024x1024"
OPENAI_IMAGE_SIZES = ("1024x1024", "1536x1024", "1024x1536")
GEMINI_ASPECT_RATIOS = ("1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9")


def _closest_ratio_option(
    target_size: tuple[float, float] | None,
    options: tuple[str, ...],
    separator: str,
) -> str | None:
    """Pick the supported ratio option closest in log-space to target_size (Presenton-inspired)."""
    if not target_size or target_size[0] <= 0 or target_size[1] <= 0:
        return None
    target_ratio = float(target_size[0]) / float(target_size[1])

    def _ratio(opt: str) -> float:
        w, h = opt.split(separator)
        return float(w) / float(h)

    return min(options, key=lambda opt: abs(math.log(target_ratio / _ratio(opt))))


def _gemini_aspect_ratio(target_size: tuple[float, float] | None) -> str:
    return _closest_ratio_option(target_size, GEMINI_ASPECT_RATIOS, ":") or "16:9"


def _openai_image_size(target_size: tuple[float, float] | None) -> str:
    return _closest_ratio_option(target_size, OPENAI_IMAGE_SIZES, "x") or "1536x1024"


def _generate_gemini_image(
    full_prompt: str,
    api_key: str,
    base_url: str = "",
    timeout_s: int = 35,
    target_size: tuple[float, float] | None = (TARGET_W, TARGET_H),
) -> Optional[bytes]:
    """Generate an image via Gemini Nano Banana (SDK + REST v1/v1beta multi-model fallback)."""
    base = validate_ai_base_url(base_url, _DEFAULT_GEMINI_BASE)
    aspect = _gemini_aspect_ratio(target_size)
    image_models = (
        "gemini-nano-banana-2.1",
        "gemini-3.1-flash-image",
        "gemini-3.1-flash-lite-image",
        "gemini-2.5-flash-image",
    )
    last_err: str = ""

    # Path A: official google-genai SDK when installed & using default Google endpoint
    if not str(base_url or "").strip():
        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            if hasattr(client, "interactions"):
                for model_name in image_models:
                    try:
                        interaction = client.interactions.create(
                            model=model_name,
                            input=full_prompt,
                            response_format={"type": "image", "aspect_ratio": aspect},
                        )
                        out_img = getattr(interaction, "output_image", None)
                        if out_img and getattr(out_img, "data", None):
                            return base64.b64decode(out_img.data)
                    except Exception as exc:
                        last_err = format_http_error(exc, f"Gemini ({model_name})")
                        if "Invalid API key" in last_err or "Free Tier" in last_err or "No API credits" in last_err:
                            raise RuntimeError(last_err) from exc
        except RuntimeError:
            raise
        except Exception as exc:
            last_err = format_http_error(exc, "Gemini SDK")

    # Path B: zero-dependency HTTPS REST (official Interactions API Revision header)
    base_root = re.sub(r"/(v1beta|v1)$", "", base, flags=re.IGNORECASE).rstrip("/")
    for model_name in image_models:
        for api_ver in ("v1beta", "v1"):
            endpoint = f"{base_root}/{api_ver}/interactions"
            try:
                data = _post_json(
                    endpoint,
                    {
                        "model": model_name,
                        "input": full_prompt,
                        "response_format": {"type": "image", "aspect_ratio": aspect},
                    },
                    headers={
                        "x-goog-api-key": api_key,
                        "Api-Revision": "2026-05-20",
                    },
                    timeout_s=timeout_s,
                )
                b64 = _extract_gemini_image_b64(data)
                if b64:
                    return base64.b64decode(b64)
            except Exception as exc:
                last_err = format_http_error(exc, f"Gemini ({model_name})")
                if (
                    "Invalid API key" in last_err
                    or "Free Tier" in last_err
                    or "No API credits" in last_err
                    or (isinstance(exc, HTTPError) and exc.code in (401, 429))
                ):
                    raise RuntimeError(last_err) from exc
                continue
    if last_err:
        raise RuntimeError(last_err)
    return None


def _generate_openai_image(
    full_prompt: str,
    api_key: str,
    base_url: str = "",
    timeout_s: int = 40,
    target_size: tuple[float, float] | None = (TARGET_W, TARGET_H),
) -> Optional[bytes]:
    """Generate an image via ChatGPT / OpenAI (or compatible HTTPS endpoint URL)."""
    base = validate_ai_base_url(base_url, _DEFAULT_OPENAI_BASE)
    endpoint = f"{base}/images/generations"
    headers = {"Authorization": f"Bearer {api_key}"}
    oai_size = _openai_image_size(target_size)
    dalle_size = "1024x1792" if oai_size == "1024x1536" else ("1024x1024" if oai_size == "1024x1024" else "1792x1024")

    candidates = [
        {"model": "gpt-image-1", "prompt": full_prompt, "n": 1, "size": oai_size},
        {
            "model": "dall-e-3",
            "prompt": full_prompt,
            "n": 1,
            "size": dalle_size,
            "response_format": "b64_json",
        },
    ]
    data: dict[str, Any] | None = None
    for idx, payload in enumerate(candidates):
        try:
            data = _post_json(endpoint, payload, headers=headers, timeout_s=timeout_s)
            break
        except HTTPError as exc:
            if exc.code in (400, 403, 404, 422) and idx == 0:
                continue
            raise

    if not data:
        return None
    items = data.get("data") or []
    if not items or not isinstance(items[0], dict):
        return None
    item = items[0]
    if item.get("b64_json"):
        return base64.b64decode(str(item["b64_json"]))
    if item.get("url"):
        img_url = str(item["url"]).strip()
        validate_ai_base_url(img_url, img_url)
        return _fetch_bytes(img_url, timeout_s=timeout_s)
    return None


def generate_slide_image(
    prompt: str,
    style: str = "editorial",
    canvas_hex: str = "#F6F1E4",
    primary_hex: str = "#2743D8",
    gemini_api_key: Optional[str] = None,
    openai_api_key: Optional[str] = None,
    ai_provider: str = "auto",
    gemini_base_url: str = "",
    openai_base_url: str = "",
    save_dir: Path | None = None,
    timeout_s: int = 24,
    target_size: tuple[float, float] | None = (TARGET_W, TARGET_H),
    require_ai_key: bool = False,
) -> dict[str, str]:
    """Generate a slide visual via Gemini / ChatGPT (OpenAI), optionally falling back to Pollinations."""
    clean_prompt = re.sub(r"\s+", " ", str(prompt or "")).strip()
    if not clean_prompt:
        raise ValueError("Enter an image description before generating")
    if save_dir is None:
        raise ValueError("save_dir is required")
    if style not in IMAGE_STYLES:
        style = "editorial"

    # Fail fast with ValueError (HTTP 400) on invalid/SSRF custom endpoint URLs
    if str(gemini_base_url or "").strip():
        validate_ai_base_url(gemini_base_url, _DEFAULT_GEMINI_BASE)
    if str(openai_base_url or "").strip():
        validate_ai_base_url(openai_base_url, _DEFAULT_OPENAI_BASE)

    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)

    full_prompt = build_styled_prompt(
        clean_prompt,
        style=style,
        canvas_hex=canvas_hex,
        primary_hex=primary_hex,
    )
    digest = hashlib.sha256(full_prompt.encode("utf-8")).hexdigest()
    hash12 = digest[:12]
    seed = int(digest[:8], 16) % 999999
    caption = clean_prompt[:120]

    # Never log or persist any API key
    gem_key = (gemini_api_key or "").strip() or (os.environ.get("GEMINI_API_KEY") or "").strip()
    oai_key = (openai_api_key or "").strip() or (os.environ.get("OPENAI_API_KEY") or "").strip()
    provider = str(ai_provider or "auto").strip().lower()

    if require_ai_key and not gem_key and not oai_key:
        raise ValueError(
            "Connect a Gemini or ChatGPT API key in AI connect to generate AI images, "
            "or upload an image manually."
        )

    attempts: list[str] = []
    if provider == "openai":
        if oai_key:
            attempts.append("openai")
        if gem_key:
            attempts.append("gemini")
    else:
        if gem_key:
            attempts.append("gemini")
        if oai_key:
            attempts.append("openai")

    provider_errors: list[str] = []
    for p_name in attempts:
        try:
            if p_name == "gemini":
                img_bytes = _generate_gemini_image(
                    full_prompt,
                    gem_key,
                    base_url=gemini_base_url,
                    timeout_s=max(timeout_s, 35),
                    target_size=target_size,
                )
                prefix = "ai_gm"
            else:
                img_bytes = _generate_openai_image(
                    full_prompt,
                    oai_key,
                    base_url=openai_base_url,
                    timeout_s=max(timeout_s, 40),
                    target_size=target_size,
                )
                prefix = "ai_oa"
            if img_bytes:
                fname = f"{prefix}_{hash12}.jpg"
                dest = save_dir / fname
                _save_fitted_jpeg(img_bytes, dest)
                return {
                    "filename": fname,
                    "path": str(dest),
                    "url": f"/uploads-slide-images/{fname}",
                    "source": p_name,
                    "style": style,
                    "caption": caption,
                }
            provider_errors.append(f"{p_name}: empty image response")
        except Exception as exc:
            provider_errors.append(f"{p_name}: {str(exc)[:180]}")
            continue

    if require_ai_key:
        detail = "; ".join(provider_errors) or "no image returned"
        raise RuntimeError(
            f"AI image generation failed ({detail}). Check your API key, endpoint URL, "
            "or billing quota — or upload an image manually."
        )

    # Tier 2: Free zero-key Pollinations.ai Cloud AI (retry once on 503; clear 402 limit message)
    poll_url = (
        f"https://image.pollinations.ai/prompt/{quote(full_prompt, safe='')}"
        f"?width={TARGET_W}&height={TARGET_H}&nologo=true&seed={seed}"
    )
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            raw_bytes = _fetch_bytes(poll_url, timeout_s=timeout_s)
            fname = f"ai_pl_{hash12}.jpg"
            dest = save_dir / fname
            _save_fitted_jpeg(raw_bytes, dest)
            return {
                "filename": fname,
                "path": str(dest),
                "url": f"/uploads-slide-images/{fname}",
                "source": "pollinations",
                "style": style,
                "caption": caption,
            }
        except HTTPError as exc:
            last_exc = exc
            if exc.code == 402:
                retry_hint = ""
                try:
                    body = json.loads(exc.read().decode("utf-8", errors="replace"))
                    msg = str((body.get("error") or {}).get("message") or "")
                    m = re.search(r"Retry after\s+(\d+\s*s)", msg, flags=re.IGNORECASE)
                    if m:
                        retry_hint = f" (retry after {m.group(1)})"
                except Exception:
                    pass
                raise RuntimeError(
                    f"Free cloud AI limit reached (1 image per 45s){retry_hint}. "
                    "Wait a moment, add a Gemini or ChatGPT API key, or use Photo search / Upload."
                ) from exc
            if exc.code == 503 and attempt == 0:
                time.sleep(1.5)
                continue
            break
        except Exception as exc:
            last_exc = exc
            break

    raise RuntimeError(
        "Could not reach cloud image generator. Check your internet connection "
        "or use Photo search / built-in diagrams / upload an image."
    ) from last_exc


_GENERIC_STOPWORDS = {
    "overview", "motivation", "core", "principles", "how", "works", "visual",
    "walkthrough", "key", "methods", "real", "world", "applications", "measurements",
    "metrics", "worked", "comparison", "limitations", "risks", "best", "practices",
    "future", "scope", "summary", "conclusion", "introduction", "analysis", "focus",
    "area", "slide", "effect", "effects", "topic", "presentation", "part", "section",
    "and", "the", "for", "with", "from", "into", "about", "what", "why",
}
_IRRELEVANT_TITLE_WORDS = ("logo", "wappen", "coat of arms", "flag of", "commons-logo", "wordmark", "pictogram")


def _clean_wiki_title(raw_title: str) -> str:
    txt = re.sub(r"^File:", "", str(raw_title or ""), flags=re.IGNORECASE)
    txt = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", txt)
    txt = txt.replace("_", " ").strip()
    return txt or "Wikimedia image"


def _query_wikimedia_once(q_text: str, limit: int, timeout_s: int) -> list[dict[str, str]]:
    params = urlencode({
        "action": "query",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": q_text,
        "gsrlimit": str(max(limit * 2, 10)),
        "prop": "imageinfo",
        "iiprop": "url|mime|size",
        "iiurlwidth": str(TARGET_W),
        "format": "json",
    })
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    data: dict[str, Any] = {}
    for attempt in range(3):
        try:
            raw = _fetch_bytes(url, timeout_s=timeout_s)
            data = json.loads(raw.decode("utf-8"))
        except HTTPError as exc:
            if exc.code in (429, 503) and attempt < 2:
                time.sleep(0.8)
                continue
            raise
        err = data.get("error") or {}
        if err:
            if err.get("code") == "cirrussearch-too-busy-error" and attempt < 2:
                time.sleep(0.8)
                continue
            raise RuntimeError("Wikimedia Commons search is temporarily busy. Please try again in a moment.")
        break
    pages = (data.get("query") or {}).get("pages") or {}

    results: list[dict[str, str]] = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 999)):
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get("mime") or "").lower()
        thumb_url = str(info.get("thumburl") or "")
        source_url = str(info.get("descriptionurl") or info.get("url") or "")
        if mime not in ALLOWED_WIKI_MIMES or not thumb_url.startswith("https://"):
            continue
        raw_title = str(page.get("title") or "")
        low_title = raw_title.lower()
        q_low = q_text.lower()
        if any(bad in low_title for bad in _IRRELEVANT_TITLE_WORDS) and not any(bad in q_low for bad in _IRRELEVANT_TITLE_WORDS):
            continue
        results.append({
            "title": _clean_wiki_title(raw_title),
            "thumb_url": thumb_url,
            "source_url": source_url,
            "mime": mime,
        })
        if len(results) >= limit:
            break
    return results


def search_wikimedia_images(
    query: str,
    limit: int = 6,
    timeout_s: int = 12,
) -> list[dict[str, str]]:
    """Search Wikimedia Commons for real-world photos and scientific illustrations."""
    clean_q = re.sub(r"\s+", " ", str(query or "")).strip()
    if not clean_q:
        raise ValueError("Enter a search query")
    limit = max(1, min(12, int(limit)))

    try:
        hits = _query_wikimedia_once(clean_q, limit=limit, timeout_s=timeout_s)
        if not hits:
            # Strip generic slide headings instead of falling back to longest random word
            topic_words = [
                w for w in re.findall(r"[A-Za-z0-9]+", clean_q)
                if len(w) >= 4 and w.lower() not in _GENERIC_STOPWORDS
            ]
            if topic_words:
                hits = _query_wikimedia_once(" ".join(topic_words[:3]), limit=limit, timeout_s=timeout_s)
        return hits
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        raise RuntimeError("Could not search Wikimedia Commons right now.") from exc


def _is_allowed_wikimedia_url(url: str) -> bool:
    try:
        parsed = urlparse(str(url or "").strip())
    except ValueError:
        return False
    if parsed.scheme != "https":
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    host = (parsed.hostname or "").lower()
    return host == "upload.wikimedia.org" or host.endswith(".wikimedia.org")


def download_wikimedia_image(
    thumb_url: str,
    title: str,
    save_dir: Path,
    timeout_s: int = 15,
) -> dict[str, str]:
    """Download a validated Wikimedia Commons thumbnail and normalize to 900x560 JPEG."""
    url = str(thumb_url or "").strip()
    if not _is_allowed_wikimedia_url(url):
        raise ValueError("Only Wikimedia Commons image URLs are allowed")

    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    clean_title = _clean_wiki_title(title)[:120]

    try:
        raw_bytes = _fetch_bytes(url, timeout_s=timeout_s)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise RuntimeError("Could not download selected Wikimedia image.") from exc

    hash12 = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
    fname = f"wm_{hash12}.jpg"
    dest = save_dir / fname
    _save_fitted_jpeg(raw_bytes, dest)
    return {
        "filename": fname,
        "path": str(dest),
        "url": f"/uploads-slide-images/{fname}",
        "source": "wikimedia",
        "caption": clean_title,
    }


def fetch_best_wikimedia_image(
    query: str,
    save_dir: Path,
    exclude_urls: Optional[set[str]] = None,
    timeout_s: int = 12,
) -> Optional[dict[str, str]]:
    """Find and download the first unused Wikimedia Commons visual matching query."""
    excluded = exclude_urls if exclude_urls is not None else set()
    try:
        hits = search_wikimedia_images(query, limit=6, timeout_s=timeout_s)
    except Exception:
        return None
    for item in hits:
        thumb = item.get("thumb_url") or ""
        if not thumb or thumb in excluded:
            continue
        try:
            meta = download_wikimedia_image(thumb, item.get("title") or query, save_dir=save_dir, timeout_s=timeout_s)
            excluded.add(thumb)
            meta["thumb_url"] = thumb
            return meta
        except Exception:
            continue
    return None


def save_uploaded_slide_image(file_storage: Any, save_dir: Path) -> dict[str, str]:
    """Validate and save a user-uploaded slide image preserving aspect ratio."""
    orig_name = getattr(file_storage, "filename", "") or ""
    safe_name = secure_filename(orig_name)
    if not safe_name:
        raise ValueError("Select a valid image file")
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTS:
        raise ValueError("Only .png, .jpg, .jpeg, .webp and .gif images are supported")

    raw_bytes = file_storage.read()
    if not raw_bytes:
        raise ValueError("Uploaded image is empty")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("Image exceeds 15 MB limit")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            im.verify()
    except Exception as exc:
        raise ValueError("Uploaded file is not a valid image") from exc

    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    hash10 = hashlib.sha256(raw_bytes).hexdigest()[:10]
    clean_stem = Path(safe_name).stem.replace("_", " ").strip()[:120] or "Uploaded image"

    with Image.open(io.BytesIO(raw_bytes)) as im:
        is_anim_gif = ext == ".gif" and bool(getattr(im, "is_animated", False))
        if is_anim_gif:
            fname = f"up_{hash10}.gif"
            dest = save_dir / fname
            dest.write_bytes(raw_bytes)
        else:
            has_alpha = im.mode in ("RGBA", "LA") or (
                im.mode == "P" and "transparency" in im.info
            )
            work = im.convert("RGBA" if has_alpha else "RGB")
            work.thumbnail((1280, 800), resample=Image.Resampling.LANCZOS)
            if has_alpha:
                fname = f"up_{hash10}.png"
                dest = save_dir / fname
                work.save(str(dest), format="PNG", optimize=True)
            else:
                fname = f"up_{hash10}.jpg"
                dest = save_dir / fname
                work.save(str(dest), format="JPEG", quality=90, optimize=True)

    return {
        "filename": fname,
        "path": str(dest),
        "url": f"/uploads-slide-images/{fname}",
        "source": "upload",
        "caption": clean_stem,
    }

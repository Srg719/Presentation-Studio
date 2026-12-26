"""Local Flask web server for Presentation Studio (http://127.0.0.1:5055)."""

from __future__ import annotations

import json
import queue
import re
import sys
import threading
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, send_file, send_from_directory
from PIL import Image
from werkzeug.utils import secure_filename

IS_FROZEN = getattr(sys, "frozen", False)
if not IS_FROZEN:
    ROOT_DIR = Path(__file__).resolve().parent.parent
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))

from engine import deck_studio as ds  # noqa: E402
from engine import document_studio as doc_studio  # noqa: E402
from engine import icon_studio  # noqa: E402
from engine import image_studio as img_studio  # noqa: E402
from engine import motion_kit as mk  # noqa: E402

APP_DIR = (Path(sys._MEIPASS) / "app") if IS_FROZEN else Path(__file__).resolve().parent
HEX6_RE = re.compile(r"^[0-9A-Fa-f]{6}$")
ALLOWED_LOGO_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

app = Flask(
    __name__,
    template_folder=str(APP_DIR / "templates"),
    static_folder=str(APP_DIR / "static"),
)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB max custom template upload


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    return send_from_directory(
        str(APP_DIR / "static"),
        "studio_icon.ico",
        mimetype="image/vnd.microsoft.icon",
    )


@app.route("/api/templates")
def api_templates():
    return jsonify({
        "templates": ds.list_templates(),
        "color_presets": ds.COLOR_PRESETS,
        "image_styles": img_studio.IMAGE_STYLE_META,
        "fonts": ds.ALLOWED_FONTS,
        "layout_choices": [{"key": k, "name": n} for k, n in ds.LAYOUT_CHOICES],
        "progress_bar_styles": ds.PROGRESS_BAR_STYLES,
        "icon_count": icon_studio.count_icons(),
        "motion_catalog": mk.MOTION_CATALOG,
        "script_levels": ds.SCRIPT_LEVEL_META,
        "vocab_levels": ds.VOCAB_LEVEL_META,
    })


@app.route("/api/upload-template", methods=["POST"])
def api_upload_template():
    if "file" not in request.files:
        return jsonify({"error": "Select a .pptx or .pdf file to upload"}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "Empty filename"}), 400
    safe_name = secure_filename(f.filename)
    if not safe_name:
        return jsonify({"error": "Invalid filename"}), 400
    ext = Path(safe_name).suffix.lower()
    if ext not in (".pptx", ".pdf"):
        return jsonify({"error": "Only .pptx and .pdf templates are supported"}), 400

    ds.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = ds.UPLOADS_DIR / safe_name
    f.save(str(dest))

    try:
        meta = ds.inspect_custom_template(dest)
    except Exception as exc:
        if dest.exists():
            dest.unlink()
        return jsonify({"error": f"Could not read template: {exc}"}), 400

    return jsonify({"template": meta})


@app.route("/api/upload-logo", methods=["POST"])
def api_upload_logo():
    if "file" not in request.files:
        return jsonify({"error": "Select a PNG, JPG or WebP logo file"}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "Empty filename"}), 400
    safe_name = secure_filename(f.filename)
    if not safe_name:
        return jsonify({"error": "Invalid filename"}), 400
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_LOGO_EXTS:
        return jsonify({"error": "Only .png, .jpg, .jpeg and .webp logos are supported"}), 400

    ds.LOGOS_DIR.mkdir(parents=True, exist_ok=True)
    dest = ds.LOGOS_DIR / safe_name
    f.save(str(dest))
    try:
        with Image.open(dest) as im:
            im.verify()
    except Exception:
        if dest.exists():
            dest.unlink()
        return jsonify({"error": "Uploaded file is not a valid image"}), 400

    return jsonify({
        "logo": {
            "filename": safe_name,
            "path": str(dest),
            "url": f"/uploads-logos/{safe_name}",
        }
    })


@app.route("/api/motion-asset/<key>")
def api_motion_asset(key: str):
    if key not in mk.MOTION_CATALOG:
        return jsonify({"error": "Unknown motion asset"}), 404
    bg = (request.args.get("bg") or "F6F1E4").lstrip("#")
    panel = (request.args.get("panel") or "EDE6D4").lstrip("#")
    if not HEX6_RE.match(bg) or not HEX6_RE.match(panel):
        return jsonify({"error": "Colours must be 6-digit hex codes"}), 400

    ink_arg = (request.args.get("ink") or "").lstrip("#") or None
    pri_arg = (request.args.get("primary") or "").lstrip("#") or None
    sec_arg = (request.args.get("secondary") or "").lstrip("#") or None
    for val in (ink_arg, pri_arg, sec_arg):
        if val is not None and not HEX6_RE.match(val):
            return jsonify({"error": "Colours must be 6-digit hex codes"}), 400

    anim_flag = request.args.get("anim", "1")
    animation = anim_flag != "0"

    try:
        asset_path = ds.get_tinted_motion_asset(
            key, bg, panel, animation=animation,
            ink_hex=ink_arg, primary_hex=pri_arg, secondary_hex=sec_arg,
        )
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    mime = "image/gif" if asset_path.suffix.lower() == ".gif" else "image/png"
    return send_file(str(asset_path), mimetype=mime)


@app.route("/api/preview-plan", methods=["POST"])
def api_preview_plan():
    payload = request.get_json(silent=True) or {}
    try:
        plan = ds.build_slide_plan(payload)
        return jsonify({"plan": plan})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/generate", methods=["POST"])
def api_generate():
    payload = request.get_json(silent=True) or {}
    try:
        result = ds.generate_outputs(payload)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/generate-stream", methods=["POST"])
def api_generate_stream():
    """Stream real-time NDJSON progress events while building presentation deliverables."""
    payload = request.get_json(silent=True) or {}
    evt_q: queue.Queue[dict | None] = queue.Queue()

    def _worker() -> None:
        try:
            result = ds.generate_outputs(payload, on_progress=evt_q.put)
            evt_q.put({"type": "result", "data": result})
        except ValueError as exc:
            evt_q.put({"type": "error", "status": 400, "error": str(exc)})
        except Exception as exc:
            evt_q.put({"type": "error", "status": 500, "error": str(exc)})
        finally:
            evt_q.put(None)

    worker = threading.Thread(target=_worker, name="studio-generate-stream", daemon=True)
    worker.start()

    def _stream():
        while True:
            item = evt_q.get()
            if item is None:
                break
            yield json.dumps(item) + "\n"

    return Response(
        _stream(),
        mimetype="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/api/download/<path:filename>")
def api_download(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        return jsonify({"error": "Invalid filename"}), 400
    safe = Path(filename).name
    target = ds.OUTPUT_DIR / safe
    if not target.exists() or not target.is_file():
        return jsonify({"error": "File not found"}), 404
    return send_from_directory(str(ds.OUTPUT_DIR), safe, as_attachment=True)


@app.route("/assets/<path:filename>")
def serve_assets(filename: str):
    if ".." in filename:
        return jsonify({"error": "Invalid path"}), 400
    target = ds.ASSETS_DIR / filename
    if not target.exists() or not target.is_file():
        return jsonify({"error": "Asset not found"}), 404
    return send_from_directory(str(ds.ASSETS_DIR), filename)


@app.route("/uploads-rendered/<path:filename>")
def serve_rendered_uploads(filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        return jsonify({"error": "Invalid path"}), 400
    target = ds.RENDERED_DIR / filename
    if not target.exists() or not target.is_file():
        return jsonify({"error": "Preview not found"}), 404
    return send_from_directory(str(ds.RENDERED_DIR), filename)


@app.route("/api/import-document", methods=["POST"])
def api_import_document():
    if "file" not in request.files:
        return jsonify({"error": "Select a .pdf, .docx, .txt or .md document to import"}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "Empty filename"}), 400
    safe_name = secure_filename(f.filename)
    if not safe_name:
        return jsonify({"error": "Invalid filename"}), 400
    ext = Path(safe_name).suffix.lower()
    if ext not in doc_studio.ALLOWED_DOC_EXTS:
        return jsonify({"error": "Only .pdf, .docx, .txt and .md documents are supported"}), 400

    try:
        slide_count = max(2, min(24, int(request.form.get("slide_count") or 8)))
    except Exception:
        slide_count = 8
    fallback_topic = Path(safe_name).stem.replace("_", " ").replace("-", " ").strip() or "Document Presentation"

    ds.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = ds.UPLOADS_DIR / f"_doc_{safe_name}"
    f.save(str(dest))
    try:
        raw_text, meta = doc_studio.extract_document_text(dest)
        result = doc_studio.chunk_document_to_slides(
            raw_text,
            fallback_topic=fallback_topic,
            slide_count=slide_count,
            meta=meta,
        )
        result["filename"] = safe_name
        return jsonify({"document": result})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Could not import document: {exc}"}), 500
    finally:
        if dest.exists():
            try:
                dest.unlink()
            except OSError:
                pass


@app.route("/api/draft-ai-slides", methods=["POST"])
def api_draft_ai_slides():
    payload = request.get_json(silent=True) or {}
    try:
        result = ds.draft_ai_slides(payload)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502


@app.route("/api/test-ai-connection", methods=["POST"])
def api_test_ai_connection():
    payload = request.get_json(silent=True) or {}
    try:
        result = ds.test_ai_connection(payload)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502


@app.route("/api/search-icons")
def api_search_icons():
    query = (request.args.get("q") or "").strip()
    try:
        limit = max(1, min(48, int(request.args.get("limit") or 24)))
    except Exception:
        limit = 24
    return jsonify({"icons": icon_studio.search_icons(query, limit=limit)})


@app.route("/api/render-icon", methods=["POST"])
def api_render_icon():
    payload = request.get_json(silent=True) or {}
    icon_name = str(payload.get("icon_name") or "").strip()
    label = str(payload.get("label") or "").strip()
    canvas_hex = str(payload.get("canvas") or "#F6F1E4").strip()
    panel_hex = str(payload.get("panel") or "#EDE6D4").strip()
    primary_hex = str(payload.get("primary") or "#2743D8").strip()
    secondary_hex = str(payload.get("secondary") or "#146C38").strip()
    try:
        meta = icon_studio.render_icon_plate(
            icon_name,
            canvas_hex=canvas_hex,
            panel_hex=panel_hex,
            primary_hex=primary_hex,
            secondary_hex=secondary_hex,
            label=label,
            save_dir=ds.SLIDE_IMAGES_DIR,
        )
        return jsonify({"image": meta})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/fill-free-icons", methods=["POST"])
def api_fill_free_icons():
    payload = request.get_json(silent=True) or {}
    try:
        result = ds.fill_deck_icon_visuals(payload)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/generate-image", methods=["POST"])
def api_generate_image():
    payload = request.get_json(silent=True) or {}
    prompt = str(payload.get("prompt") or "").strip()
    style = str(payload.get("style") or "editorial").strip()
    canvas_hex = str(payload.get("canvas") or "#F6F1E4").strip()
    primary_hex = str(payload.get("primary") or "#2743D8").strip()
    # Session-only BYOK keys & optional endpoint URLs — never logged or written to disk
    req_gem_key = str(payload.get("gemini_api_key") or "").strip() or None
    req_oai_key = str(payload.get("openai_api_key") or "").strip() or None
    ai_provider = str(payload.get("ai_provider") or "auto").strip().lower()
    gem_base = str(payload.get("gemini_base_url") or "").strip()
    oai_base = str(payload.get("openai_base_url") or "").strip()
    try:
        meta = img_studio.generate_slide_image(
            prompt,
            style=style,
            canvas_hex=canvas_hex,
            primary_hex=primary_hex,
            gemini_api_key=req_gem_key,
            openai_api_key=req_oai_key,
            ai_provider=ai_provider,
            gemini_base_url=gem_base,
            openai_base_url=oai_base,
            save_dir=ds.SLIDE_IMAGES_DIR,
            require_ai_key=True,
        )
        return jsonify({"image": meta})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502


@app.route("/api/generate-deck-images-stream", methods=["POST"])
def api_generate_deck_images_stream():
    """Stream real-time NDJSON progress events while generating AI images for slides."""
    payload = request.get_json(silent=True) or {}
    evt_q: queue.Queue[dict | None] = queue.Queue()

    def _worker() -> None:
        try:
            result = ds.generate_deck_images(payload, on_progress=evt_q.put)
            evt_q.put({"type": "result", "data": result})
        except ValueError as exc:
            evt_q.put({"type": "error", "status": 400, "error": str(exc)})
        except Exception as exc:
            evt_q.put({"type": "error", "status": 502, "error": str(exc)})
        finally:
            evt_q.put(None)

    worker = threading.Thread(target=_worker, name="studio-images-stream", daemon=True)
    worker.start()

    def _stream():
        while True:
            item = evt_q.get()
            if item is None:
                break
            yield json.dumps(item) + "\n"

    return Response(
        _stream(),
        mimetype="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/api/search-images")
def api_search_images():
    query = (request.args.get("q") or "").strip()
    if not query:
        return jsonify({"error": "Enter a search query"}), 400
    try:
        results = img_studio.search_wikimedia_images(query, limit=6)
        return jsonify({"results": results})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502


@app.route("/api/import-image", methods=["POST"])
def api_import_image():
    payload = request.get_json(silent=True) or {}
    thumb_url = str(payload.get("thumb_url") or "").strip()
    title = str(payload.get("title") or "").strip()
    try:
        meta = img_studio.download_wikimedia_image(
            thumb_url,
            title,
            save_dir=ds.SLIDE_IMAGES_DIR,
        )
        return jsonify({"image": meta})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502


@app.route("/api/upload-slide-image", methods=["POST"])
def api_upload_slide_image():
    if "file" not in request.files:
        return jsonify({"error": "Select an image file to upload"}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "Empty filename"}), 400
    try:
        meta = img_studio.save_uploaded_slide_image(f, save_dir=ds.SLIDE_IMAGES_DIR)
        return jsonify({"image": meta})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Could not save image: {exc}"}), 500


@app.route("/uploads-logos/<path:filename>")
def serve_uploaded_logos(filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        return jsonify({"error": "Invalid path"}), 400
    safe = Path(filename).name
    target = ds.LOGOS_DIR / safe
    if not target.exists() or not target.is_file():
        return jsonify({"error": "Logo not found"}), 404
    return send_from_directory(str(ds.LOGOS_DIR), safe)


@app.route("/uploads-slide-images/<path:filename>")
def serve_uploaded_slide_images(filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        return jsonify({"error": "Invalid path"}), 400
    safe = Path(filename).name
    target = ds.SLIDE_IMAGES_DIR / safe
    if not target.exists() or not target.is_file():
        return jsonify({"error": "Slide image not found"}), 404
    return send_from_directory(str(ds.SLIDE_IMAGES_DIR), safe)


if __name__ == "__main__":
    print("Starting Presentation Studio at http://127.0.0.1:5055")
    app.run(host="127.0.0.1", port=5055, debug=False, threaded=True)

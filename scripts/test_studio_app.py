"""End-to-end automated test suite for Presentation Studio."""

import io
import re
import sys
from pathlib import Path

from unittest import mock
from urllib.error import HTTPError

import pymupdf as fitz
from docx import Document
from PIL import Image
from pptx import Presentation

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.server import app  # noqa: E402
from engine import deck_studio as ds  # noqa: E402
from engine import image_studio as img_studio  # noqa: E402

EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF]",
    flags=re.UNICODE,
)


def main() -> None:
    client = app.test_client()
    created_files: list[Path] = []
    created_logos: list[Path] = []
    created_slide_imgs: list[Path] = []
    created_tinted: list[Path] = []

    try:
        # 1. GET / — verify Presentation Studio branding, zero personal/Uttara strings, zero emojis
        r_idx = client.get("/")
        assert r_idx.status_code == 200, f"GET / failed: {r_idx.status_code}"
        html = r_idx.get_data(as_text=True)
        assert not EMOJI_RE.search(html), "Found emoji in index.html"
        assert "Presentation Studio" in html, "Missing Presentation Studio branding in index.html"
        assert 'id="welcomeLoader"' in html and "Welcome to" in html, "Missing Welcome loading screen in index.html"
        for expected_ai in (
            'id="geminiKeyInput"',
            'id="openaiKeyInput"',
            'id="openaiBaseUrlInput"',
            "aistudio.google.com/apikey",
            "platform.openai.com/api-keys",
        ):
            assert expected_ai in html, f"Missing AI connect element '{expected_ai}' in index.html"
        assert 'id="stageProgressOverlay"' in html and 'id="sidebarProgressBox"' in html, "Missing live progress UI in index.html"
        assert 'class="ui-state-pending"' in html and 'class="ui-spinner"' in html, "Missing button spinner state markup"
        assert "foliodeck" not in html.lower(), "Found leftover FolioDeck string in index.html"
        for forbidden in ("Uttara", "Swargo", "Mohema", "Rafi", "PHY0533101"):
            assert forbidden.lower() not in html.lower(), f"Found personal/old string '{forbidden}' in index.html"

        r_tpl = client.get("/api/templates")
        assert r_tpl.status_code == 200
        tpl_data = r_tpl.get_json()
        assert len(tpl_data["templates"]) == 40, f"Expected 40 templates (6 core + 34 BHT), got {len(tpl_data['templates'])}"
        assert len(tpl_data["color_presets"]) == 10, f"Expected 10 color presets, got {len(tpl_data['color_presets'])}"
        assert len(tpl_data["image_styles"]) == 4, f"Expected 4 image styles, got {len(tpl_data['image_styles'])}"
        assert len(tpl_data["fonts"]) == 8, f"Expected 8 allowed fonts, got {len(tpl_data['fonts'])}"
        assert len(tpl_data["layout_choices"]) == 8, f"Expected 8 layout choices, got {len(tpl_data['layout_choices'])}"
        assert len(tpl_data["progress_bar_styles"]) == 6, f"Expected 6 progress bar styles, got {len(tpl_data['progress_bar_styles'])}"
        tpl_keys = {t["key"] for t in tpl_data["templates"]}
        for expected_key in (
            "colophon", "bento_obsidian", "carbon_executive",
            "studio_spotlight", "swiss_vermilion", "ink_noir",
        ):
            assert expected_key in tpl_keys, f"Missing layout template {expected_key}"
        print("[OK] Presentation Studio branding, zero-personal/emoji check, 6 layouts & 10 color presets passed")

        # 2. Dynamic palette GIF re-tinting check (Oxford slate light + Bento dark)
        r_tint = client.get("/api/motion-asset/bci_eeg?bg=F8F9FB&panel=ECEFF4&anim=1")
        assert r_tint.status_code == 200, f"motion-asset failed: {r_tint.status_code}"
        assert r_tint.mimetype == "image/gif"
        tint_bytes = r_tint.data
        r_tint.close()
        with Image.open(io.BytesIO(tint_bytes)) as im:
            assert getattr(im, "n_frames", 1) > 1, "Expected multi-frame tinted GIF"
            corner = im.convert("RGB").getpixel((4, 4))
            assert corner == (248, 249, 251), f"Expected corner (248, 249, 251), got {corner}"
        tinted_cache = ds.TINTED_DIR / "bci_eeg_F8F9FB_ECEFF4.gif"
        if tinted_cache.exists():
            created_tinted.append(tinted_cache)

        # Dark-canvas re-tinting (Bento dark #0D0F13)
        r_dark = client.get("/api/motion-asset/bci_eeg?bg=0D0F13&panel=171A21&ink=F3F5F8&primary=A3E635&secondary=38BDF8&anim=1")
        assert r_dark.status_code == 200 and r_dark.mimetype == "image/gif"
        dark_bytes = r_dark.data
        r_dark.close()
        with Image.open(io.BytesIO(dark_bytes)) as dim:
            assert getattr(dim, "n_frames", 1) > 1
            d_rgb = dim.convert("RGB")
            d_corner = d_rgb.getpixel((4, 4))
            assert d_corner == (13, 15, 19), f"Expected dark corner (13, 15, 19), got {d_corner}"
            # Verify bright readable text/label pixels exist on dark background
            small_rgb = d_rgb.resize((180, 112))
            px_iter = small_rgb.get_flattened_data() if hasattr(small_rgb, "get_flattened_data") else small_rgb.getdata()
            bright_px = sum(1 for (r, g, b) in px_iter if max(r, g, b) > 190)
            assert bright_px > 50, f"Expected legible bright pixels on dark GIF, got {bright_px}"
        dark_cache = ds.TINTED_DIR / "bci_eeg_0D0F13_171A21_F3F5F8_A3E635_38BDF8.gif"
        if dark_cache.exists():
            created_tinted.append(dark_cache)

        # Invalid hex param rejected
        r_bad_hex = client.get("/api/motion-asset/bci_eeg?bg=NOTHEX&panel=ECEFF4&anim=1")
        assert r_bad_hex.status_code == 400
        r_bad_hex.close()
        print("[OK] Dynamic palette GIF re-tinting verified (corner RGB exact match, multi-frame)")

        # 3. Custom logo upload + traversal protection
        logo_img = Image.new("RGBA", (180, 60), (15, 76, 129, 255))
        logo_buf = io.BytesIO()
        logo_img.save(logo_buf, format="PNG")
        logo_buf.seek(0)
        up_logo = client.post("/api/upload-logo", data={"file": (logo_buf, "_test_logo.png")})
        assert up_logo.status_code == 200, up_logo.get_data(as_text=True)
        logo_meta = up_logo.get_json()["logo"]
        assert logo_meta["url"].startswith("/uploads-logos/")
        logo_path = Path(logo_meta["path"])
        assert logo_path.exists()
        created_logos.append(logo_path)

        r_logo_get = client.get(logo_meta["url"])
        assert r_logo_get.status_code == 200
        r_logo_get.close()

        r_logo_bad = client.get("/uploads-logos/..%2Fserver.py")
        assert r_logo_bad.status_code in (400, 404)
        r_logo_bad.close()
        print("[OK] Custom logo upload, fetch, and traversal guard passed")

        # 4. Member sorting checks
        sample = [
            {"name": "Zara", "id": "2026190"},
            {"name": "Amina", "id": "2026110"},
            {"name": "Hasib", "id": "2026145"},
        ]
        assert [m["id"] for m in ds.sort_members(sample, "id_asc")] == ["2026110", "2026145", "2026190"]
        assert [m["id"] for m in ds.sort_members(sample, "id_desc")] == ["2026190", "2026145", "2026110"]
        assert [m["name"] for m in ds.sort_members(sample, "name_asc")] == ["Amina", "Hasib", "Zara"]
        assert [m["name"] for m in ds.sort_members(sample, "name_desc")] == ["Zara", "Hasib", "Amina"]
        assert [m["name"] for m in ds.sort_members(sample, "manual")] == ["Zara", "Amina", "Hasib"]
        print("[OK] All 5 member sorting modes passed")

        # 5. Generate PPTX + PDF + DOCX with Animation ON, custom logo, and slide_overrides
        override_title = "Custom Edited Signal Overview"
        override_bullet = "Edited bullet line verified end to end"
        override_spoken = "This spoken line came from slide overrides."
        payload_on = {
            "university": "Northbridge University",
            "course_code": "CS-301",
            "course_title": "Machine Learning Systems",
            "faculty_name": "Dr. Elena Vance",
            "faculty_designation": "Associate Professor",
            "group_name": "Team Horizon",
            "section": "Section A",
            "members": sample,
            "member_sort": "id_asc",
            "topic": "Brain-Computer Interface EEG Pipeline",
            "subtitle": "From signal filtering to intent classification",
            "slide_count": 6,
            "script_mode": "generate",
            "script_level": "university",
            "vocab_level": "academic_uk",
            "animation": True,
            "template_key": "oxford_slate",
            "custom_logo": logo_meta,
            "slide_overrides": {
                "1": {
                    "title": override_title,
                    "bullets": [override_bullet, "Second edited point"],
                    "spoken": override_spoken,
                    "motion_key": "cyber_radar",
                }
            },
            "outputs": ["pptx", "pdf", "docx"],
            "output_prefix": "_test_studio_on",
        }
        res_on = client.post("/api/generate", json=payload_on)
        assert res_on.status_code == 200, f"Generate ON failed: {res_on.get_data(as_text=True)}"
        data_on = res_on.get_json()
        assert len(data_on["files"]) == 3
        assert data_on["qa"]["exit_code"] == 0, f"QA failed:\n{data_on['qa']['report']}"

        for f in data_on["files"]:
            fp = ds.OUTPUT_DIR / f["filename"]
            assert fp.exists() and fp.stat().st_size > 1000
            created_files.append(fp)

        by_fmt_on = {f["format"]: ds.OUTPUT_DIR / f["filename"] for f in data_on["files"]}
        with fitz.open(str(by_fmt_on["pdf"])) as pdf_doc:
            assert len(pdf_doc) == 9, f"Expected 9 PDF pages, got {len(pdf_doc)}"

        wd = Document(str(by_fmt_on["docx"]))
        full_wd = "\n".join([p.text for p in wd.paragraphs] + [c.text for t in wd.tables for r in t.rows for c in r.cells])
        assert "Dr. Elena Vance" in full_wd and "Amina" in full_wd and "2026110" in full_wd
        assert override_title in full_wd and override_spoken in full_wd

        pptx_on = Presentation(str(by_fmt_on["pptx"]))
        gif_count_on = sum(
            1 for sl in pptx_on.slides for sh in sl.shapes if sh.shape_type == 13 and sh.image.ext == "gif"
        )
        assert gif_count_on > 0, "Expected embedded GIFs when animation=True"
        pptx_txt = " ".join(sh.text_frame.text for sl in pptx_on.slides for sh in sl.shapes if sh.has_text_frame)
        assert override_title in pptx_txt and override_bullet in pptx_txt
        # Verify logo embedded on Cover (slide 0) & Credits (slide 1)
        cover_pics = [sh for sh in pptx_on.slides[0].shapes if sh.shape_type == 13]
        assert any(sh.image.ext == "png" for sh in cover_pics), "Expected custom logo PNG on Cover slide"
        credits_pics = [sh for sh in pptx_on.slides[1].shapes if sh.shape_type == 13]
        assert any(sh.image.ext == "png" for sh in credits_pics), "Expected custom logo PNG on Credits slide"
        print(f"[OK] Animation ON + Oxford slate + custom logo + slide_overrides passed (QA exit=0, {gif_count_on} GIFs)")

        # 6. Animation OFF + Own Script (school / simple) on nordic_frost
        payload_off = {
            "university": "Oakridge High School",
            "course_code": "SCI-104",
            "course_title": "General Science",
            "faculty_name": "Ms. Brooks",
            "faculty_designation": "Teacher",
            "group_name": "Group B",
            "section": "Grade 10",
            "members": [{"name": "Maya Lin", "id": "1004"}],
            "member_sort": "manual",
            "topic": "Supply and Demand Basics",
            "slide_count": 4,
            "script_mode": "own",
            "own_script": (
                "Slide 1: What is demand\nCustom demand line one.\n\n---\n\n"
                "Slide 2: What is supply\nCustom supply line two.\n\n---\n\n"
                "Slide 3: Equilibrium\nWhere supply meets demand.\n\n---\n\n"
                "Slide 4: Summary\nPrices balance both sides."
            ),
            "script_level": "school",
            "vocab_level": "simple",
            "animation": False,
            "template_key": "nordic_frost",
            "outputs": ["pptx", "docx"],
            "output_prefix": "_test_studio_off",
        }
        res_off = client.post("/api/generate", json=payload_off)
        assert res_off.status_code == 200
        data_off = res_off.get_json()
        assert data_off["qa"]["exit_code"] == 0
        for f in data_off["files"]:
            created_files.append(ds.OUTPUT_DIR / f["filename"])

        by_fmt_off = {f["format"]: ds.OUTPUT_DIR / f["filename"] for f in data_off["files"]}
        pptx_off = Presentation(str(by_fmt_off["pptx"]))
        gif_count_off = sum(
            1 for sl in pptx_off.slides for sh in sl.shapes if sh.shape_type == 13 and sh.image.ext == "gif"
        )
        assert gif_count_off == 0, f"Expected 0 GIFs when animation=False, got {gif_count_off}"
        all_off_txt = " ".join(sh.text_frame.text for sl in pptx_off.slides for sh in sl.shapes if sh.has_text_frame)
        assert "Custom demand line one" in all_off_txt and "Custom supply line two" in all_off_txt
        print("[OK] Animation OFF + own script on nordic_frost passed (0 GIFs, custom text preserved)")

        # 6b. All 6 distinct layout archetypes + custom color_overrides end-to-end QA check
        custom_colors = {
            "canvas": "#141022",
            "panel": "#201A33",
            "ink": "#F4F0FF",
            "primary": "#FF6B6B",
            "secondary": "#38BDF8",
            "muted": "#B4A9CC",
            "hairline": "#382E54",
        }
        for tpl_key in ("colophon", "bento_obsidian", "carbon_executive", "studio_spotlight", "swiss_vermilion", "ink_noir"):
            res_l = client.post("/api/generate", json={
                **payload_off,
                "animation": True,
                "template_key": tpl_key,
                "color_overrides": custom_colors if tpl_key in ("colophon", "bento_obsidian") else {},
                "outputs": ["pptx", "pdf"],
                "output_prefix": f"_test_layout_{tpl_key}",
            })
            assert res_l.status_code == 200, f"Layout {tpl_key} failed: {res_l.get_data(as_text=True)}"
            d_l = res_l.get_json()
            assert d_l["qa"]["exit_code"] == 0, f"QA failed for {tpl_key}:\n{d_l['qa']['report']}"
            if tpl_key == "colophon":
                p_custom = Presentation(str(ds.OUTPUT_DIR / d_l["files"][0]["filename"]))
                assert str(p_custom.slides[0].background.fill.fore_color.rgb) == "141022", "Custom canvas color did not apply!"
            created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_l["files"])
        print("[OK] All 6 layout templates + custom color_overrides passed QA exit=0")

        # 7. Custom PPTX & PDF template upload + generation
        showcase_path = ds.OUTPUT_DIR / "Motion_Materials_Showcase.pptx"
        with open(showcase_path, "rb") as f:
            up_pptx = client.post("/api/upload-template", data={"file": (io.BytesIO(f.read()), "custom_test.pptx")})
        assert up_pptx.status_code == 200, up_pptx.get_data(as_text=True)
        pptx_tpl_meta = up_pptx.get_json()["template"]
        assert pptx_tpl_meta["kind"] == "pptx"

        res_cp = client.post("/api/generate", json={
            **payload_off, "template_key": "custom", "custom_template": pptx_tpl_meta,
            "outputs": ["pptx"], "output_prefix": "_test_custom_pptx",
        })
        assert res_cp.status_code == 200
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in res_cp.get_json()["files"])

        with open(by_fmt_on["pdf"], "rb") as f:
            up_pdf = client.post("/api/upload-template", data={"file": (io.BytesIO(f.read()), "custom_test.pdf")})
        assert up_pdf.status_code == 200, up_pdf.get_data(as_text=True)
        pdf_tpl_meta = up_pdf.get_json()["template"]
        assert pdf_tpl_meta["kind"] == "pdf" and pdf_tpl_meta["cover_bg"]

        res_cpdf = client.post("/api/generate", json={
            **payload_off, "template_key": "custom", "custom_template": pdf_tpl_meta,
            "outputs": ["pptx"], "output_prefix": "_test_custom_pdf",
        })
        assert res_cpdf.status_code == 200
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in res_cpdf.get_json()["files"])
        print("[OK] Custom .pptx and .pdf template uploads & exports passed")

        # 8. Download endpoint + traversal protection
        dl_ok = client.get(f"/api/download/{by_fmt_on['pptx'].name}")
        assert dl_ok.status_code == 200
        dl_ok.close()
        dl_bad = client.get("/api/download/..%2Fserver.py")
        assert dl_bad.status_code in (400, 404)
        dl_bad.close()
        print("[OK] Download route and traversal guard passed")

        # 9. Zero-GPU Hybrid Image Studio tests
        # 9a. Upload per-slide image + serve + traversal guard + reject invalid file
        si_img = Image.new("RGB", (1024, 600), (39, 67, 216))
        si_buf = io.BytesIO()
        si_img.save(si_buf, format="PNG")
        si_buf.seek(0)
        up_si = client.post("/api/upload-slide-image", data={"file": (si_buf, "_test_slide_visual.png")})
        assert up_si.status_code == 200, up_si.get_data(as_text=True)
        si_meta = up_si.get_json()["image"]
        assert si_meta["url"].startswith("/uploads-slide-images/")
        si_path = Path(si_meta["path"])
        assert si_path.exists()
        created_slide_imgs.append(si_path)

        r_si_get = client.get(si_meta["url"])
        assert r_si_get.status_code == 200
        r_si_get.close()
        r_si_bad = client.get("/uploads-slide-images/..%2Fserver.py")
        assert r_si_bad.status_code in (400, 404)
        r_si_bad.close()

        bad_up = client.post("/api/upload-slide-image", data={"file": (io.BytesIO(b"not an image"), "bad.png")})
        assert bad_up.status_code == 400

        # 9b. SSRF allowlist guard on /api/import-image
        for bad_url in (
            "https://example.com/pic.png",
            "http://127.0.0.1:5055/secret.png",
            "http://upload.wikimedia.org/insecure.png",
            "https://user:pass@upload.wikimedia.org/x.png",
            "file:///etc/passwd",
        ):
            r_ssrf = client.post("/api/import-image", json={"thumb_url": bad_url, "title": "Bad"})
            assert r_ssrf.status_code == 400, f"SSRF guard did not block {bad_url}: {r_ssrf.status_code}"

        # 9c. Cloud AI generation requires connected key (400 when missing; 200 with mocked Gemini/OpenAI)
        fake_buf = io.BytesIO()
        Image.new("RGB", (640, 400), (20, 108, 56)).save(fake_buf, format="JPEG")
        fake_jpg_bytes = fake_buf.getvalue()
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            r_no_img_key = client.post("/api/generate-image", json={
                "prompt": "Neural EEG wave signals over dark glass",
                "style": "scientific",
            })
        assert r_no_img_key.status_code == 400, f"Expected 400 without AI key, got {r_no_img_key.status_code}"
        assert "Connect a Gemini or ChatGPT API key" in (r_no_img_key.get_json() or {}).get("error", "")

        # Direct internal fallback test (require_ai_key=False) verifies 900x560 JPEG fitting
        with mock.patch.object(img_studio, "_fetch_bytes", return_value=fake_jpg_bytes):
            ai_meta = img_studio.generate_slide_image(
                "Neural EEG wave signals over dark glass",
                style="scientific",
                canvas_hex="#111214",
                primary_hex="#2743D8",
                gemini_api_key="invalid-test-key-triggers-fallback",
                save_dir=ds.SLIDE_IMAGES_DIR,
                require_ai_key=False,
            )
        assert ai_meta["source"] == "pollinations"
        ai_path = Path(ai_meta["path"])
        assert ai_path.exists()
        created_slide_imgs.append(ai_path)
        with Image.open(ai_path) as check_im:
            assert check_im.size == (900, 560), f"Expected (900, 560), got {check_im.size}"

        # With require_ai_key=True, provider failure must raise RuntimeError (never fall back to Pollinations)
        with (
            mock.patch.object(img_studio, "_generate_gemini_image", side_effect=RuntimeError("bad key")),
            mock.patch.object(img_studio, "_fetch_bytes") as m_poll_block,
        ):
            r_strict_fail = client.post("/api/generate-image", json={
                "prompt": "Neural EEG wave signals",
                "gemini_api_key": "bad-key",
            })
        assert r_strict_fail.status_code == 502
        assert m_poll_block.call_count == 0, "Strict AI image generation fell back to Pollinations!"

        # 9d. Export PPTX + PDF with custom slide image embedded + QA exit=0
        res_img_deck = client.post("/api/generate", json={
            **payload_off,
            "animation": True,
            "template_key": "bento_obsidian",
            "slide_overrides": {
                "1": {
                    "title": "Visual Slide With AI Image",
                    "bullets": ["Point one", "Point two"],
                    "custom_image": ai_meta,
                }
            },
            "outputs": ["pptx", "pdf"],
            "output_prefix": "_test_custom_img_deck",
        })
        assert res_img_deck.status_code == 200, res_img_deck.get_data(as_text=True)
        d_img = res_img_deck.get_json()
        assert d_img["qa"]["exit_code"] == 0, f"QA failed:\n{d_img['qa']['report']}"
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_img["files"])
        pptx_img = Presentation(str(ds.OUTPUT_DIR / d_img["files"][0]["filename"]))
        jpg_count = sum(
            1 for sl in pptx_img.slides for sh in sl.shapes if sh.shape_type == 13 and sh.image.ext in ("jpg", "jpeg")
        )
        assert jpg_count >= 1, "Expected embedded JPEG custom image in PPTX"

        # 9e. Pollinations 402 FREE_LIMIT message clarity (internal require_ai_key=False path)
        err_body = b'{"status":402,"error":{"code":"FREE_LIMIT","message":"Free limit reached. Retry after 29s."}}'
        http_402 = HTTPError("https://image.pollinations.ai/prompt/x", 402, "Payment Required", {}, io.BytesIO(err_body))
        try:
            with mock.patch.object(img_studio, "_fetch_bytes", side_effect=http_402):
                img_studio.generate_slide_image(
                    "Test limit",
                    style="editorial",
                    save_dir=ds.SLIDE_IMAGES_DIR,
                    require_ai_key=False,
                )
            assert False, "Expected RuntimeError for Pollinations 402"
        except RuntimeError as exc_402:
            assert "Free cloud AI limit reached" in str(exc_402)

        # 9f. Wikimedia cirrussearch-too-busy-error retries once and succeeds
        busy_payload = b'{"error":{"code":"cirrussearch-too-busy-error","info":"busy"}}'
        ok_wiki_payload = (
            b'{"query":{"pages":{"1":{"index":0,"title":"File:Solar_array.jpg",'
            b'"imageinfo":[{"mime":"image/jpeg","thumburl":"https://upload.wikimedia.org/solar.jpg"}]}}}}'
        )
        with mock.patch.object(img_studio, "_fetch_bytes", side_effect=[busy_payload, ok_wiki_payload]):
            with mock.patch.object(img_studio.time, "sleep"):
                hits_retry = img_studio.search_wikimedia_images("solar panel", limit=3)
        assert len(hits_retry) == 1 and hits_retry[0]["title"] == "Solar array"

        # 9g. Zero-key auto_generate_images=True does NOT silently pull random web photos or Pollinations
        from engine import wiki_research as wk_res

        with (
            mock.patch.dict("os.environ", {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False),
            mock.patch.object(img_studio, "generate_slide_image") as m_poll,
            mock.patch.object(img_studio, "fetch_best_wikimedia_image") as m_wiki_rand,
            mock.patch.object(wk_res, "fetch_verified_article_images") as m_wiki_art,
        ):
            res_hyb = client.post("/api/generate", json={
                **payload_off,
                "animation": True,
                "auto_generate_images": True,
                "image_style": "editorial",
                "template_key": "colophon",
                "outputs": ["pptx"],
                "output_prefix": "_test_img_hybrid",
            })
        assert res_hyb.status_code == 200, res_hyb.get_data(as_text=True)
        d_hyb = res_hyb.get_json()
        assert d_hyb["qa"]["exit_code"] == 0
        assert m_poll.call_count == 0, "Zero-key auto_generate_images must NOT call Pollinations!"
        assert m_wiki_rand.call_count == 0, "Zero-key auto_generate_images must NOT fetch random Wikimedia photos!"
        assert m_wiki_art.call_count == 0, "Zero-key auto_generate_images must NOT fetch silent article images!"
        assert d_hyb["image_generation"]["ai_count"] == 0
        assert d_hyb["image_generation"]["wiki_count"] == 0
        assert d_hyb["image_generation"]["fallback"] == 4
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_hyb["files"])

        # 9h. auto_generate_images=True keeps built-in diagrams when no key is set -> QA exit=0
        res_fb = client.post("/api/generate", json={
            **payload_off,
            "animation": True,
            "auto_generate_images": True,
            "image_style": "editorial",
            "template_key": "colophon",
            "outputs": ["pptx"],
            "output_prefix": "_test_img_fallback",
        })
        assert res_fb.status_code == 200, res_fb.get_data(as_text=True)
        d_fb = res_fb.get_json()
        assert d_fb["qa"]["exit_code"] == 0
        assert d_fb["image_generation"]["requested"] == 4
        assert d_fb["image_generation"]["generated"] == 0
        assert d_fb["image_generation"]["fallback"] == 4
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_fb["files"])

        # 9i. Live Wikimedia Commons search smoke test (tolerates transient busy/offline)
        try:
            r_wiki = client.get("/api/search-images?q=solar%20panel")
            if r_wiki.status_code == 200:
                w_hits = r_wiki.get_json().get("results") or []
                assert len(w_hits) >= 1, "Expected Wikimedia results for solar panel"
                assert w_hits[0]["thumb_url"].startswith("https://")
                print(f"[OK] Image Studio + live Wikimedia search ({len(w_hits)} hits) passed")
            else:
                print(f"[WARN] Live Wikimedia search returned HTTP {r_wiki.status_code}")
        except Exception as exc:
            print(f"[WARN] Live Wikimedia search skipped: {exc}")

        # 9j. ChatGPT / OpenAI image generation + gpt-image-1 -> dall-e-3 fallback + Gemini REST fallback
        import base64 as _b64

        b64_jpg = _b64.b64encode(fake_jpg_bytes).decode("ascii")
        oai_ok_resp = {"data": [{"b64_json": b64_jpg}]}
        with mock.patch.object(img_studio, "_post_json", return_value=oai_ok_resp):
            r_oai = client.post("/api/generate-image", json={
                "prompt": "Minimalist solar grid illustration",
                "style": "editorial",
                "ai_provider": "openai",
                "openai_api_key": "sk-test-demo",
            })
        assert r_oai.status_code == 200, r_oai.get_data(as_text=True)
        oai_meta = r_oai.get_json()["image"]
        assert oai_meta["source"] == "openai"
        created_slide_imgs.append(Path(oai_meta["path"]))
        with Image.open(oai_meta["path"]) as oim:
            assert oim.size == (900, 560)

        # gpt-image-1 returns 400 -> automatic dall-e-3 fallback
        http_400_model = HTTPError("https://api.openai.com/v1/images/generations", 400, "Bad Request", {}, io.BytesIO(b"{}"))
        with mock.patch.object(img_studio, "_post_json", side_effect=[http_400_model, oai_ok_resp]) as m_post:
            raw_fb = img_studio._generate_openai_image("test prompt", "sk-test-demo")
        assert raw_fb and m_post.call_count == 2

        # Gemini zero-dep REST fallback (used in standalone .exe / custom Gemini endpoint URL)
        gem_rest_resp = {"output_image": {"data": b64_jpg}}
        with mock.patch.object(img_studio, "_post_json", return_value=gem_rest_resp):
            r_gem_rest = client.post("/api/generate-image", json={
                "prompt": "Neural cortex diagram",
                "style": "scientific",
                "ai_provider": "gemini",
                "gemini_api_key": "AIza-test",
                "gemini_base_url": "https://generativelanguage.googleapis.com",
            })
        assert r_gem_rest.status_code == 200, r_gem_rest.get_data(as_text=True)
        gem_meta = r_gem_rest.get_json()["image"]
        assert gem_meta["source"] == "gemini"
        created_slide_imgs.append(Path(gem_meta["path"]))

        # SSRF guard on custom AI endpoint URLs
        for bad_base in (
            "http://api.openai.com/v1",
            "https://127.0.0.1/v1",
            "https://localhost/v1",
            "https://169.254.169.254/v1",
            "https://user:pass@api.openai.com/v1",
        ):
            r_bad_base = client.post("/api/generate-image", json={
                "prompt": "x",
                "openai_api_key": "sk-test",
                "openai_base_url": bad_base,
            })
            assert r_bad_base.status_code == 400, f"SSRF guard did not block AI base URL {bad_base}: {r_bad_base.status_code}"

        # Whole-deck parallel BYOK generation with OpenAI key
        with mock.patch.object(img_studio, "generate_slide_image", return_value=oai_meta):
            res_oai_deck = client.post("/api/generate", json={
                **payload_off,
                "animation": True,
                "auto_generate_images": True,
                "ai_provider": "openai",
                "openai_api_key": "sk-test-demo",
                "template_key": "colophon",
                "outputs": ["pptx"],
                "output_prefix": "_test_openai_deck",
            })
        assert res_oai_deck.status_code == 200, res_oai_deck.get_data(as_text=True)
        d_oai_deck = res_oai_deck.get_json()
        assert d_oai_deck["qa"]["exit_code"] == 0
        assert d_oai_deck["image_generation"]["ai_count"] == 4
        assert d_oai_deck["image_generation"]["wiki_count"] == 0
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_oai_deck["files"])
        print("[OK] Gemini REST + ChatGPT/OpenAI images, dall-e-3 fallback, SSRF URL guard & parallel deck gen passed")

        print("[OK] Zero-GPU Image Studio (upload, SSRF guard, AI fallback, PPTX/PDF embed, offline fallback) passed")

        # 10. Real-time NDJSON progress streaming (/api/generate-stream)
        import json as _json

        r_stream = client.post("/api/generate-stream", json={
            **payload_off,
            "animation": True,
            "template_key": "colophon",
            "outputs": ["pptx", "pdf", "docx"],
            "output_prefix": "_test_stream_deck",
        })
        assert r_stream.status_code == 200
        assert "application/x-ndjson" in (r_stream.mimetype or "")
        events = [_json.loads(line) for line in r_stream.get_data(as_text=True).splitlines() if line.strip()]
        r_stream.close()
        prog_evts = [e for e in events if e.get("type") == "progress"]
        res_evts = [e for e in events if e.get("type") == "result"]
        assert len(prog_evts) >= 5, f"Expected >=5 progress events, got {len(prog_evts)}"
        assert len(res_evts) == 1, f"Expected 1 final result event, got {len(res_evts)}"
        pcts = [e["pct"] for e in prog_evts]
        assert pcts == sorted(pcts) and pcts[-1] == 100, f"Progress pcts not monotonic to 100: {pcts}"
        stages_seen = {e["stage"] for e in prog_evts}
        for need_stage in ("plan", "pptx", "pdf", "docx", "done"):
            assert need_stage in stages_seen, f"Missing stage '{need_stage}' in {stages_seen}"
        stream_data = res_evts[0]["data"]
        assert stream_data["qa"]["exit_code"] == 0
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in stream_data["files"])

        # Stream error handling on invalid custom AI endpoint URL (SSRF guard)
        r_serr = client.post("/api/generate-stream", json={
            **payload_off,
            "openai_base_url": "http://127.0.0.1/v1",
            "outputs": ["pptx"],
        })
        err_evts = [_json.loads(line) for line in r_serr.get_data(as_text=True).splitlines() if line.strip()]
        r_serr.close()
        assert any(e.get("type") == "error" and e.get("status") == 400 for e in err_evts), f"Expected 400 stream error, got {err_evts}"
        print(f"[OK] Real-time NDJSON /api/generate-stream ({len(prog_evts)} milestones, 4%->100%, QA exit=0) passed")

        # 11. Complete Studio Customization Suite end-to-end (PPTX + PDF + DOCX)
        res_cust = client.post("/api/generate", json={
            **payload_off,
            "members": sample,
            "member_sort": "id_asc",
            "slide_count": 4,
            "animation": True,
            "template_key": "colophon",
            "title_font": "Times New Roman",
            "body_font": "Calibri",
            "title_size_pt": 36,
            "body_size_pt": 21,
            "include_credits": False,
            "include_references": True,
            "references_text": "Smith (2025). Neural Signal Processing. MIT Press.\nJones (2024). EEG Filtering. IEEE.",
            "include_qa": True,
            "include_finale": True,
            "finale_title": "Questions Welcome",
            "finale_subtitle": "Thank you for listening",
            "embed_speaker_notes": True,
            "progress_bar_style": "none",
            "morph_duration_ms": 1600,
            "show_presenter_pill": False,
            "show_visual_caption": False,
            "show_slide_numbers": True,
            "custom_footer_text": "Custom Rubric Footer",
            "total_minutes": 12,
            "qa_question_count": 5,
            "include_uk_pronunciation": True,
            "slide_overrides": {
                "1": {"title": "Focused Text Opening", "bullets": ["Key insight one", "Key insight two"], "layout_override": "text_focus", "presenter_override": "Zara"},
                "2": {"title": "Bento Override Slide", "bullets": ["Metric A", "Metric B"], "layout_override": "bento"},
            },
            "outputs": ["pptx", "pdf", "docx"],
            "output_prefix": "_test_custom_suite",
        })
        assert res_cust.status_code == 200, res_cust.get_data(as_text=True)
        d_cust = res_cust.get_json()
        assert d_cust["qa"]["exit_code"] == 0, f"Customization suite QA failed:\n{d_cust['qa']['report']}"
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_cust["files"])

        by_cust = {f["format"]: ds.OUTPUT_DIR / f["filename"] for f in d_cust["files"]}
        # 1 Cover + 4 Content + 1 References + 1 Q&A + 1 Finale = 8 slides (Credits excluded!)
        prs_cust = Presentation(str(by_cust["pptx"]))
        assert len(prs_cust.slides) == 8, f"Expected 8 PPTX slides, got {len(prs_cust.slides)}"
        with fitz.open(str(by_cust["pdf"])) as pdf_c:
            assert len(pdf_c) == 8, f"Expected 8 PDF pages, got {len(pdf_c)}"

        cust_txt = " ".join(sh.text_frame.text for sl in prs_cust.slides for sh in sl.shapes if sh.has_text_frame)
        assert "Questions Welcome" in cust_txt
        assert "Custom Rubric Footer" in cust_txt
        assert "References & Academic Sources" in cust_txt
        assert "Smith (2025)" in cust_txt
        assert "Key Questions & Viva Defense" in cust_txt
        fonts_seen = {
            r.font.name
            for sl in prs_cust.slides
            for sh in sl.shapes if sh.has_text_frame
            for p in sh.text_frame.paragraphs
            for r in p.runs if r.font.name
        }
        assert "Times New Roman" in fonts_seen and "Calibri" in fonts_seen, f"Missing custom fonts in PPTX: {fonts_seen}"
        notes_nonempty = sum(1 for sl in prs_cust.slides if sl.has_notes_slide and sl.notes_slide.notes_text_frame.text.strip())
        assert notes_nonempty >= 6, f"Expected embedded speaker notes, got {notes_nonempty}"
        assert d_cust["plan"]["slides"][0]["presenter_name"] == "Zara", "Per-slide presenter override failed"

        wd_c = Document(str(by_cust["docx"]))
        wd_c_txt = "\n".join([p.text for p in wd_c.paragraphs] + [c.text for t in wd_c.tables for r in t.rows for c in r.cells])
        assert "12 min" in wd_c_txt, "Missing total duration time budget in Word guide"
        assert "British English" in wd_c_txt, "Missing British English delivery notes in Word guide"
        assert "5." in wd_c_txt, "Expected 5 Q&A prompts in Word guide"
        print("[OK] Complete Customization Suite (fonts, sizes, structure, chrome, speaker notes, UK tips, 8 slides, QA exit=0) passed")

        # 12. Regression tests for audit bug fixes
        # 12a. sort_members id_desc keeps blank IDs last
        mixed_members = [
            {"name": "Zoe", "id": ""},
            {"name": "Amy", "id": "2026101"},
            {"name": "Ben", "id": "2026199"},
            {"name": "Dan", "id": ""},
        ]
        desc_res = ds.sort_members(mixed_members, "id_desc")
        assert [m["name"] for m in desc_res] == ["Ben", "Amy", "Dan", "Zoe"], f"Bad id_desc order: {desc_res}"

        # 12b. preview_only=True never triggers AI script APIs
        with (
            mock.patch.object(ds, "_try_gemini_slides") as m_gem,
            mock.patch.object(ds, "_try_openai_slides") as m_oai,
        ):
            ds.build_slide_plan({
                **payload_off,
                "preview_only": True,
                "gemini_api_key": "fake-gem-key",
                "openai_api_key": "fake-oai-key",
            })
        assert m_gem.call_count == 0 and m_oai.call_count == 0, "preview_only=True called AI script generator!"

        # 12c. presenter_override updates assignments + Word Time Budget shows multi-slide total
        zara_asg = [a for a in d_cust["plan"]["assignments"] if a["name"] == "Zara"][0]
        assert 1 in zara_asg["slides"] and len(zara_asg["slides"]) >= 2, f"Expected Zara >=2 slides, got {zara_asg}"
        # 12 min / 4 content slides = 180s/slide -> >=2 slides = >=6m 00s
        assert "~6m 00s" in wd_c_txt or "~9m 00s" in wd_c_txt, f"Expected multi-slide Time Budget in Word guide, got: {wd_c_txt[:600]}"

        # 12d. show_slide_numbers=False omits '01 /' on Cover slide
        res_nonum = client.post("/api/generate", json={
            **payload_off,
            "template_key": "swiss_vermilion",
            "show_slide_numbers": False,
            "outputs": ["pptx"],
            "output_prefix": "_test_nonum",
        })
        assert res_nonum.status_code == 200
        d_nonum = res_nonum.get_json()
        assert d_nonum["qa"]["exit_code"] == 0
        nonum_fp = ds.OUTPUT_DIR / d_nonum["files"][0]["filename"]
        created_files.append(nonum_fp)
        prs_nonum = Presentation(str(nonum_fp))
        cover_txt = " ".join(sh.text_frame.text for sh in prs_nonum.slides[0].shapes if sh.has_text_frame)
        assert "01 /" not in cover_txt, f"Expected no '01 /' on Cover when show_slide_numbers=False, got: {cover_txt}"

        # 12e. Corrupt .pptx upload returns 400 and cleans up broken file
        corrupt_name = "_test_corrupt_upload.pptx"
        r_corrupt = client.post("/api/upload-template", data={"file": (io.BytesIO(b"not a zip at all"), corrupt_name)})
        assert r_corrupt.status_code == 400, f"Expected 400 for corrupt PPTX, got {r_corrupt.status_code}"
        assert not (ds.UPLOADS_DIR / corrupt_name).exists(), "Corrupt uploaded PPTX was not deleted!"

        # 12f. Zero single-slide '!!' orphan warnings on bento_obsidian and single-slide layout override
        res_bento = client.post("/api/generate", json={
            **payload_off,
            "template_key": "bento_obsidian",
            "slide_count": 4,
            "outputs": ["pptx"],
            "output_prefix": "_test_bento_orphans",
        })
        assert res_bento.status_code == 200
        d_bento = res_bento.get_json()
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_bento["files"])
        assert d_bento["qa"]["exit_code"] == 0
        assert "Single-slide '!!' shapes" not in d_bento["qa"]["report"], f"Unexpected orphan warning:\n{d_bento['qa']['report']}"

        assert "Single-slide '!!' shapes" not in d_cust["qa"]["report"], f"Unexpected orphan warning in single-slide bento override:\n{d_cust['qa']['report']}"
        print("[OK] All 6 regression checks (id_desc, preview_only, multi-slide Time Budget, show_slide_numbers, corrupt cleanup, 0 Morph orphans) passed")

        # 13. Presenton-inspired features (Document import, Vector icons, Draft with AI, Aspect matcher)
        # 13a. Offline icon search & synonym ranking (>=1500 Phosphor Bold SVGs)
        from engine import icon_studio as ic_studio

        assert ic_studio.count_icons() >= 1500, f"Expected >=1500 icons, got {ic_studio.count_icons()}"
        r_ic_s = client.get("/api/search-icons?q=eeg&limit=12")
        assert r_ic_s.status_code == 200
        ic_hits = r_ic_s.get_json()["icons"]
        assert ic_hits and any(h["name"] == "brain" for h in ic_hits), f"Expected 'brain' synonym hit for 'eeg', got {ic_hits[:5]}"

        # Render palette-matched 900x560 icon plate & embed in PPTX+PDF
        r_ic_r = client.post("/api/render-icon", json={
            "icon_name": "brain",
            "label": "Neural Signal Core",
            "canvas": "#0D0F13",
            "panel": "#171A21",
            "primary": "#A3E635",
            "secondary": "#38BDF8",
        })
        assert r_ic_r.status_code == 200, r_ic_r.get_data(as_text=True)
        ic_meta = r_ic_r.get_json()["image"]
        assert ic_meta["source"] == "icon"
        created_slide_imgs.append(Path(ic_meta["path"]))
        with Image.open(ic_meta["path"]) as ic_im:
            assert ic_im.size == (900, 560)

        res_ic_deck = client.post("/api/generate", json={
            **payload_off,
            "template_key": "bento_obsidian",
            "slide_overrides": {"1": {"title": "Neural Icon Plate", "bullets": ["Point A", "Point B"], "custom_image": ic_meta}},
            "outputs": ["pptx", "pdf"],
            "output_prefix": "_test_icon_deck",
        })
        assert res_ic_deck.status_code == 200
        d_ic = res_ic_deck.get_json()
        assert d_ic["qa"]["exit_code"] == 0
        created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_ic["files"])

        # 13b. Document-to-slides import (TXT, DOCX, PDF + invalid cleanup)
        md_txt = b"# Neural Filtering\nBandpass filters remove drift.\n\n## Feature Extraction\nPower spectral density isolates alpha and beta bands.\n\n## Classification\nCompact models classify signals accurately."
        r_doc_txt = client.post("/api/import-document", data={"file": (io.BytesIO(md_txt), "notes.md"), "slide_count": "3"})
        assert r_doc_txt.status_code == 200, r_doc_txt.get_data(as_text=True)
        d_txt = r_doc_txt.get_json()["document"]
        assert d_txt["slide_count"] == 3 and "Neural Filtering" in d_txt["own_script"]
        assert not (ds.UPLOADS_DIR / "_doc_notes.md").exists(), "Temp doc file was not cleaned up!"

        docx_buf = io.BytesIO()
        tmp_wd = Document()
        tmp_wd.add_heading("Introduction to Security", level=1)
        tmp_wd.add_paragraph("Layered defence reduces blast radius across enterprise networks.")
        tmp_wd.add_heading("Threat Detection", level=2)
        tmp_wd.add_paragraph("Automated telemetry flags anomalous authentication attempts quickly.")
        tmp_wd.save(docx_buf)
        docx_buf.seek(0)
        r_doc_wx = client.post("/api/import-document", data={"file": (docx_buf, "security.docx"), "slide_count": "2"})
        assert r_doc_wx.status_code == 200, r_doc_wx.get_data(as_text=True)
        assert "Threat Detection" in r_doc_wx.get_json()["document"]["own_script"]

        pdf_doc_tmp = fitz.open()
        pg = pdf_doc_tmp.new_page()
        pg.insert_text((72, 72), "1. Solar Microgrids\n\nSolar panels supply daytime energy.\n\n2. Battery Storage\n\nLithium batteries smooth evening demand.")
        pdf_bytes = pdf_doc_tmp.tobytes()
        pdf_doc_tmp.close()
        r_doc_pdf = client.post("/api/import-document", data={"file": (io.BytesIO(pdf_bytes), "solar.pdf"), "slide_count": "2"})
        assert r_doc_pdf.status_code == 200, r_doc_pdf.get_data(as_text=True)
        assert "Solar" in r_doc_pdf.get_json()["document"]["own_script"]

        r_doc_bad = client.post("/api/import-document", data={"file": (io.BytesIO(b"hello"), "bad.exe")})
        assert r_doc_bad.status_code == 400

        # 13c. Draft with AI strictly requires Gemini/ChatGPT key (400 when missing) + passes brief fields
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            r_no_key = client.post("/api/draft-ai-slides", json={"topic": "Smoking effect", "slide_count": 2})
        assert r_no_key.status_code == 400, f"Expected 400 without AI key, got {r_no_key.status_code}"
        assert "Connect your Gemini or ChatGPT API key" in (r_no_key.get_json() or {}).get("error", "")

        captured_prompts: list[str] = []
        fake_oai_json = {
            "choices": [{
                "message": {
                    "content": '[{"title":"Signal Noise","section":"Problem","bullets":["Drift corrupts raw readings"],"spoken":"Raw EEG signals carry drift and muscle noise."},{"title":"Bandpass Filtering","section":"Method","bullets":["Isolate 8-30 Hz bands"],"spoken":"A clean bandpass filter keeps alpha and beta waves."}]'
                }
            }]
        }
        def _cap_post(url, payload, headers, timeout_s=45):
            captured_prompts.append(payload["messages"][0]["content"])
            return fake_oai_json
        with mock.patch.object(img_studio, "_post_json", side_effect=_cap_post):
            r_draft = client.post("/api/draft-ai-slides", json={
                "topic": "EEG Filtering",
                "slide_count": 2,
                "script_key_points": "Alpha waves, notch filter, real-time latency",
                "script_tone": "technical",
                "script_extra_instructions": "Cite clinical sampling rates",
                "ai_provider": "openai",
                "openai_api_key": "sk-test-draft",
                "openai_base_url": "https://openrouter.ai/api/v1",
            })
        assert r_draft.status_code == 200, r_draft.get_data(as_text=True)
        dr = r_draft.get_json()
        assert dr["provider"] == "openai" and len(dr["slides"]) == 2
        assert captured_prompts and "Never refer to 'this presentation'" in captured_prompts[0]
        assert "Alpha waves, notch filter" in captured_prompts[0]
        assert "Cite clinical sampling rates" in captured_prompts[0]
        assert "precise technical terminology" in captured_prompts[0]

        # 13d. Log-ratio aspect matcher
        assert img_studio._gemini_aspect_ratio((900, 560)) == "3:2"   # 1.607 is closer to 3:2 (1.50) than 16:9 (1.78)
        assert img_studio._gemini_aspect_ratio((1600, 900)) == "16:9"
        assert img_studio._gemini_aspect_ratio((600, 600)) == "1:1"
        assert img_studio._openai_image_size((900, 560)) == "1536x1024"
        assert img_studio._openai_image_size((600, 600)) == "1024x1024"
        assert img_studio._openai_image_size((500, 800)) == "1024x1536"
        print(f"[OK] Presenton integration ({ic_studio.count_icons()} icons, PDF/DOCX/MD import, Draft w/ AI, voice rules, aspect matcher) passed")

        # 14. All 34 beautiful-html-templates integrated & verified
        from engine import beautiful_templates as _bht_mod

        assert len(_bht_mod.BEAUTIFUL_TEMPLATE_SPECS) == 34
        bht_keys = [sp["key"] for sp in _bht_mod.BEAUTIFUL_TEMPLATE_SPECS]
        api_keys = {t["key"] for t in tpl_data["templates"]}
        missing_bht = [k for k in bht_keys if k not in api_keys]
        assert not missing_bht, f"Missing BHT templates in /api/templates: {missing_bht}"
        for k in bht_keys:
            pl = ds.build_slide_plan({**payload_off, "template_key": k})
            assert pl["template"]["key"] == k, f"Template {k} did not resolve cleanly"
        for sample_k in ("bht_8_bit_orbit", "bht_vellum", "bht_biennale_yellow", "bht_block_frame"):
            res_b = client.post("/api/generate", json={
                **payload_off,
                "animation": True,
                "template_key": sample_k,
                "outputs": ["pptx", "pdf"],
                "output_prefix": f"_test_{sample_k}",
            })
            assert res_b.status_code == 200, f"{sample_k} failed: {res_b.get_data(as_text=True)}"
            d_b = res_b.get_json()
            assert d_b["qa"]["exit_code"] == 0, f"QA failed for {sample_k}:\n{d_b['qa']['report']}"
            assert "Single-slide '!!' shapes" not in d_b["qa"]["report"], f"Orphan warning for {sample_k}:\n{d_b['qa']['report']}"
            created_files.extend(ds.OUTPUT_DIR / f["filename"] for f in d_b["files"])
        print("[OK] All 34 beautiful-html-templates registered, planned & 4 diverse exports passed QA=0 orphans=0")

        # 15. Wikipedia research ranking, stopword-free Wikimedia search & zero-filler Smoking effect check
        assert wk_res._is_bad_title("List of smoking bans in the United States")
        assert wk_res._is_bad_title("Smoking (disambiguation)")
        assert wk_res._score_article_title("Health effects of smoking tobacco", "Smoking effect", "How smoke harms") > wk_res._score_article_title("Smoking ban", "Smoking effect", "How smoke harms")
        sample_extract = (
            "Smoking tobacco harms nearly every organ in the human body and causes preventable disease worldwide.\n"
            "== Mortality ==\nTobacco use leads to more than eight million deaths annually according to global estimates.\n"
            "== Cancer ==\nCarcinogenic compounds in cigarette smoke damage DNA and elevate lung cancer risk sharply.\n"
            "== References ==\nShould be skipped completely.\n"
        )
        parsed_secs = wk_res._parse_wiki_sections(sample_extract)
        assert [s["title"] for s in parsed_secs] == ["Overview", "Mortality", "Cancer"], f"Bad sections: {parsed_secs}"
        assert wk_res._filter_article_image_titles([
            {"title": "File:Smoking_and_Atherosclerosis.jpg"},
            {"title": "File:Commons-logo.svg"},
            {"title": "File:University_logo.png"},
        ]) == ["File:Smoking_and_Atherosclerosis.jpg"]

        # Verify search_wikimedia_images NEVER retries generic word 'walkthrough' or 'principles'
        queries_seen: list[str] = []
        def _rec_wiki(q, limit=6, timeout_s=12):
            queries_seen.append(q)
            return []
        with mock.patch.object(img_studio, "_query_wikimedia_once", side_effect=_rec_wiki):
            img_studio.search_wikimedia_images("Visual walkthrough Smoking effect", limit=3)
        assert queries_seen[0] == "Visual walkthrough Smoking effect"
        assert all("walkthrough" not in q.lower() for q in queries_seen[1:]), f"Generic stopword retry leaked: {queries_seen}"

        # Offline fallback script has zero cheesy template filler
        off_sl = ds._build_generated_slides("Smoking effect", 4, "university", "academic_uk", ds.assign_slides_to_members([{"name": "Alex", "id": "1"}], 4))
        off_blob = " ".join(" ".join(s["bullets"]) for s in off_sl)
        for bad_phrase in ("Keep the steps clear", "Check the diagram on the right", "everyday problem solving"):
            assert bad_phrase not in off_blob, f"Found stale filler phrase: {bad_phrase}"

        # Live end-to-end zero-key "Smoking effect" verification (skips cleanly if offline)
        try:
            with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
                live_wk = wk_res.fetch_wikipedia_research("Smoking effect", "How smoke harms", 6, "university", "academic_uk", [{"name": "Alex", "id": "101", "start": 1, "end": 6}])
            if live_wk:
                assert "list of" not in live_wk["article_title"].lower()
                blob = " ".join(s["title"] + " " + " ".join(s["bullets"]) for s in live_wk["slides"]).lower()
                assert any(w in blob for w in ("tobacco", "cancer", "lung", "health", "nicotine", "disease", "smok")), f"Unexpected content: {blob[:300]}"
                print(f"[OK] Wikipedia research live check matched '{live_wk['article_title']}' ({len(live_wk['slides'])} real slides, {len(live_wk['image_titles'])} filtered images)")
            else:
                print("[WARN] Live Wikipedia check skipped (offline or unavailable)")
        except Exception as exc:
            print(f"[WARN] Live Wikipedia check skipped: {exc}")

        print("[OK] Wikipedia engine, stopword-free Wikimedia search & zero-filler fallback checks passed")

        # 16. Review-first batch AI deck image stream (/api/generate-deck-images-stream)
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            r_di_nokey = client.post("/api/generate-deck-images-stream", json={**payload_off, "slide_count": 3})
        nokey_evts = [_json.loads(line) for line in r_di_nokey.get_data(as_text=True).splitlines() if line.strip()]
        r_di_nokey.close()
        assert any(e.get("type") == "error" and e.get("status") == 400 for e in nokey_evts), f"Expected 400 stream error, got {nokey_evts}"

        with mock.patch.object(img_studio, "generate_slide_image", return_value=gem_meta) as m_gen_one:
            r_di_ok = client.post("/api/generate-deck-images-stream", json={
                **payload_off,
                "slide_count": 3,
                "gemini_api_key": "AIza-test-batch",
            })
            di_evts = [_json.loads(line) for line in r_di_ok.get_data(as_text=True).splitlines() if line.strip()]
            r_di_ok.close()
        di_prog = [e for e in di_evts if e.get("type") == "progress"]
        di_res = [e for e in di_evts if e.get("type") == "result"]
        assert len(di_res) == 1, f"Expected 1 result event, got {di_evts}"
        di_pcts = [e["pct"] for e in di_prog]
        assert di_pcts == sorted(di_pcts) and di_pcts[-1] == 100, f"Non-monotonic image stream pcts: {di_pcts}"
        di_data = di_res[0]["data"]
        assert di_data["generated"] == 3 and di_data["requested"] == 3 and not di_data["failed"], f"Unexpected di_data: {di_data}"
        assert m_gen_one.call_count == 3
        assert all(c.kwargs.get("require_ai_key") is True for c in m_gen_one.call_args_list)

        # Final export preserves user-reviewed script + generated images exactly
        reviewed_ov = {
            k: {
                "title": f"Reviewed Slide {k}",
                "bullets": [f"Verified fact {k}A", f"Verified fact {k}B"],
                "spoken": f"Natural reviewed spoken script for slide {k}.",
                "custom_image": v,
            }
            for k, v in di_data["images"].items()
        }
        r_rev_exp = client.post("/api/generate", json={
            **payload_off,
            "slide_count": 3,
            "slide_overrides": reviewed_ov,
            "outputs": ["pptx"],
            "output_prefix": "_test_reviewed_export",
        })
        assert r_rev_exp.status_code == 200, r_rev_exp.get_data(as_text=True)
        d_rev = r_rev_exp.get_json()
        assert d_rev["qa"]["exit_code"] == 0, f"QA failed:\n{d_rev['qa']['report']}"
        assert "Single-slide '!!' shapes" not in d_rev["qa"]["report"]
        rev_fp = ds.OUTPUT_DIR / d_rev["files"][0]["filename"]
        created_files.append(rev_fp)
        rev_prs = Presentation(str(rev_fp))
        rev_txt = " ".join(sh.text_frame.text for sl in rev_prs.slides for sh in sl.shapes if sh.has_text_frame)
        assert "Reviewed Slide 1" in rev_txt and "Verified fact 3B" in rev_txt
        print("[OK] Review-first /api/generate-deck-images-stream (400 gate, monotonic stream, reviewed export QA=0) passed")

        # 17. Resilient AI JSON parser, key-prefix auto-routing, exact HTTP error propagation & /api/test-ai-connection
        asg2 = ds.assign_slides_to_members([{"name": "Alex", "id": "1"}], 3)
        wrapped_prose = (
            "Here are your slides!\n```json\n"
            '{"slides":[{"title":"Lung Recovery","section":"Timeline","bullets":[{"text":"Oxygen levels rise fast"},"Cilia clear mucus"],"spoken":"Within hours, carbon monoxide clears."},'
            '{"title":"Heart Risk Drops","section":"Long term","bullets":["Lower blood pressure"],"spoken":"Cardiovascular risk drops steadily."}]}'
            "\n```\nHope this helps!"
        )
        parsed_w = ds._normalize_ai_slides_json(wrapped_prose, "Quitting Smoking", 3, asg2)
        assert parsed_w and len(parsed_w) == 2 and parsed_w[0]["title"] == "Lung Recovery"
        assert parsed_w[0]["bullets"] == ["Oxygen levels rise fast", "Cilia clear mucus"]

        u_or, m_or, l_or = ds._resolve_openai_compat_target("sk-or-v1-test123", "")
        assert "openrouter.ai" in u_or and l_or == "OpenRouter" and m_or
        u_gq, m_gq, l_gq = ds._resolve_openai_compat_target("gsk_test123", "")
        assert "groq.com" in u_gq and l_gq == "Groq" and m_gq

        # Exact 429 insufficient_quota error surfaces clearly instead of generic text
        quota_body = b'{"error":{"message":"You exceeded your current quota, please check your plan and billing details.","code":"insufficient_quota"}}'
        http_quota = HTTPError("https://api.openai.com/v1/chat/completions", 429, "Too Many Requests", {}, io.BytesIO(quota_body))
        with mock.patch.object(img_studio, "_post_json", side_effect=http_quota):
            r_quota = client.post("/api/draft-ai-slides", json={
                "topic": "Smoking effect",
                "slide_count": 3,
                "ai_provider": "openai",
                "openai_api_key": "sk-test-empty-credits",
            })
        assert r_quota.status_code == 502
        q_err = (r_quota.get_json() or {}).get("error", "")
        assert "No API credits" in q_err and "ChatGPT Free/Plus" in q_err, f"Unexpected quota error: {q_err}"

        # Exact 401 invalid_api_key error surfaces clearly
        auth_body = b'{"error":{"message":"Incorrect API key provided.","code":"invalid_api_key"}}'
        http_401 = HTTPError("https://api.openai.com/v1/chat/completions", 401, "Unauthorized", {}, io.BytesIO(auth_body))
        with mock.patch.object(img_studio, "_post_json", side_effect=http_401):
            r_401 = client.post("/api/draft-ai-slides", json={
                "topic": "Smoking effect",
                "slide_count": 3,
                "openai_api_key": "sk-bad-key",
            })
        assert r_401.status_code == 502
        assert "Invalid API key" in (r_401.get_json() or {}).get("error", "")

        # Gemini key pasted into ChatGPT/OpenAI field auto-rescues to Gemini
        gem_ok_text = {"output_text": '[{"title":"Nicotine Withdrawal","section":"Short term","bullets":["Cravings peak early"],"spoken":"Withdrawal symptoms fade after several weeks."}]'}
        with mock.patch.object(img_studio, "_post_json", return_value=gem_ok_text):
            r_rescue = client.post("/api/draft-ai-slides", json={
                "topic": "Quitting smoking",
                "slide_count": 2,
                "ai_provider": "openai",
                "openai_api_key": "AIzaSyTestMisplacedKey",
            })
        assert r_rescue.status_code == 200, r_rescue.get_data(as_text=True)
        assert r_rescue.get_json()["provider"] == "gemini"

        # /api/test-ai-connection route checks (400 missing, 200 ok, 502 quota)
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            r_tc_no = client.post("/api/test-ai-connection", json={})
        assert r_tc_no.status_code == 400
        with mock.patch.object(img_studio, "_post_json", return_value={"choices": [{"message": {"content": "OK"}}]}):
            r_tc_ok = client.post("/api/test-ai-connection", json={"openai_api_key": "gsk_test123"})
        assert r_tc_ok.status_code == 200 and "Groq" in r_tc_ok.get_json()["message"]
        http_quota2 = HTTPError("https://api.openai.com/v1/chat/completions", 429, "Too Many Requests", {}, io.BytesIO(quota_body))
        with mock.patch.object(img_studio, "_post_json", side_effect=http_quota2):
            r_tc_q = client.post("/api/test-ai-connection", json={"openai_api_key": "sk-test-empty"})
        assert r_tc_q.status_code == 502 and "No API credits" in (r_tc_q.get_json() or {}).get("error", "")
        print("[OK] Resilient JSON parser, key auto-routing, exact HTTP diagnostics & /api/test-ai-connection passed")

        # 18. Gemini Free Tier image diagnostic & 1-click offline /api/fill-free-icons
        ft_body = b'{"error":{"code":429,"status":"RESOURCE_EXHAUSTED","message":"Quota exceeded for metric: limit: 0, model: gemini-nano-banana-2.1 (not available on the free tier)."}}'
        ft_err = HTTPError("https://generativelanguage.googleapis.com/v1beta/interactions", 429, "Too Many Requests", {}, io.BytesIO(ft_body))
        ft_msg = img_studio.format_http_error(ft_err, "Gemini (gemini-nano-banana-2.1)")
        assert "Free Tier" in ft_msg and "Paid Tier billing" in ft_msg and "Fill free vector icon visuals" in ft_msg, f"Unexpected free tier msg: {ft_msg}"

        r_fill = client.post("/api/fill-free-icons", json={
            **payload_off,
            "slide_count": 4,
            "template_key": "colophon",
        })
        assert r_fill.status_code == 200, r_fill.get_data(as_text=True)
        d_fill = r_fill.get_json()
        assert d_fill["generated"] == 4 and len(d_fill["images"]) == 4
        for _, f_meta in d_fill["images"].items():
            assert f_meta["source"] == "icon"
            fp = Path(f_meta["path"])
            assert fp.exists()
            created_slide_imgs.append(fp)
            with Image.open(fp) as fim:
                assert fim.size == (900, 560)
        print("[OK] Gemini Free Tier image guidance & 1-click offline /api/fill-free-icons (4x 900x560 plates) passed")

        # 19. No unrelated CS/ML/Economics diagrams on non-matching topics + clean icon plate fallback
        assert ds.pick_motion_key("Smoking effect", 1) == ""
        assert ds.pick_motion_key("Nicotine Withdrawal and Receptor Realignment", 1) == ""
        assert ds.pick_motion_key("Quitting Smoking", 0) == ""
        assert ds.pick_motion_key("Applied Neural Signal Processing", 0) == "bci_eeg"
        assert ds.pick_motion_key("Cybersecurity Threat Radar", 0) == "cyber_radar"
        assert ds.pick_motion_key("Macroeconomics Inflation Policy", 0) == "econ_supply_demand"

        assert ic_studio.search_icons("Nicotine Withdrawal Receptor", limit=5), "Expected icon matches for nicotine withdrawal"
        assert ic_studio.search_icons("Smoking effect lung", limit=5), "Expected icon matches for smoking lung"
        assert ic_studio.search_icons("Prevention policy", limit=5), "Expected icon matches for prevention policy"

        r_smoke_prev = client.post("/api/preview-plan", json={
            **payload_off,
            "topic": "Nicotine Withdrawal and Receptor Realignment",
            "slide_count": 4,
            "template_key": "colophon",
        })
        assert r_smoke_prev.status_code == 200, r_smoke_prev.get_data(as_text=True)
        smoke_plan = r_smoke_prev.get_json()["plan"]
        assert all(sl.get("motion_key", "") == "" for sl in smoke_plan["slides"]), (
            f"Unexpected motion keys on nicotine deck: {[s.get('motion_key') for s in smoke_plan['slides']]}"
        )

        # Ensure clearing motion_key via slide_overrides persists through build_slide_plan
        r_clear_mk = client.post("/api/preview-plan", json={
            **payload_off,
            "topic": "Applied Neural Signal Processing",
            "slide_count": 2,
            "slide_overrides": {"1": {"motion_key": ""}},
        })
        assert r_clear_mk.status_code == 200
        assert r_clear_mk.get_json()["plan"]["slides"][0]["motion_key"] == ""

        # Export Quitting Smoking deck (PPTX + PDF + DOCX) with NO custom images and verify clean icon fallback + QA=0
        r_smoke_gen = client.post("/api/generate", json={
            **payload_off,
            "topic": "Quitting Smoking",
            "subtitle": "Nicotine withdrawal, lung recovery, and cessation support",
            "slide_count": 4,
            "template_key": "colophon",
            "animation": True,
            "outputs": ["pptx", "pdf", "docx"],
            "output_prefix": "_test_v106_smoking",
        })
        assert r_smoke_gen.status_code == 200, r_smoke_gen.get_data(as_text=True)
        smoke_gen = r_smoke_gen.get_json()
        assert smoke_gen["qa"]["exit_code"] == 0, f"QA failed:\n{smoke_gen['qa']['report']}"
        assert "Single-slide '!!' shapes" not in smoke_gen["qa"]["report"], f"Unexpected orphan warning:\n{smoke_gen['qa']['report']}"
        for out_f in smoke_gen.get("files", []):
            fp = ds.OUTPUT_DIR / out_f["filename"]
            assert fp.exists() and fp.stat().st_size > 1000
            created_files.append(fp)
            if fp.suffix.lower() == ".pptx":
                import zipfile
                with zipfile.ZipFile(fp, "r") as zf:
                    media = [n for n in zf.namelist() if n.startswith("ppt/media/")]
                    assert any(n.endswith((".jpg", ".jpeg", ".png")) for n in media), "Expected icon plate images in PPTX"
            if fp.suffix.lower() == ".docx":
                d_smoke = Document(str(fp))
                joined_txt = "\n".join(p.text for p in d_smoke.paragraphs)
                assert "Point to  visual" not in joined_txt, "Empty motion_key leaked into DOCX cue"
                assert "kpi bars" not in joined_txt.lower() and "neural network" not in joined_txt.lower()
        print("[OK] Topic-aware diagram matching, expanded icon synonyms & smoking-deck icon fallback (QA=0) passed")

        print("\nALL PRESENTATION STUDIO TESTS PASSED.")
    finally:
        for fp in created_files:
            if fp.exists():
                fp.unlink()
        for lp in created_logos:
            if lp.exists():
                lp.unlink()
        for sp in created_slide_imgs:
            if sp.exists():
                sp.unlink()
        for tp in created_tinted:
            if tp.exists():
                tp.unlink()
        for up in (
            ds.UPLOADS_DIR / "custom_test.pptx",
            ds.UPLOADS_DIR / "custom_test.pdf",
            ds.RENDERED_DIR / "custom_test_cover.png",
            ds.RENDERED_DIR / "custom_test_content.png",
        ):
            if up.exists():
                up.unlink()


if __name__ == "__main__":
    main()

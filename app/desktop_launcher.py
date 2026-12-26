"""Standalone native Windows desktop app entry point for Presentation Studio."""

from __future__ import annotations

import argparse
import math
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path


def _configure_windowed_stdio() -> None:
    """Redirect None stdio streams created by PyInstaller --windowed mode."""
    base_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
    log_dir = base_dir / "studio_data"
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            sys.stderr = open(log_dir / "app.log", "a", encoding="utf-8", buffering=1)
        except OSError:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")


_configure_windowed_stdio()

if not getattr(sys, "frozen", False):
    ROOT_DIR = Path(__file__).resolve().parent.parent
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))

from werkzeug.serving import make_server  # noqa: E402

from app.server import APP_DIR, app  # noqa: E402
from engine import deck_studio as ds  # noqa: E402


def _find_open_port(preferred: int = 5055) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_for_server(port: int, timeout_s: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.4):
                return True
        except OSError:
            time.sleep(0.1)
    return False


class DesktopBridge:
    """JS bridge exposed as window.pywebview.api inside the native desktop window."""

    def __init__(self) -> None:
        self._window = None

    def set_window(self, window) -> None:
        self._window = window

    def _safe_output_path(self, filename: str) -> Path | None:
        raw = str(filename or "")
        if not raw or "/" in raw or "\\" in raw or ".." in raw:
            return None
        safe = Path(raw).name
        target = (ds.OUTPUT_DIR / safe).resolve()
        try:
            target.relative_to(ds.OUTPUT_DIR.resolve())
        except ValueError:
            return None
        return target if (target.exists() and target.is_file()) else None

    def open_output_folder(self) -> dict[str, bool]:
        ds.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(ds.OUTPUT_DIR))
        return {"opened": True}

    def open_file(self, filename: str) -> dict[str, bool]:
        target = self._safe_output_path(filename)
        if not target:
            return {"opened": False}
        os.startfile(str(target))
        return {"opened": True}

    def save_file(self, filename: str) -> dict[str, str | bool]:
        import webview

        target = self._safe_output_path(filename)
        if not target or self._window is None:
            return {"saved": False}

        save_kind = getattr(webview.FileDialog, "SAVE", getattr(webview, "SAVE_DIALOG", 30))
        result = self._window.create_file_dialog(
            save_kind,
            directory=str(Path.home() / "Desktop"),
            save_filename=target.name,
        )
        if not result:
            return {"saved": False}
        dest_raw = result[0] if isinstance(result, (list, tuple)) else result
        if not dest_raw:
            return {"saved": False}
        dest = Path(str(dest_raw))
        if dest.resolve() != target.resolve():
            shutil.copy2(str(target), str(dest))
        return {"saved": True, "path": str(dest)}


def _attach_native_welcome_splash(window) -> None:
    """Attach a lightweight GDI+ welcome overlay while WebView2 boots off disk.

    Eliminates the blank #111214 window during cold startup on low-end/HDD PCs.
    Any unexpected platform quirk degrades silently without blocking launch.
    """
    splash_state: dict[str, object] = {"panel": None, "timer": None, "form": None, "phase": 0.0, "ticks": 0, "dismissed": False, "disposables": []}

    def _rounded_rect_path(GraphicsPath, RectangleF, rect, radius: float):
        d = radius * 2.0
        path = GraphicsPath()
        path.AddArc(rect.X, rect.Y, d, d, 180, 90)
        path.AddArc(rect.Right - d, rect.Y, d, d, 270, 90)
        path.AddArc(rect.Right - d, rect.Bottom - d, d, d, 0, 90)
        path.AddArc(rect.X, rect.Bottom - d, d, d, 90, 90)
        path.CloseFigure()
        return path

    def _dismiss_on_ui() -> None:
        if splash_state["dismissed"]:
            return
        splash_state["dismissed"] = True
        timer = splash_state.get("timer")
        panel = splash_state.get("panel")
        form = splash_state.get("form")
        try:
            if timer is not None:
                timer.Stop()
                timer.Dispose()
        except Exception:
            pass
        try:
            if form is not None and panel is not None:
                form.Controls.Remove(panel)
            if panel is not None:
                panel.Dispose()
        except Exception:
            pass
        try:
            if form is not None and getattr(form, "webview", None) is not None:
                form.webview.Focus()
        except Exception:
            pass
        for obj in list(splash_state.get("disposables") or []):  # type: ignore[arg-type]
            try:
                obj.Dispose()
            except Exception:
                pass
        splash_state["disposables"] = []
        splash_state["timer"] = None
        splash_state["panel"] = None

    def _on_before_show() -> None:
        try:
            import clr

            clr.AddReference("System.Drawing")
            clr.AddReference("System.Windows.Forms")
            import System.Windows.Forms as WinForms
            from System.Drawing import Color, Font, FontStyle, Pen, RectangleF, SolidBrush, StringAlignment, StringFormat
            from System.Drawing.Drawing2D import GraphicsPath, LinearGradientBrush, LinearGradientMode, SmoothingMode
            from System.Drawing.Text import TextRenderingHint
            from System.Reflection import BindingFlags
            from webview.platforms.winforms import BrowserView

            form = getattr(window, "native", None) or BrowserView.instances.get(window.uid)
            if form is None:
                return

            panel = WinForms.Panel()
            panel.Dock = WinForms.DockStyle.Fill
            panel.BackColor = Color.FromArgb(255, 17, 18, 20)

            db_prop = panel.GetType().GetProperty("DoubleBuffered", BindingFlags.Instance | BindingFlags.NonPublic)
            if db_prop is not None:
                db_prop.SetValue(panel, True, None)

            font_kicker = Font("Segoe UI", 10.0, FontStyle.Regular)
            font_title = Font("Segoe UI", 20.0, FontStyle.Bold)
            font_status = Font("Segoe UI", 9.5, FontStyle.Regular)
            str_fmt = StringFormat()
            str_fmt.Alignment = StringAlignment.Center
            str_fmt.LineAlignment = StringAlignment.Center
            splash_state["disposables"] = [font_kicker, font_title, font_status, str_fmt]

            col_tile_bg = Color.FromArgb(255, 26, 28, 32)
            col_tile_border = Color.FromArgb(255, 43, 46, 54)
            col_frame = Color.FromArgb(255, 59, 130, 246)
            col_cyan = Color.FromArgb(255, 6, 182, 212)
            col_line = Color.FromArgb(255, 156, 163, 175)
            col_kicker = Color.FromArgb(255, 156, 163, 175)
            col_title = Color.FromArgb(255, 243, 244, 246)
            col_status = Color.FromArgb(255, 125, 130, 141)
            col_track = Color.FromArgb(255, 34, 37, 43)
            col_bar_start = Color.FromArgb(255, 39, 67, 216)
            col_bar_end = Color.FromArgb(255, 16, 185, 129)

            def _on_paint(sender, args) -> None:
                g = args.Graphics
                g.SmoothingMode = SmoothingMode.AntiAlias
                g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit

                w = float(panel.Width)
                h = float(panel.Height)
                cx = w / 2.0
                cy = h / 2.0

                # 56x56 studio emblem tile
                tile_rect = RectangleF(cx - 28.0, cy - 92.0, 56.0, 56.0)
                tile_path = _rounded_rect_path(GraphicsPath, RectangleF, tile_rect, 12.0)
                tile_brush = SolidBrush(col_tile_bg)
                tile_pen = Pen(col_tile_border, 1.2)
                g.FillPath(tile_brush, tile_path)
                g.DrawPath(tile_pen, tile_path)
                tile_brush.Dispose()
                tile_pen.Dispose()
                tile_path.Dispose()

                # Crisp 16:9 slide glyph inside tile
                scr_rect = RectangleF(cx - 15.0, cy - 75.0, 30.0, 21.0)
                scr_path = _rounded_rect_path(GraphicsPath, RectangleF, scr_rect, 3.0)
                scr_pen = Pen(col_frame, 1.8)
                g.DrawPath(scr_pen, scr_path)
                scr_pen.Dispose()
                scr_path.Dispose()

                top_pen = Pen(col_cyan, 2.0)
                g.DrawLine(top_pen, cx - 10.0, cy - 70.0, cx + 10.0, cy - 70.0)
                top_pen.Dispose()

                ln_pen = Pen(col_line, 1.6)
                g.DrawLine(ln_pen, cx - 10.0, cy - 64.0, cx + 2.0, cy - 64.0)
                g.DrawLine(ln_pen, cx - 10.0, cy - 59.5, cx + 8.0, cy - 59.5)
                ln_pen.Dispose()

                # Centered welcome typography
                b_kicker = SolidBrush(col_kicker)
                b_title = SolidBrush(col_title)
                b_status = SolidBrush(col_status)
                g.DrawString("Welcome to", font_kicker, b_kicker, RectangleF(cx - 220.0, cy - 26.0, 440.0, 24.0), str_fmt)
                g.DrawString("Presentation Studio", font_title, b_title, RectangleF(cx - 260.0, cy - 4.0, 520.0, 40.0), str_fmt)
                g.DrawString("Starting desktop workspace...", font_status, b_status, RectangleF(cx - 220.0, cy + 36.0, 440.0, 22.0), str_fmt)
                b_kicker.Dispose()
                b_title.Dispose()
                b_status.Dispose()

                # Smooth cobalt -> cyan -> emerald sweeping bar
                track_w = 240.0
                track_x = cx - (track_w / 2.0)
                track_y = cy + 68.0
                track_rect = RectangleF(track_x, track_y, track_w, 4.0)
                track_path = _rounded_rect_path(GraphicsPath, RectangleF, track_rect, 2.0)
                t_brush = SolidBrush(col_track)
                g.FillPath(t_brush, track_path)
                t_brush.Dispose()

                phase = float(splash_state["phase"])
                bar_w = 96.0
                pos_norm = (math.sin(phase) + 1.0) * 0.5
                bar_x = track_x + pos_norm * (track_w - bar_w)
                bar_rect = RectangleF(bar_x, track_y, bar_w, 4.0)
                bar_path = _rounded_rect_path(GraphicsPath, RectangleF, bar_rect, 2.0)
                grad = LinearGradientBrush(bar_rect, col_bar_start, col_bar_end, LinearGradientMode.Horizontal)
                g.FillPath(grad, bar_path)
                grad.Dispose()
                bar_path.Dispose()
                track_path.Dispose()

            def _on_tick(sender, args) -> None:
                if splash_state["dismissed"]:
                    return
                ticks = int(splash_state["ticks"]) + 1
                splash_state["ticks"] = ticks
                splash_state["phase"] = float(splash_state["phase"]) + 0.14
                if ticks > 220:  # ~8s failsafe
                    _dismiss_on_ui()
                    return
                panel.Invalidate()

            panel.Paint += _on_paint
            panel.Resize += lambda s, e: panel.Invalidate()

            timer = WinForms.Timer()
            timer.Interval = 36
            timer.Tick += _on_tick

            splash_state["form"] = form
            splash_state["panel"] = panel
            splash_state["timer"] = timer

            form.Controls.Add(panel)
            panel.BringToFront()
            timer.Start()
        except Exception as exc:
            print(f"[splash] skipped: {exc}", file=sys.stderr, flush=True)

    def _on_loaded() -> None:
        try:
            from System import Action

            form = splash_state.get("form")
            if form is None or splash_state["dismissed"]:
                return
            if form.InvokeRequired:
                form.BeginInvoke(Action(_dismiss_on_ui))
            else:
                _dismiss_on_ui()
        except Exception:
            pass

    window.events.before_show += _on_before_show
    window.events.loaded += _on_loaded


_NETFX_CONFIG_XML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    "<configuration>\n"
    "  <runtime>\n"
    '    <loadFromRemoteSources enabled="true"/>\n'
    "  </runtime>\n"
    "</configuration>\n"
)


def _base_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _prepare_netfx_runtime() -> Path | None:
    """Configure .NET Framework AppDomain with loadFromRemoteSources=true.

    Windows marks downloaded ZIPs and extracted DLLs with Zone.Identifier
    (Mark-of-the-Web). Without this flag, pythonnet fails to load
    Python.Runtime.Loader.Initialize from extracted DLLs.
    """
    base_dir = _base_app_dir()
    exe_cfg = base_dir / "Presentation_Studio.exe.config"
    if not exe_cfg.exists():
        fallback_dir = base_dir / "studio_data"
        try:
            fallback_dir.mkdir(parents=True, exist_ok=True)
            exe_cfg = fallback_dir / "netfx.config"
            exe_cfg.write_text(_NETFX_CONFIG_XML, encoding="utf-8")
        except OSError:
            exe_cfg = None

    if os.name == "nt":
        try:
            import clr_loader
            import pythonnet

            if not getattr(pythonnet, "_LOADED", False):
                os.environ.setdefault("PYTHONNET_RUNTIME", "netfx")
                if exe_cfg is not None and exe_cfg.exists():
                    rt = clr_loader.get_netfx(domain="PresentationStudio", config_file=str(exe_cfg))
                    pythonnet.set_runtime(rt)
        except Exception as exc:
            print(f"[netfx] runtime pre-config note: {exc}", file=sys.stderr, flush=True)
    return exe_cfg


def _find_app_browser() -> str | None:
    """Locate Microsoft Edge or Google Chrome for standalone chromeless app-mode fallback."""
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    local = os.environ.get("LOCALAPPDATA", "")

    candidates = [
        shutil.which("msedge"),
        str(Path(pf86) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
        str(Path(pf) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
        str(Path(local) / "Microsoft" / "Edge" / "Application" / "msedge.exe") if local else "",
        shutil.which("chrome"),
        str(Path(pf) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        str(Path(pf86) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        str(Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe") if local else "",
    ]
    for path_str in candidates:
        if path_str and Path(path_str).is_file():
            return path_str
    return None


def _launch_browser_app_mode(url: str, storage_dir: Path, server_thread: threading.Thread) -> None:
    """Fallback launcher: open Edge/Chrome in standalone --app window (no browser tabs/bar)."""
    browser = _find_app_browser()
    if browser:
        profile_dir = storage_dir.parent / "browser_app_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        try:
            proc = subprocess.Popen([
                browser,
                f"--app={url}",
                "--window-size=1400,880",
                f"--user-data-dir={profile_dir}",
            ])
            proc.wait()
            return
        except OSError as exc:
            print(f"[browser-fallback] app-mode launch failed: {exc}", file=sys.stderr, flush=True)

    webbrowser.open(url)
    try:
        while server_thread.is_alive():
            server_thread.join(timeout=0.5)
    except KeyboardInterrupt:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Presentation Studio desktop application")
    parser.add_argument("--port", type=int, default=5055, help="Preferred local port (default: 5055)")
    parser.add_argument(
        "--headless",
        "--no-browser",
        dest="headless",
        action="store_true",
        help="Run the local API server without opening the native desktop window",
    )
    parser.add_argument(
        "--check-runtime",
        dest="check_runtime",
        action="store_true",
        help="Verify .NET Framework / pythonnet / WebView2 imports and exit",
    )
    args = parser.parse_args()

    if args.check_runtime:
        log_dir = _base_app_dir() / "studio_data"
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file = log_dir / "runtime_check.log"
        except OSError:
            log_file = None
        try:
            _prepare_netfx_runtime()
            import webview  # noqa: F401
            import webview.platforms.winforms  # noqa: F401

            msg = "RUNTIME_OK"
            if log_file is not None:
                log_file.write_text(msg + "\n", encoding="utf-8")
            print(msg, flush=True)
            return 0
        except Exception as exc:
            msg = f"RUNTIME_FAIL: {exc}"
            if log_file is not None:
                log_file.write_text(msg + "\n", encoding="utf-8")
            print(msg, file=sys.stderr, flush=True)
            return 1

    port = _find_open_port(args.port)
    url = f"http://127.0.0.1:{port}"
    srv = make_server("127.0.0.1", port, app, threaded=True)

    server_thread = threading.Thread(target=srv.serve_forever, name="presentation-studio-http", daemon=True)
    server_thread.start()

    ready = _wait_for_server(port, timeout_s=10.0)
    if not ready:
        srv.shutdown()
        return 1

    if args.headless:
        print(f"Presentation Studio API running headless at {url}", flush=True)
        try:
            while server_thread.is_alive():
                server_thread.join(timeout=0.5)
        except KeyboardInterrupt:
            pass
        finally:
            srv.shutdown()
        return 0

    storage_dir = ds.WORK_DIR / "studio_data" / "webview_storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    icon_path = APP_DIR / "static" / "studio_icon.ico"

    try:
        _prepare_netfx_runtime()
        import webview

        bridge = DesktopBridge()
        window = webview.create_window(
            "Presentation Studio",
            url,
            width=1400,
            height=880,
            min_size=(960, 640),
            background_color="#111214",
            text_select=True,
            js_api=bridge,
        )
        bridge.set_window(window)
        _attach_native_welcome_splash(window)

        webview.start(
            gui="edgechromium",
            private_mode=False,
            storage_path=str(storage_dir),
            icon=str(icon_path) if icon_path.exists() else None,
        )
    except Exception as exc:
        print(f"[webview] falling back to standalone app browser: {exc}", file=sys.stderr, flush=True)
        _launch_browser_app_mode(url, storage_dir, server_thread)
    finally:
        srv.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

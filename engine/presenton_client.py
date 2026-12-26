"""Lightweight Presenton REST API client for hybrid presentation workflows.

Connects to either Presenton Cloud or a remote/local Presenton server without
requiring Docker, Next.js, or Chromium on a low-RAM Windows PC.
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

import requests


DEFAULT_BASE_URL = os.environ.get("PRESENTON_BASE_URL", "http://127.0.0.1:5000").rstrip("/")


def generate_via_presenton(
    prompt: str,
    output_path: Path,
    n_slides: int = 10,
    language: str = "English",
    template: str = "general",
    export_as: str = "pptx",
    base_url: str = DEFAULT_BASE_URL,
    api_key: Optional[str] = None,
    timeout_sec: int = 180,
) -> Path:
    """Call Presenton's `/api/v1/ppt/presentation/generate` endpoint and download the deck."""
    headers = {"Content-Type": "application/json"}
    token = api_key or os.environ.get("PRESENTON_API_KEY")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    payload = {
        "content": prompt,
        "n_slides": n_slides,
        "language": language,
        "template": template,
        "export_as": export_as,
    }

    url = f"{base_url.rstrip('/')}/api/v1/ppt/presentation/generate"
    resp = requests.post(url, json=payload, headers=headers, timeout=timeout_sec)
    resp.raise_for_status()
    data = resp.json()

    download_path = data.get("path") or data.get("download_url") or data.get("url")
    if not download_path:
        raise RuntimeError(f"Presenton did not return a download path. Response: {data}")

    file_url = download_path if str(download_path).startswith("http") else f"{base_url.rstrip('/')}/{str(download_path).lstrip('/')}"
    file_resp = requests.get(file_url, headers=headers, timeout=timeout_sec)
    file_resp.raise_for_status()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(file_resp.content)
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a PPTX via Presenton Cloud or remote Presenton API.")
    parser.add_argument("--prompt", required=True, help="Topic or source summary for the presentation")
    parser.add_argument("--out", type=Path, required=True, help="Output .pptx file path")
    parser.add_argument("--slides", type=int, default=10, help="Number of slides (default: 10)")
    parser.add_argument("--template", default="general", help="Presenton template name (default: general)")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Presenton API base URL (env: PRESENTON_BASE_URL)")
    args = parser.parse_args()

    try:
        saved = generate_via_presenton(
            prompt=args.prompt,
            output_path=args.out,
            n_slides=args.slides,
            template=args.template,
            base_url=args.base_url,
        )
        print(f"Downloaded Presenton deck: {saved}")
        return 0
    except Exception as exc:
        print(f"[ERROR] Presenton API call failed: {exc}")
        print("Tip: Set PRESENTON_BASE_URL and PRESENTON_API_KEY (Cloud or remote server) before running.")
        return 1


if __name__ == "__main__":
    sys.exit(main())

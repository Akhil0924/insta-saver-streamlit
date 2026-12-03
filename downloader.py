"""Core Instagram download and media conversion engine for Streamlit.

Rules:
1. Multiple photos in a post/carousel -> single lossless PDF
2. Single photo -> photo only
3. Video / Reel -> video (mixed carousels return both PDF/photo and video)
"""

from __future__ import annotations

import io
import mimetypes
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import img2pdf
from PIL import Image, ImageOps

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}

MediaKind = Literal["pdf", "photo", "video"]


@dataclass
class DownloadedMedia:
    filename: str
    kind: MediaKind
    mime_type: str
    data: bytes
    slide_count: int | None = None
    preview_image: bytes | None = None


def gallery_dl_cmd() -> list[str]:
    """Return a reliable command prefix to invoke gallery-dl in Streamlit Cloud or locally."""
    binary = shutil.which("gallery-dl")
    if binary:
        return [binary]
    return [sys.executable, "-m", "gallery_dl"]


def is_gallery_dl_available() -> bool:
    if shutil.which("gallery-dl"):
        return True
    try:
        import gallery_dl  # noqa: F401
        return True
    except ImportError:
        return False


def extract_shortcode(url: str) -> str:
    match = re.search(r"/(?:p|reel|reels|tv)/([^/?#&]+)", url)
    return match.group(1) if match else "instagram_post"


def sanitize_stem(name: str) -> str:
    cleaned = re.sub(r"[^\w\-. ]+", "_", name.strip())
    cleaned = re.sub(r"\s+", "_", cleaned).strip("._")
    return cleaned[:100] or "instagram_post"


def images_to_pdf_bytes(image_paths: list[Path]) -> bytes:
    """Merge ordered images into a crisp PDF without re-encoding native JPEGs."""
    chunks: list[bytes] = []
    for path in image_paths:
        if path.suffix.lower() in {".jpg", ".jpeg"}:
            chunks.append(path.read_bytes())
        else:
            with Image.open(path) as img:
                img = ImageOps.exif_transpose(img).convert("RGB")
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=95)
                chunks.append(buf.getvalue())
    return img2pdf.convert(chunks)


def download_instagram_post(
    url: str,
    cookies_content: str | None = None,
    custom_name: str | None = None,
) -> list[DownloadedMedia]:
    """Download an Instagram URL and return in-memory PDF / photo / video artifacts."""
    url = url.strip()
    if not url or "instagram.com" not in url.lower():
        raise ValueError("Please provide a valid Instagram post or reel URL.")

    if not is_gallery_dl_available():
        raise RuntimeError(
            "gallery-dl is not installed. Make sure requirements.txt is installed."
        )

    stem = sanitize_stem(custom_name) if custom_name else extract_shortcode(url)

    with tempfile.TemporaryDirectory(prefix="instasaver_st_") as tmp:
        tmp_dir = Path(tmp)
        media_dir = tmp_dir / "media"
        media_dir.mkdir()

        cmd = [
            *gallery_dl_cmd(),
            "-D",
            str(media_dir),
            "-f",
            "{num:>02}_{media_id}.{extension}",
        ]

        if cookies_content and cookies_content.strip():
            cookie_path = tmp_dir / "cookies.txt"
            cookie_path.write_text(cookies_content.strip() + "\n", encoding="utf-8")
            cmd.extend(["--cookies", str(cookie_path)])

        cmd.append(url)

        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=180,
        )
        if proc.returncode != 0:
            err_msg = (proc.stderr or proc.stdout or "gallery-dl failed").strip()
            raise RuntimeError(err_msg)

        files = sorted(f for f in media_dir.iterdir() if f.is_file())
        images = [f for f in files if f.suffix.lower() in IMAGE_EXTS]
        videos = [f for f in files if f.suffix.lower() in VIDEO_EXTS]

        if not images and not videos:
            raise RuntimeError(
                "No media found. Instagram may require fresh cookies "
                "(configure IG_COOKIES_TXT in Streamlit Secrets or upload cookies.txt)."
            )

        results: list[DownloadedMedia] = []

        # 1. Multiple photos -> merge into a single PDF
        if len(images) > 1:
            pdf_bytes = images_to_pdf_bytes(images)
            results.append(
                DownloadedMedia(
                    filename=f"{stem}.pdf",
                    kind="pdf",
                    mime_type="application/pdf",
                    data=pdf_bytes,
                    slide_count=len(images),
                    preview_image=images[0].read_bytes(),
                )
            )

        # 2. Single photo -> photo only
        elif len(images) == 1:
            ext = images[0].suffix.lower()
            mime = mimetypes.guess_type(images[0].name)[0] or "image/jpeg"
            results.append(
                DownloadedMedia(
                    filename=f"{stem}{ext}",
                    kind="photo",
                    mime_type=mime,
                    data=images[0].read_bytes(),
                )
            )

        # 3. Video(s) -> video file(s)
        for idx, vid in enumerate(videos, start=1):
            ext = vid.suffix.lower()
            suffix = f"_{idx:02d}" if len(videos) > 1 else ""
            mime = mimetypes.guess_type(vid.name)[0] or "video/mp4"
            results.append(
                DownloadedMedia(
                    filename=f"{stem}{suffix}{ext}",
                    kind="video",
                    mime_type=mime,
                    data=vid.read_bytes(),
                )
            )

        return results

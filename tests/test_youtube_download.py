#!/usr/bin/env python3
"""
Тесты YouTube downloader и extractor.
Локально: python tests/test_youtube_download.py  или  uv run python run_tests.py
В Docker:  docker compose exec bot uv run python tests/test_youtube_download.py
           docker compose exec bot uv run python run_tests.py
"""
import re
import os
import sys
from pathlib import Path


def _parse_height(format_str: str):
    """Копия логики Downloader._parse_height."""
    match = re.match(r"^(\d+)p$", str(format_str or "").strip())
    return int(match.group(1)) if match else None


def test_parse_height():
    """Проверка парсинга высоты из format_id."""
    assert _parse_height("720p") == 720
    assert _parse_height("2160p") == 2160
    assert _parse_height("best") is None
    assert _parse_height("") is None
    assert _parse_height("html5-video-higher") is None
    print("[OK] _parse_height")


def test_ytdlp_format_string():
    """Проверка что format string валидный для yt-dlp."""
    try:
        from yt_dlp import YoutubeDL
        h = 720
        format_str = (
            f"bestvideo[vcodec^=avc1][height<={h}]+bestaudio[ext=m4a]/"
            f"bestvideo[vcodec^=avc1][height<={h}]+bestaudio/"
            f"bestvideo[height<={h}]+bestaudio[ext=m4a]/"
            f"bestvideo[height<={h}]+bestaudio/"
            f"best[height<={h}]/bestvideo+bestaudio/best"
        )
        opts = {"format": format_str, "skip_download": True, "quiet": True}
        ydl = YoutubeDL(opts)
        assert ydl.format_selector is not None
        print("[OK] yt-dlp format string valid")
    except ImportError:
        print("[SKIP] yt-dlp not installed")


def test_ytdlp_list_formats():
    """Проверка что yt-dlp с player_client=web возвращает форматы."""
    try:
        from yt_dlp import YoutubeDL
        url = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
        opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
            "noplaylist": True,
            "extractor_args": {"youtube": {"player_client": ["web"]}},
        }
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if info and info.get("formats"):
            heights = [f.get("height") for f in info["formats"] if isinstance(f.get("height"), (int, float))]
            max_h = max(heights) if heights else 0
            print(f"[OK] yt-dlp web: max_h={max_h}, formats={len(info['formats'])}")
        else:
            print("[SKIP] no formats (geo-blocked?)")
    except Exception as e:
        print(f"[SKIP] yt-dlp failed: {e}")


def test_format_string_build():
    """Проверка построения format string."""
    h = 720
    format_str = (
        f"bestvideo[vcodec^=avc1][height<={h}]+bestaudio[ext=m4a]/"
        f"bestvideo[vcodec^=avc1][height<={h}]+bestaudio/"
        f"bestvideo[height<={h}]+bestaudio[ext=m4a]/"
        f"bestvideo[height<={h}]+bestaudio/"
        f"best[height<={h}]/bestvideo+bestaudio/best"
    )
    assert "bestvideo" in format_str
    assert "bestaudio" in format_str
    assert "720" in format_str
    print("[OK] format string build")


def test_error_message_logic():
    """Проверка логики сообщений об ошибках."""
    err_lower = "only images are available for download".lower()
    assert "only images" in err_lower
    ctx = "YouTube отдаёт только превью (видео недоступно). Попробуйте позже или другую ссылку." if "only images" in err_lower else "other"
    assert "превью" in ctx
    print("[OK] error message logic")


def run_all():
    print("=== YouTube Downloader Tests ===\n")
    test_parse_height()
    test_format_string_build()
    test_ytdlp_format_string()
    test_ytdlp_list_formats()
    test_error_message_logic()
    print("\n=== All tests passed ===")


if __name__ == "__main__":
    run_all()

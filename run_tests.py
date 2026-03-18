#!/usr/bin/env python3
"""Запуск тестов. Использование: uv run python run_tests.py"""
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    tests_dir = Path(__file__).parent / "tests"
    result = subprocess.run(
        [sys.executable, str(tests_dir / "test_youtube_download.py")],
        cwd=Path(__file__).parent,
    )
    sys.exit(result.returncode)

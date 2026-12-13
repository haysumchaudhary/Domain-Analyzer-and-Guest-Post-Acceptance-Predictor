"""Vercel Python Serverless Function entrypoint exposing FastAPI `app`."""

from __future__ import annotations

import sys
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent / "_lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

from main import app  # noqa: E402, F401

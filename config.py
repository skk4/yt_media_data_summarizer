"""
config.py - Configuration loader for YouTube Summarizer Tool.
Reads API keys and settings from environment variables / .env file.
"""

import os
import logging
from dotenv import load_dotenv

# Load .env file from the project root
load_dotenv()

logger = logging.getLogger(__name__)

# ── YouTube ──────────────────────────────────────────────────────────────────
YOUTUBE_API_KEY: str = os.getenv("YOUTUBE_API_KEY", "")

# ── Minimax ───────────────────────────────────────────────────────────────────
MINIMAX_API_KEY: str = os.getenv("MINIMAX_API_KEY", "")
MINIMAX_GROUP_ID: str = os.getenv("MINIMAX_GROUP_ID", "")

# Minimax chat completion endpoint — Token Plan (minimaxi.com)
# Token Plan uses api.minimaxi.com (NOT api.minimax.chat)
# Auth: Bearer token only; no GroupId needed in the URL.
MINIMAX_API_URL: str = "https://api.minimaxi.com/v1/text/chatcompletion_v2"

# MiniMax Anthropic-compatible base URL (for the SDK)
MINIMAX_ANTHROPIC_BASE_URL: str = "https://api.minimax.io/anthropic"

# Model to use for summarization
MINIMAX_MODEL: str = "MiniMax-M2.7"

# ── Summariser settings ───────────────────────────────────────────────────────
# Max characters sent to the model per request (avoid hitting token limits)
# MiniMax-M2.7 supports up to 1M token context; 60000 chars ≈ ~20K tokens
MAX_TRANSCRIPT_CHARS: int = 60_000

# Minimax generation parameters
SUMMARY_MAX_TOKENS: int = 4096
SUMMARY_TEMPERATURE: float = 0.7

# ── Concurrency & Rate Limiting ───────────────────────────────────────────────
MAX_WORKERS: int = 4  # Parallel workers for transcript + summary tasks

# Seconds to wait between consecutive Minimax API calls.
# Increase if you hit 429 (Too Many Requests) errors.
MINIMAX_CALL_INTERVAL: float = 1.0

# Seconds to wait between consecutive YouTube search.list calls.
# Each call costs ~100 quota units; default quota is 10,000/day.
YOUTUBE_CALL_INTERVAL: float = 0.5

# ── Output & Cache ────────────────────────────────────────────────────────────
OUTPUT_DIR: str = "output"
TRANSCRIPT_CACHE_DIR: str = "transcripts"


def validate():
    """Raise an error if required keys are missing."""
    missing = []
    if not YOUTUBE_API_KEY:
        missing.append("YOUTUBE_API_KEY")
    if not MINIMAX_API_KEY:
        missing.append("MINIMAX_API_KEY")
    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Please copy .env.example to .env and fill in your keys."
        )

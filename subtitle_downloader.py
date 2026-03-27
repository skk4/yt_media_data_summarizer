"""
subtitle_downloader.py - Download YouTube video transcripts/subtitles.

Priority order:
  1. Manually uploaded subtitles (any language, Chinese preferred)
  2. Auto-generated subtitles (any language)
  3. Returns None if nothing is available.
"""

import logging
import os
from typing import Optional, List, Dict

import config
from youtube_transcript_api import (
    YouTubeTranscriptApi,
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

logger = logging.getLogger(__name__)

# Preferred language order for transcript lookup
PREFERRED_LANGUAGES = ["zh-Hans", "zh-Hant", "zh", "en", "en-US"]


def _join_transcript(transcript_list: List) -> str:
    """
    Concatenate transcript fragment texts into a single string.
    Handles both dictionaries (older versions) and FetchedTranscriptSnippet
    objects (version 1.2.x+).
    """
    texts = []
    for entry in transcript_list:
        if isinstance(entry, dict):
            texts.append(entry.get("text", ""))
        else:
            # Assume it's a FetchedTranscriptSnippet object
            texts.append(getattr(entry, "text", ""))
    return " ".join(texts)


def download_transcript(video_id: str) -> Optional[str]:
    """
    Fetch and return the transcript text for *video_id*.
    If it exists in TRANSCRIPT_CACHE_DIR, use it. Otherwise download and save.
    """
    os.makedirs(config.TRANSCRIPT_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(config.TRANSCRIPT_CACHE_DIR, f"{video_id}.txt")

    if os.path.exists(cache_path):
        logger.info("[%s] Found cached transcript. Loading...", video_id)
        with open(cache_path, "r", encoding="utf-8") as f:
            return f.read()

    # Not in cache, download it
    transcript = _do_download_transcript(video_id)
    
    if transcript:
        logger.info("[%s] Saving downloaded transcript to cache.", video_id)
        with open(cache_path, "w", encoding="utf-8") as f:
            f.write(transcript)
            
    return transcript


def _do_download_transcript(video_id: str) -> Optional[str]:
    """
    Internal method to perform the actual YouTube API transcript download.
    """
    try:
        # NOTE: Version 1.2.x of youtube-transcript-api requires instantiation
        # for accessing the list() method.
        api_instance = YouTubeTranscriptApi()
        transcript_list = api_instance.list(video_id)
    except TranscriptsDisabled:
        logger.warning("[%s] Transcripts are disabled for this video.", video_id)
        return None
    except VideoUnavailable:
        logger.warning("[%s] Video is unavailable.", video_id)
        return None
    except Exception as exc:
        logger.warning("[%s] Unexpected error listing transcripts: %s", video_id, exc)
        return None

    # ── 1. Try manual transcripts first ──────────────────────────────────────
    try:
        transcript = transcript_list.find_manually_created_transcript(
            PREFERRED_LANGUAGES
        )
        logger.info("[%s] Using manual transcript (lang=%s).", video_id, transcript.language_code)
        entries = transcript.fetch()
        return _join_transcript(entries)
    except NoTranscriptFound:
        pass
    except Exception as exc:
        logger.warning("[%s] Error fetching manual transcript: %s", video_id, exc)

    # ── 2. Fall back to any manual transcript ────────────────────────────────
    try:
        for t in transcript_list:
            if not t.is_generated:
                entries = t.fetch()
                logger.info(
                    "[%s] Using manual transcript (lang=%s, fallback).",
                    video_id,
                    t.language_code,
                )
                return _join_transcript(entries)
    except Exception as exc:
        logger.warning("[%s] Error iterating manual transcripts: %s", video_id, exc)

    # ── 3. Fall back to auto-generated transcript ─────────────────────────────
    try:
        transcript = transcript_list.find_generated_transcript(PREFERRED_LANGUAGES)
        logger.info(
            "[%s] Using auto-generated transcript (lang=%s).",
            video_id,
            transcript.language_code,
        )
        entries = transcript.fetch()
        return _join_transcript(entries)
    except NoTranscriptFound:
        pass
    except Exception as exc:
        logger.warning("[%s] Error fetching auto transcript: %s", video_id, exc)

    # ── 4. Last resort: first available transcript ────────────────────────────
    try:
        for t in transcript_list:
            entries = t.fetch()
            logger.info(
                "[%s] Using any available transcript (lang=%s).",
                video_id,
                t.language_code,
            )
            return _join_transcript(entries)
    except Exception as exc:
        logger.warning("[%s] Error using fallback transcript: %s", video_id, exc)

    logger.warning("[%s] No transcript found.", video_id)
    return None

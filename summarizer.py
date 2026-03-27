"""
summarizer.py - Summarise YouTube video transcripts using Minimax 2.5.
"""

import logging
import threading
import time
import anthropic
from typing import Optional

import config

logger = logging.getLogger(__name__)


class _RateLimiter:
    """
    Thread-safe rate limiter.
    Ensures at least *interval* seconds pass between consecutive calls.
    """

    def __init__(self, interval: float):
        self._interval = interval
        self._lock = threading.Lock()
        self._last_call: float = 0.0

    def wait(self):
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_call
            wait_for = self._interval - elapsed
            if wait_for > 0:
                logger.debug("Rate limiter: waiting %.2fs before next call.", wait_for)
                time.sleep(wait_for)
            self._last_call = time.monotonic()


# Singleton rate limiter shared across all threads
_minimax_limiter = _RateLimiter(config.MINIMAX_CALL_INTERVAL)

# Global Anthropic client configured for MiniMax
_client = anthropic.Anthropic(
    api_key=config.MINIMAX_API_KEY,
    base_url=config.MINIMAX_ANTHROPIC_BASE_URL,
)


def _build_prompt(title: str, transcript: str) -> str:
    """Build the Chinese summarisation prompt."""
    truncated = transcript[: config.MAX_TRANSCRIPT_CHARS]
    return (
        f"请用中文对以下 YouTube 视频的字幕内容进行简洁的摘要总结（视频标题：{title}）。"
        f"总结应包括视频的核心主题、主要观点和关键要点，控制在 1000 字以内。\n\n"
        f"字幕内容：\n{truncated}"
    )


def summarise(title: str, transcript: str) -> Optional[str]:
    """
    Call the MiniMax API via Anthropic SDK to summarise *transcript* for the video *title*.
    Enforces a rate-limit delay between consecutive calls (thread-safe).

    Returns:
        Summary text, or None on failure.
    """
    # Enforce inter-call delay before every API request
    _minimax_limiter.wait()

    prompt = _build_prompt(title, transcript)

    try:
        message = _client.messages.create(
            model=config.MINIMAX_MODEL,
            max_tokens=config.SUMMARY_MAX_TOKENS,
            system="你是一个专业的视频内容总结助手，擅长提取视频精华并以简洁的中文呈现。",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        }
                    ]
                }
            ],
            temperature=config.SUMMARY_TEMPERATURE,
        )

        full_content = []
        for block in message.content:
            if block.type == "thinking":
                # Log thinking but don't include in final summary unless requested
                logger.debug("AI Thinking: %s", block.thinking)
            elif block.type == "text":
                full_content.append(block.text)
        
        summary = "".join(full_content).strip()
        return summary if summary else None

    except anthropic.APIConnectionError as exc:
        logger.error("[%s] The server could not be reached: %s", title, exc.__cause__)
        return None
    except anthropic.RateLimitError:
        logger.error("[%s] A 429 status code was received; consider increasing config.MINIMAX_CALL_INTERVAL.", title)
        return None
    except anthropic.APIStatusError as exc:
        logger.error("[%s] Another non-200-range status code was received: %d - %s", title, exc.status_code, exc.response)
        return None
    except Exception as exc:
        logger.error("[%s] Unexpected error calling MiniMax via Anthropic SDK: %s", title, exc)
        return None

"""
utils.py - Utility functions: time formatting, Markdown report generation.
"""

import logging
import os
from datetime import datetime, timezone
from typing import List, Dict

import config

logger = logging.getLogger(__name__)

PERIOD_LABEL = {
    "24h": "24 小时",
    "3d": "3 天",
    "week": "一周",
}


def format_published_at(iso_str: str) -> str:
    """Convert an ISO 8601 string to a readable local-time string."""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        local_dt = dt.astimezone()  # Convert to system local timezone
        return local_dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return iso_str


def build_report(videos: List[Dict], period: str) -> str:
    """
    Build a Markdown report string from the list of processed video dicts.

    Each dict is expected to have:
        video_id, title, channel_title, published_at, summary
    """
    label = PERIOD_LABEL.get(period, period)
    now_str = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

    lines = [
        f"# YouTube 视频摘要报告（{label}）",
        "",
        f"> 生成时间：{now_str}  |  共 {len(videos)} 个视频",
        "",
        "---",
        "",
    ]

    for video in videos:
        title = video.get("title", "未知标题")
        channel = video.get("channel_title", "未知频道")
        pub_at = format_published_at(video.get("published_at", ""))
        vid_id = video.get("video_id", "")
        summary = video.get("summary", "无字幕或摘要生成失败")
        url = f"https://www.youtube.com/watch?v={vid_id}"

        lines += [
            f"## [{title}]({url})",
            "",
            f"- **频道**：{channel}",
            f"- **发布时间**：{pub_at}",
            f"- **视频 ID**：`{vid_id}`",
            "",
            "**摘要**：",
            "",
            summary,
            "",
            "---",
            "",
        ]

    return "\n".join(lines)


def save_report(content: str, period: str) -> str:
    """
    Save *content* as a Markdown file in the output directory.

    Returns:
        Absolute path to the saved file.
    """
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"summary_{period}_{timestamp}.md"
    filepath = os.path.join(config.OUTPUT_DIR, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    logger.info("Report saved: %s", filepath)
    return filepath


def setup_logging(verbose: bool = False) -> None:
    """Configure root logger: console output + optional file handler."""
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    datefmt = "%H:%M:%S"

    logging.basicConfig(level=level, format=fmt, datefmt=datefmt)

    # File handler (always write to logs/run.log)
    os.makedirs("logs", exist_ok=True)
    fh = logging.FileHandler("logs/run.log", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(fmt, datefmt=datefmt))
    logging.getLogger().addHandler(fh)

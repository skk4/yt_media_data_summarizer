"""
main.py - CLI entry point for the YouTube Summarizer Tool.

Usage examples:
  # Use channels.txt (default — no OAuth needed)
  python main.py
  python main.py --period 24h

  # Override with specific channel IDs on the command line
  python main.py --period 3d --channels UCxxxxx UCyyyyy

  # Verbose mode
  python main.py --period week -v
"""

import argparse
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional

import config
import utils
from youtube_client import get_all_videos
from subtitle_downloader import download_transcript
from summarizer import summarise

CHANNELS_FILE = "channels.txt"


def load_channels_from_file(path: str = CHANNELS_FILE) -> List[str]:
    """
    Read channel IDs from *path*.
    Lines starting with '#' and blank lines are ignored.
    Inline comments (everything after the first '#' on a data line) are stripped.
    """
    if not os.path.exists(path):
        return []
    channels: List[str] = []
    with open(path, encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            # Strip inline comment
            channel_id = line.split("#")[0].strip()
            if channel_id:
                channels.append(channel_id)
    return channels

logger = logging.getLogger(__name__)


# ── Worker ─────────────────────────────────────────────────────────────────────

def process_video(video: Dict, index: int, total: int) -> Dict:
    """
    Download transcript and generate summary for a single video.

    Returns the video dict enriched with a 'summary' key.
    """
    title = video.get("title", "N/A")
    video_id = video.get("video_id", "")

    print(f"\n[{index}/{total}] 处理中: {title}")

    # ── Step 1: Download transcript ────────────────────────────────────────
    transcript: Optional[str] = None
    try:
        transcript = download_transcript(video_id)
    except Exception as exc:
        logger.error("[%s] Unexpected error in download_transcript: %s", video_id, exc)

    if not transcript:
        print(f"         ⚠️  无字幕，跳过摘要。")
        video["summary"] = "无字幕（视频未提供字幕或字幕获取失败）"
        return video

    print(f"         ✅ 字幕已获取（{len(transcript)} 字符）")

    # ── Step 2: Summarise ──────────────────────────────────────────────────
    summary: Optional[str] = None
    try:
        summary = summarise(title, transcript)
    except Exception as exc:
        logger.error("[%s] Unexpected error in summarise: %s", video_id, exc)

    if summary:
        preview = summary[:100].replace("\n", " ")
        print(f"         📝 摘要预览: {preview}…")
        video["summary"] = summary
    else:
        print(f"         ❌ 摘要生成失败。")
        video["summary"] = "摘要生成失败（API 错误）"

    return video


# ── Main ───────────────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description="YouTube 视频自动摘要工具 —— 获取订阅博主的新视频并用 Minimax AI 生成摘要。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 获取最近 3 天的视频（需要 OAuth 获取订阅列表）
  python main.py

  # 指定频道和时间段
  python main.py --period 24h --channels UCxxxxx UCyyyyy

  # 最近一周，详细日志
  python main.py --period week --channels UCxxxxx -v
        """,
    )
    parser.add_argument(
        "--period",
        choices=["24h", "3d", "week"],
        default="3d",
        help="时间段筛选（默认：3d）",
    )
    parser.add_argument(
        "--channels",
        nargs="+",
        metavar="CHANNEL_ID",
        help="YouTube 频道 ID 列表（空格分隔）。若不提供，则读取 channels.txt；若文件也为空，则通过 OAuth 获取订阅列表。",
    )
    parser.add_argument(
        "--channels-file",
        default=CHANNELS_FILE,
        metavar="FILE",
        help=f"频道列表文件路径（默认：{CHANNELS_FILE}）",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="输出详细日志（DEBUG 级别）",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=config.MAX_WORKERS,
        help=f"并发线程数（默认：{config.MAX_WORKERS}）",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    utils.setup_logging(verbose=args.verbose)

    print("=" * 60)
    print("  YouTube 视频摘要工具  |  Powered by Minimax AI")
    print("=" * 60)

    # ── Validate config ─────────────────────────────────────────────────────
    try:
        config.validate()
    except EnvironmentError as exc:
        print(f"\n❌ 配置错误: {exc}")
        sys.exit(1)

    # ── Resolve channel list ────────────────────────────────────────────────
    if args.channels:
        channels = args.channels
        print(f"\n📋 使用命令行指定的 {len(channels)} 个频道。")
    else:
        channels = load_channels_from_file(args.channels_file)
        if channels:
            print(f"\n📋 从 {args.channels_file} 加载了 {len(channels)} 个频道：")
            for ch in channels:
                print(f"   • {ch}")
        else:
            print(
                f"\n⚠️  channels.txt 为空或不存在，将通过 OAuth 获取订阅列表。"
                f"\n   提示：在 {CHANNELS_FILE} 中添加频道 ID 可跳过 OAuth。"
            )

    use_oauth = not channels  # Use OAuth only as last resort

    # ── Fetch video list ─────────────────────────────────────────────────────

    print(f"\n📡 正在获取视频列表（时间段: {args.period}）…")
    try:
        videos = get_all_videos(
            channel_ids=channels,
            period=args.period,
            use_oauth=use_oauth,
        )
    except Exception as exc:
        print(f"\n❌ 获取视频列表失败: {exc}")
        sys.exit(1)

    if not videos:
        print("\n⚠️  在指定时间段内未找到任何视频。")
        sys.exit(0)

    total = len(videos)
    print(f"\n✅ 共找到 {total} 个视频，开始处理…")
    print(f"   并发线程数: {args.workers}")
    print(
        "\n⚠️  注意: YouTube API 每日配额上限为 10,000 单位，"
        "Minimax API 按 token 计费，请留意使用成本。\n"
    )

    # ── Process videos concurrently ─────────────────────────────────────────
    results: List[Dict] = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        future_to_video = {
            executor.submit(process_video, video, idx, total): video
            for idx, video in enumerate(videos, start=1)
        }
        for future in as_completed(future_to_video):
            try:
                result = future.result()
                results.append(result)
            except Exception as exc:
                vid = future_to_video[future]
                logger.error("Unhandled exception for video %s: %s", vid.get("video_id"), exc)
                vid["summary"] = "处理过程中发生未知错误"
                results.append(vid)

    # Re-sort by published_at (newest first) since futures complete out of order
    results.sort(key=lambda v: v.get("published_at", ""), reverse=True)

    # ── Build & save report ─────────────────────────────────────────────────
    print("\n\n📄 正在生成报告…")
    report = utils.build_report(results, args.period)
    filepath = utils.save_report(report, args.period)

    print(f"\n✅ 完成！报告已保存至: {filepath}")
    print("=" * 60)


if __name__ == "__main__":
    main()

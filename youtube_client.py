"""
youtube_client.py - YouTube Data API v3 wrapper.

Supports:
- Fetching videos from manually specified channel IDs.
- Fetching the authenticated user's subscriptions via OAuth 2.0.
"""

import logging
import os
import time
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import config

logger = logging.getLogger(__name__)

# Scopes required for reading subscriptions
SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]
TOKEN_FILE = "oauth_token.json"
CLIENT_SECRETS_FILE = "client_secrets.json"


# ── Period helpers ────────────────────────────────────────────────────────────

PERIOD_MAP = {
    "24h": timedelta(hours=24),
    "3d": timedelta(days=3),
    "week": timedelta(weeks=1),
}


def period_to_timedelta(period: str) -> timedelta:
    if period not in PERIOD_MAP:
        raise ValueError(f"Unknown period '{period}'. Choose from: {list(PERIOD_MAP)}")
    return PERIOD_MAP[period]


def get_published_after(period: str) -> str:
    """Return an RFC 3339 timestamp for *now minus period*."""
    delta = period_to_timedelta(period)
    dt = datetime.now(timezone.utc) - delta
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# ── YouTube service factory ───────────────────────────────────────────────────

def build_service_api_key():
    """Build a YouTube service using a plain API key (read-only, public data)."""
    return build("youtube", "v3", developerKey=config.YOUTUBE_API_KEY)


def build_service_oauth() -> object:
    """Build a YouTube service using OAuth 2.0 credentials."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    import json

    creds: Optional[Credentials] = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CLIENT_SECRETS_FILE):
                raise FileNotFoundError(
                    f"OAuth client secrets not found at '{CLIENT_SECRETS_FILE}'. "
                    "Download it from Google Cloud Console (APIs & Services → Credentials → "
                    "OAuth 2.0 Client IDs → Download JSON) and place it in the project root."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        # Save token for next run
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)


# ── Subscription fetching ─────────────────────────────────────────────────────

def get_subscribed_channel_ids(service) -> List[str]:
    """
    Return a list of channel IDs the authenticated user subscribes to.
    Uses the subscriptions.list endpoint (requires OAuth).
    """
    channel_ids: List[str] = []
    next_page_token: Optional[str] = None

    logger.info("Fetching subscribed channels…")

    while True:
        try:
            request = service.subscriptions().list(
                part="snippet",
                mine=True,
                maxResults=50,
                pageToken=next_page_token,
            )
            response = request.execute()
        except HttpError as e:
            logger.error("YouTube API error while fetching subscriptions: %s", e)
            break

        for item in response.get("items", []):
            channel_ids.append(item["snippet"]["resourceId"]["channelId"])

        next_page_token = response.get("nextPageToken")
        if not next_page_token:
            break

    logger.info("Found %d subscribed channels.", len(channel_ids))
    return channel_ids


# ── Video search ──────────────────────────────────────────────────────────────

def get_videos_for_channel(
    service,
    channel_id: str,
    published_after: str,
    max_results: int = 10,
) -> List[Dict]:
    """
    Return a list of video info dicts uploaded by *channel_id* after *published_after*.

    Each dict contains: video_id, title, channel_title, published_at.
    """
    videos: List[Dict] = []

    try:
        request = service.search().list(
            part="snippet",
            channelId=channel_id,
            publishedAfter=published_after,
            order="date",
            type="video",
            maxResults=max_results,
        )
        response = request.execute()
    except HttpError as e:
        logger.error("YouTube API error for channel %s: %s", channel_id, e)
        return videos

    for item in response.get("items", []):
        snippet = item["snippet"]
        video_id = item["id"].get("videoId")
        if not video_id:
            continue
        videos.append(
            {
                "video_id": video_id,
                "title": snippet.get("title", "N/A"),
                "channel_title": snippet.get("channelTitle", "N/A"),
                "published_at": snippet.get("publishedAt", "N/A"),
            }
        )

    return videos


def get_all_videos(
    channel_ids: List[str],
    period: str,
    use_oauth: bool = False,
) -> List[Dict]:
    """
    Aggregate videos from all channels published within *period*.

    Args:
        channel_ids: List of YouTube channel IDs.
        period: One of '24h', '3d', 'week'.
        use_oauth: If True, use OAuth service (needed for subscription lookup).

    Returns:
        Flat list of video info dicts.
    """
    if use_oauth:
        service = build_service_oauth()
        if not channel_ids:
            channel_ids = get_subscribed_channel_ids(service)
    else:
        service = build_service_api_key()

    published_after = get_published_after(period)
    logger.info("Fetching videos published after %s (period=%s)", published_after, period)

    all_videos: List[Dict] = []
    total = len(channel_ids)

    for idx, channel_id in enumerate(channel_ids, start=1):
        logger.info("[%d/%d] Querying channel %s…", idx, total, channel_id)
        videos = get_videos_for_channel(service, channel_id, published_after)
        all_videos.extend(videos)
        # Rate-limit: pause between consecutive YouTube API calls
        if idx < total:
            logger.debug(
                "YouTube rate limit: sleeping %.1fs before next channel query.",
                config.YOUTUBE_CALL_INTERVAL,
            )
            time.sleep(config.YOUTUBE_CALL_INTERVAL)

    logger.info("Total videos found: %d", len(all_videos))
    return all_videos

"""
services/playlist_service.py - Fetch metadata for a YouTube playlist
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

import yt_dlp
from utils.logger import log


# ── Data models ────────────────────────────────────────────────────────────────

@dataclass
class VideoEntry:
    index:       int
    id:          str
    title:       str
    url:         str
    duration:    Optional[int]   = None   # seconds
    uploader:    Optional[str]   = None
    view_count:  Optional[int]   = None
    thumbnail:   Optional[str]   = None

    @property
    def duration_str(self) -> str:
        if self.duration is None:
            return "—"
        m, s = divmod(int(self.duration), 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


@dataclass
class PlaylistInfo:
    id:          str
    title:       str
    url:         str
    uploader:    Optional[str]   = None
    description: Optional[str]  = None
    videos:      list[VideoEntry] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.videos)


# ── Service ────────────────────────────────────────────────────────────────────

class PlaylistService:
    """Retrieves playlist metadata without downloading any media."""

    # Minimal yt-dlp options for metadata-only extraction
    _META_OPTS: dict = {
        "quiet":              True,
        "no_warnings":        True,
        "extract_flat":       "in_playlist",   # don't recurse into each video
        "skip_download":      True,
        "ignoreerrors":       True,
        "playlist_items":     "1-999",          # support large playlists
    }

    # ── public ─────────────────────────────────────────────────────────────────

    def fetch(self, url: str) -> Optional[PlaylistInfo]:
        """
        Fetch playlist metadata and return a :class:`PlaylistInfo` object,
        or *None* if extraction failed.
        """
        log.info(f"Fetching playlist metadata: {url}")

        try:
            with yt_dlp.YoutubeDL(self._META_OPTS) as ydl:
                raw = ydl.extract_info(url, download=False)
        except yt_dlp.utils.DownloadError as exc:
            log.error(f"Failed to fetch playlist: {exc}")
            return None

        if raw is None:
            log.error("yt-dlp returned no data for the provided URL.")
            return None

        # Handle the case where a single video URL was supplied
        if raw.get("_type") == "video":
            log.warning("URL points to a single video, not a playlist.")
            entry = self._parse_entry(raw, index=1)
            return PlaylistInfo(
                id=raw.get("id", ""),
                title=raw.get("title", "Single Video"),
                url=url,
                uploader=raw.get("uploader"),
                videos=[entry],
            )

        playlist = PlaylistInfo(
            id=raw.get("id", ""),
            title=raw.get("title", "Unknown Playlist"),
            url=url,
            uploader=raw.get("uploader") or raw.get("channel"),
            description=raw.get("description"),
        )

        entries = raw.get("entries") or []
        for idx, entry_raw in enumerate(entries, start=1):
            if entry_raw is None:
                continue
            playlist.videos.append(self._parse_entry(entry_raw, index=idx))

        log.info(
            f"Found playlist '{playlist.title}' with {playlist.count} videos "
            f"by {playlist.uploader or 'Unknown'}"
        )
        return playlist

    # ── internal ───────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_entry(raw: dict, index: int) -> VideoEntry:
        video_id = raw.get("id", "")
        url      = raw.get("url") or raw.get("webpage_url") or f"https://www.youtube.com/watch?v={video_id}"
        return VideoEntry(
            index=index,
            id=video_id,
            title=raw.get("title") or f"Video {index}",
            url=url,
            duration=raw.get("duration"),
            uploader=raw.get("uploader") or raw.get("channel"),
            view_count=raw.get("view_count"),
            thumbnail=raw.get("thumbnail"),
        )

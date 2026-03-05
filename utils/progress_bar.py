"""
utils/progress_bar.py - CLI progress helpers using tqdm
"""

from __future__ import annotations

from typing import Callable, Optional
from tqdm import tqdm
from utils.logger import log


class DownloadProgressBar:
    """
    Wraps tqdm to display per-video and overall playlist progress.

    Usage
    -----
    bar = DownloadProgressBar(total_videos=10)
    bar.start_video("My Video", index=1)
    bar.update_bytes(downloaded=512_000, total=1_048_576)
    bar.finish_video()
    bar.close()
    """

    def __init__(self, total_videos: int = 0):
        self.total_videos   = total_videos
        self._overall: Optional[tqdm] = None
        self._video:   Optional[tqdm] = None
        self._current_index = 0
        self._callback: Optional[Callable[[dict], None]] = None

        if total_videos > 0:
            self._overall = tqdm(
                total=total_videos,
                desc="Playlist",
                unit="video",
                colour="cyan",
                position=0,
                leave=True,
            )

    # ── public API ─────────────────────────────────────────────────────────────

    def set_callback(self, fn: Callable[[dict], None]) -> None:
        """Register an optional callback for GUI integration."""
        self._callback = fn

    def start_video(self, title: str, index: int, total_bytes: int = 0) -> None:
        """Open a new per-video progress bar."""
        self._current_index = index
        if self._video:
            self._video.close()
        self._video = tqdm(
            total=total_bytes or None,
            desc=f"  [{index}/{self.total_videos}] {title[:50]}",
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
            colour="green",
            position=1,
            leave=False,
        )
        log.debug(f"Starting video #{index}: {title}")

    def update_bytes(self, downloaded: int, total: int) -> None:
        """Update byte-level progress of the current video."""
        if self._video:
            if self._video.total is None and total:
                self._video.total = total
                self._video.refresh()
            delta = downloaded - (self._video.n or 0)
            if delta > 0:
                self._video.update(delta)

        if self._callback:
            pct = (downloaded / total * 100) if total else 0
            self._callback({"downloaded": downloaded, "total": total, "percent": pct})

    def finish_video(self) -> None:
        """Mark the current video as done and advance the playlist bar."""
        if self._video:
            self._video.close()
            self._video = None
        if self._overall:
            self._overall.update(1)

    def close(self) -> None:
        """Tear down all bars."""
        if self._video:
            self._video.close()
        if self._overall:
            self._overall.close()

    # ── context-manager support ────────────────────────────────────────────────

    def __enter__(self) -> "DownloadProgressBar":
        return self

    def __exit__(self, *_) -> None:
        self.close()


# ── Standalone helper used by the yt-dlp hooks ────────────────────────────────

def make_ydl_progress_hook(bar: DownloadProgressBar) -> Callable[[dict], None]:
    """Return a yt-dlp progress hook that feeds data into *bar*."""

    def hook(d: dict) -> None:
        status = d.get("status")
        if status == "downloading":
            downloaded = d.get("downloaded_bytes", 0)
            total      = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
            bar.update_bytes(downloaded, total)
        elif status == "finished":
            bar.finish_video()

    return hook

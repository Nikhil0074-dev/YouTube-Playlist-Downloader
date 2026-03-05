"""
services/downloader_service.py - Core download orchestration
"""

from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Callable, Optional

import yt_dlp

import config
from services.playlist_service import PlaylistInfo, VideoEntry
from utils.logger import log
from utils.file_manager import ensure_dir


# ── Status enum ───────────────────────────────────────────────────────────────

class DownloadStatus(Enum):
    PENDING   = auto()
    QUEUED    = auto()
    ACTIVE    = auto()
    DONE      = auto()
    FAILED    = auto()
    CANCELLED = auto()


# ── Per-video result ──────────────────────────────────────────────────────────

@dataclass
class DownloadResult:
    video:   VideoEntry
    status:  DownloadStatus = DownloadStatus.PENDING
    error:   Optional[str]  = None
    outfile: Optional[str]  = None


# ── Download request ──────────────────────────────────────────────────────────

@dataclass
class DownloadRequest:
    playlist:     PlaylistInfo
    quality:      str                    = "best"   # key from config.FORMAT_MAP
    mode:         str                    = "video"  # "video" | "audio"
    output_dir:   Optional[str]          = None
    limit:        Optional[int]          = None     # max videos (None = all)
    subtitles:    bool                   = False
    thumbnail:    bool                   = False
    metadata:     bool                   = True
    on_progress:  Optional[Callable]     = None     # (info_dict) → None
    on_done:      Optional[Callable]     = None     # (DownloadResult) → None
    on_complete:  Optional[Callable]     = None     # (list[DownloadResult]) → None


# ── Service ───────────────────────────────────────────────────────────────────

class DownloaderService:
    """
    Manages playlist downloads in a background thread.

    Thread safety
    -------------
    Call :meth:`start` from any thread.  Callbacks are invoked from the
    download thread – update UI via `root.after(0, ...)` in Tkinter.
    """

    def __init__(self) -> None:
        self._thread:    Optional[threading.Thread] = None
        self._cancel_ev: threading.Event            = threading.Event()
        self.results:    list[DownloadResult]       = []

    # ── control ───────────────────────────────────────────────────────────────

    def start(self, request: DownloadRequest) -> None:
        """Launch the download in a daemon thread."""
        self._cancel_ev.clear()
        self.results = []
        self._thread = threading.Thread(
            target=self._run,
            args=(request,),
            daemon=True,
        )
        self._thread.start()
        log.info("Download thread started.")

    def cancel(self) -> None:
        """Signal the download loop to stop after the current video."""
        self._cancel_ev.set()
        log.info("Cancellation requested.")

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    # ── internal ──────────────────────────────────────────────────────────────

    def _run(self, req: DownloadRequest) -> None:
        videos = req.playlist.videos
        if req.limit:
            videos = videos[: req.limit]

        out_dir = req.output_dir or config.DOWNLOADS_DIR
        ensure_dir(out_dir)

        for video in videos:
            if self._cancel_ev.is_set():
                log.info("Download cancelled by user.")
                break

            result = DownloadResult(video=video, status=DownloadStatus.ACTIVE)
            self.results.append(result)

            try:
                self._download_video(video, req, out_dir, result)
                result.status = DownloadStatus.DONE
                log.info(f"✓ Finished: {video.title}")
            except yt_dlp.utils.DownloadError as exc:
                result.status = DownloadStatus.FAILED
                result.error  = str(exc)
                log.error(f"✗ Failed [{video.title}]: {exc}")
            except Exception as exc:                     # noqa: BLE001
                result.status = DownloadStatus.FAILED
                result.error  = str(exc)
                log.error(f"✗ Unexpected error [{video.title}]: {exc}")

            if req.on_done:
                req.on_done(result)

        if req.on_complete:
            req.on_complete(self.results)

    def _download_video(
        self,
        video:   VideoEntry,
        req:     DownloadRequest,
        out_dir: str,
        result:  DownloadResult,
    ) -> None:

        playlist_folder = os.path.join(
            out_dir,
            _safe_folder(req.playlist.title),
        )
        ensure_dir(playlist_folder)

        template = os.path.join(
            playlist_folder,
            f"{video.index:02d} - %(title)s.%(ext)s",
        )

        opts = self._build_opts(req, template)

        # Inject progress hook if caller wants per-byte updates
        if req.on_progress:
            opts.setdefault("progress_hooks", []).append(req.on_progress)

        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([video.url])

    # ── options builder ───────────────────────────────────────────────────────

    @staticmethod
    def _build_opts(req: DownloadRequest, template: str) -> dict:
        is_audio = req.mode == "audio" or req.quality == "audio"
        fmt      = config.FORMAT_MAP.get(req.quality, config.FORMAT_MAP["best"])

        opts: dict = {
            "outtmpl":              template,
            "format":               fmt,
            "ignoreerrors":         True,
            "quiet":                True,
            "no_warnings":          True,
            "retries":              config.MAX_RETRIES,
            "concurrent_fragment_downloads": config.CONCURRENT_FRAGMENT,
            "sleep_interval":       config.SLEEP_INTERVAL,
            "merge_output_format":  "mp4",
        }

        if config.RATE_LIMIT:
            opts["ratelimit"] = config.RATE_LIMIT

        if is_audio:
            opts["format"] = "bestaudio/best"
            opts["postprocessors"] = [
                {
                    "key":              "FFmpegExtractAudio",
                    "preferredcodec":   config.AUDIO_CODEC,
                    "preferredquality": config.AUDIO_QUALITY,
                }
            ]

        if req.metadata:
            opts.setdefault("postprocessors", []).append(
                {"key": "FFmpegMetadata", "add_metadata": True}
            )

        if req.subtitles:
            opts.update(
                {
                    "writesubtitles":  True,
                    "subtitleslangs":  ["en"],
                    "embedsubtitles":  True,
                }
            )

        if req.thumbnail:
            opts["writethumbnail"] = True

        return opts


# ── helpers ───────────────────────────────────────────────────────────────────

def _safe_folder(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip() or "Playlist"

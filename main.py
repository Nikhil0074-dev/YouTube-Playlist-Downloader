"""
main.py - Command-Line Interface for YouTube Playlist Downloader
"""

from __future__ import annotations

import argparse
import sys
import time

import colorama
from colorama import Fore, Style

import config
from services.playlist_service  import PlaylistService
from services.downloader_service import DownloaderService, DownloadRequest, DownloadStatus
from services.converter_service  import ffmpeg_available
from utils.file_manager          import format_file_size, get_directory_size
from utils.logger                import log

colorama.init(autoreset=True)


# ── CLI helpers ───────────────────────────────────────────────────────────────

def banner() -> None:
    print(f"""
{Fore.RED}╔══════════════════════════════════════════╗
║  {Fore.YELLOW}▶  YouTube Playlist Downloader v{config.APP_VERSION}{Fore.RED}    ║
║  {Fore.WHITE}Educational / Portfolio Project{Fore.RED}          ║
╚══════════════════════════════════════════╝{Style.RESET_ALL}
""")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yt-playlist-dl",
        description="Download YouTube playlists as MP4 video or MP3 audio.",
    )

    parser.add_argument(
        "url",
        nargs="?",
        help="YouTube playlist (or video) URL.  Omit to run interactive mode.",
    )
    parser.add_argument(
        "-q", "--quality",
        choices=list(config.FORMAT_MAP.keys()),
        default="best",
        help="Video quality (default: best).",
    )
    parser.add_argument(
        "-m", "--mode",
        choices=["video", "audio"],
        default="video",
        help="Download as video or audio-only MP3 (default: video).",
    )
    parser.add_argument(
        "-o", "--output",
        default=config.DOWNLOADS_DIR,
        help=f"Output directory (default: {config.DOWNLOADS_DIR}).",
    )
    parser.add_argument(
        "-l", "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Download only the first N videos.",
    )
    parser.add_argument(
        "--subtitles",
        action="store_true",
        help="Embed English subtitles when available.",
    )
    parser.add_argument(
        "--thumbnail",
        action="store_true",
        help="Save thumbnail image alongside each video.",
    )
    parser.add_argument(
        "--no-metadata",
        action="store_true",
        help="Do NOT embed metadata tags.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        dest="list_only",
        help="Print video list and exit (no download).",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch the Tkinter GUI instead of CLI.",
    )

    return parser


# ── Interactive mode ──────────────────────────────────────────────────────────

def interactive_mode() -> argparse.Namespace:
    """Prompt the user for all required inputs."""
    print(f"{Fore.CYAN}── Interactive Mode ──────────────────────────{Style.RESET_ALL}")
    url = input(f"{Fore.WHITE}Enter playlist URL: {Style.RESET_ALL}").strip()

    print(f"\n{Fore.CYAN}Quality options:{Style.RESET_ALL}")
    for key, label in config.QUALITY_OPTIONS.items():
        print(f"  {Fore.YELLOW}{key:<8}{Style.RESET_ALL}  {label}")
    quality = input(f"\n{Fore.WHITE}Choose quality [best]: {Style.RESET_ALL}").strip() or "best"
    if quality not in config.FORMAT_MAP:
        print(f"{Fore.YELLOW}Unknown quality '{quality}', using 'best'.{Style.RESET_ALL}")
        quality = "best"

    mode_raw = input(f"{Fore.WHITE}Mode — (v)ideo or (a)udio [v]: {Style.RESET_ALL}").strip().lower()
    mode = "audio" if mode_raw in ("a", "audio") else "video"

    limit_raw = input(f"{Fore.WHITE}Max videos to download (Enter = all): {Style.RESET_ALL}").strip()
    limit = int(limit_raw) if limit_raw.isdigit() else None

    ns = argparse.Namespace(
        url=url,
        quality=quality,
        mode=mode,
        output=config.DOWNLOADS_DIR,
        limit=limit,
        subtitles=False,
        thumbnail=False,
        no_metadata=False,
        list_only=False,
        gui=False,
    )
    return ns


# ── Main flow ─────────────────────────────────────────────────────────────────

def run_cli(args: argparse.Namespace) -> int:
    banner()

    # Preflight checks
    if args.mode == "audio" or args.quality == "audio":
        if not ffmpeg_available():
            print(
                f"{Fore.YELLOW}⚠  FFmpeg not found.  "
                "Audio conversion may fail.\n"
                "   Install FFmpeg: https://ffmpeg.org/download.html"
                f"{Style.RESET_ALL}"
            )

    # Fetch playlist metadata
    print(f"{Fore.CYAN}Fetching playlist info…{Style.RESET_ALL}")
    svc      = PlaylistService()
    playlist = svc.fetch(args.url)

    if playlist is None:
        print(f"{Fore.RED}✗ Could not fetch playlist. Check the URL and try again.{Style.RESET_ALL}")
        return 1

    print(
        f"\n{Fore.GREEN}✓ Playlist:{Style.RESET_ALL} {playlist.title}"
        f"  {Fore.WHITE}({playlist.count} videos, by {playlist.uploader or 'Unknown'}){Style.RESET_ALL}"
    )

    videos = playlist.videos
    if args.limit:
        videos = videos[: args.limit]

    # Print video list
    print(f"\n{Fore.CYAN}{'#':>3}  {'Duration':>8}  Title{Style.RESET_ALL}")
    print("─" * 70)
    for v in videos:
        print(f"{Fore.YELLOW}{v.index:>3}{Style.RESET_ALL}  {v.duration_str:>8}  {v.title}")

    if args.list_only:
        return 0

    # Confirm download
    total = len(videos)
    mode_label = "MP3 audio" if (args.mode == "audio" or args.quality == "audio") else f"{args.quality} video"
    print(
        f"\n{Fore.WHITE}Ready to download {Fore.YELLOW}{total}{Fore.WHITE} video(s) "
        f"as {Fore.CYAN}{mode_label}{Fore.WHITE} → {args.output}{Style.RESET_ALL}"
    )
    confirm = input(f"{Fore.WHITE}Proceed? [Y/n]: {Style.RESET_ALL}").strip().lower()
    if confirm == "n":
        print(f"{Fore.YELLOW}Aborted.{Style.RESET_ALL}")
        return 0

    # Progress reporting
    completed = {"done": 0, "failed": 0}
    t_start   = time.time()

    def on_done(result) -> None:
        icon  = f"{Fore.GREEN}✓" if result.status == DownloadStatus.DONE else f"{Fore.RED}✗"
        label = "done" if result.status == DownloadStatus.DONE else f"FAILED ({result.error})"
        print(f"  {icon}  [{result.video.index}/{total}] {result.video.title} — {label}{Style.RESET_ALL}")
        if result.status == DownloadStatus.DONE:
            completed["done"] += 1
        else:
            completed["failed"] += 1

    def on_complete(results) -> None:
        elapsed = time.time() - t_start
        size    = format_file_size(get_directory_size(args.output))
        print(f"\n{Fore.GREEN}{'─'*60}")
        print(f"  Download complete in {elapsed:.1f}s")
        print(f"  ✓ {completed['done']} succeeded   ✗ {completed['failed']} failed")
        print(f"  Downloads folder size: {size}")
        print(f"  Output: {args.output}")
        print(f"{'─'*60}{Style.RESET_ALL}")

    # Build request and start
    request = DownloadRequest(
        playlist=playlist,
        quality=args.quality,
        mode=args.mode,
        output_dir=args.output,
        limit=args.limit,
        subtitles=args.subtitles,
        thumbnail=args.thumbnail,
        metadata=not args.no_metadata,
        on_done=on_done,
        on_complete=on_complete,
    )

    downloader = DownloaderService()
    downloader.start(request)

    # Wait for completion (block CLI thread)
    try:
        while downloader.is_running:
            time.sleep(0.2)
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Interrupt received — cancelling…{Style.RESET_ALL}")
        downloader.cancel()
        while downloader.is_running:
            time.sleep(0.2)

    return 0


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args   = parser.parse_args()

    if args.gui:
        # Launch GUI (defined in gui.py)
        try:
            import gui
            gui.run()
        except ImportError:
            print(f"{Fore.RED}GUI module not found.  Falling back to CLI.{Style.RESET_ALL}")
            if not args.url:
                args = interactive_mode()
            sys.exit(run_cli(args))
        return

    if not args.url:
        args = interactive_mode()

    sys.exit(run_cli(args))


if __name__ == "__main__":
    main()

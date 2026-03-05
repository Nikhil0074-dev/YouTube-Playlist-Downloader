"""
config.py - Central configuration for YouTube Playlist Downloader
"""

import os

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR       = os.path.dirname(os.path.abspath(__file__))
DOWNLOADS_DIR  = os.path.join(BASE_DIR, "downloads")
LOGS_DIR       = os.path.join(BASE_DIR, "logs")

os.makedirs(DOWNLOADS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR,      exist_ok=True)

# ── Quality Presets ────────────────────────────────────────────────────────────
QUALITY_OPTIONS = {
    "best":   "Best Available",
    "1080p":  "1080p HD",
    "720p":   "720p HD",
    "480p":   "480p SD",
    "360p":   "360p SD",
    "audio":  "Audio Only (MP3)",
}

# Format strings for yt-dlp
FORMAT_MAP = {
    "best":  "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "1080p": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best[height<=1080]",
    "720p":  "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best[height<=720]",
    "480p":  "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best[height<=480]",
    "360p":  "bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/best[height<=360][ext=mp4]/best[height<=360]",
    "audio": "bestaudio/best",
}

# ── Output Template ────────────────────────────────────────────────────────────
OUTPUT_TEMPLATE = os.path.join(
    DOWNLOADS_DIR,
    "%(playlist_title)s",
    "%(playlist_index)02d - %(title)s.%(ext)s",
)

# ── Audio Settings ─────────────────────────────────────────────────────────────
AUDIO_CODEC   = "mp3"
AUDIO_QUALITY = "192"   # kbps

# ── Download Settings ──────────────────────────────────────────────────────────
MAX_RETRIES         = 3
CONCURRENT_FRAGMENT = 4
RATE_LIMIT          = None     # e.g. "1M" to throttle; None = unlimited
SLEEP_INTERVAL      = 1        # seconds between requests (be polite)

# ── Subtitle / Metadata ────────────────────────────────────────────────────────
WRITE_SUBTITLES       = False
EMBED_SUBTITLES       = False
WRITE_THUMBNAIL       = False
ADD_METADATA          = True
WRITE_DESCRIPTION     = False

# ── Logging ────────────────────────────────────────────────────────────────────
LOG_FILE = os.path.join(LOGS_DIR, "downloader.log")
LOG_LEVEL = "INFO"           # DEBUG | INFO | WARNING | ERROR

# ── App Info ───────────────────────────────────────────────────────────────────
APP_NAME    = "YouTube Playlist Downloader"
APP_VERSION = "1.0.0"
APP_AUTHOR  = "Portfolio Project"

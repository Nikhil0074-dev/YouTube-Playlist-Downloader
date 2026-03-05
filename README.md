#  YouTube Playlist Downloader

A Python-based desktop tool to download entire YouTube playlists as **MP4 video** or **MP3 audio**, with an optional dark-mode GUI.

> ⚠ **Legal Notice**: Only download content you own, content that is copyright-free, or content you have explicit permission to download. Always respect YouTube's [Terms of Service](https://www.youtube.com/t/terms).

---

## Features

-  Download full playlists as MP4 (360p → 1080p → Best)
-  Extract audio as MP3 (192 kbps)
-  Auto-organises files: `downloads/<Playlist Name>/01 - Title.mp4`
-  Fetch & preview video list before downloading
-  Dark-mode Tkinter GUI **or** interactive CLI
-  Cancel mid-download gracefully
-  Detailed logging to `logs/downloader.log`
-  Retry on failure, resume-capable downloads
-  Optional: embed metadata, subtitles, thumbnails

---

## Project Structure

```
YouTubePlaylistDownloader/
│
├── main.py                   ← CLI entry point
├── gui.py                    ← Tkinter dark-mode GUI
├── config.py                 ← All settings in one place
├── requirements.txt
│
├── services/
│   ├── playlist_service.py   ← Fetch playlist metadata
│   ├── downloader_service.py ← Download orchestration (threaded)
│   └── converter_service.py  ← FFmpeg audio conversion helpers
│
├── utils/
│   ├── file_manager.py       ← Path, folder, file utilities
│   ├── logger.py             ← Console + file logging
│   └── progress_bar.py       ← tqdm wrappers + yt-dlp hooks
│
├── downloads/                ← Default output folder
└── logs/                     ← Log files
```

---

## Installation

### 1. Prerequisites

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html) installed and on `PATH` (required for MP3 conversion)

```bash
# Verify
python --version
ffmpeg -version
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

---

## Usage

### GUI (recommended)

```bash
python gui.py
# or
python main.py --gui
```

1. Paste a YouTube playlist URL
2. Click **Fetch Info** to preview the video list
3. Choose quality and mode (Video / Audio)
4. Click **⬇ Download Playlist**

### CLI — interactive mode

```bash
python main.py
```

### CLI — direct arguments

```bash
# Download best quality video
python main.py "https://www.youtube.com/playlist?list=XXXXXX"

# Download as MP3
python main.py "https://..." --mode audio

# 720p, first 5 videos only
python main.py "https://..." -q 720p -l 5

# List videos without downloading
python main.py "https://..." --list

# All options
python main.py --help
```

### CLI options

| Flag | Description |
|------|-------------|
| `url` | Playlist URL (positional) |
| `-q, --quality` | `best` `1080p` `720p` `480p` `360p` `audio` |
| `-m, --mode` | `video` (MP4) or `audio` (MP3) |
| `-o, --output` | Output directory |
| `-l, --limit N` | Download first N videos only |
| `--subtitles` | Embed English subtitles |
| `--thumbnail` | Save thumbnail image |
| `--no-metadata` | Skip metadata embedding |
| `--list` | Preview video list, no download |
| `--gui` | Launch GUI |

---

## Configuration

Edit `config.py` to customise defaults:

```python
AUDIO_QUALITY = "320"      # MP3 bitrate
RATE_LIMIT    = "2M"       # Throttle (None = unlimited)
SLEEP_INTERVAL = 2         # Polite delay between requests
```

---

## Architecture

```
User Input
   ↓
CLI (main.py) / GUI (gui.py)
   ↓
PlaylistService        ← fetches metadata via yt-dlp flat extraction
   ↓
DownloaderService      ← background thread, per-video yt-dlp calls
   ↓
ConverterService       ← optional FFmpeg post-processing
   ↓
utils/file_manager     ← organised folder structure
```

---

## Tech Stack

| Library | Purpose |
|---------|---------|
| `yt-dlp` | YouTube extraction engine |
| `tqdm` | CLI progress bars |
| `colorama` | Coloured terminal output |
| `tkinter` | Built-in GUI framework |
| `ffmpeg` | Audio conversion (system tool) |

---

## Educational Value

This project demonstrates:

- **API integration** — yt-dlp as a programmable library
- **Multithreading** — non-blocking downloads with `threading.Thread`
- **GUI development** — custom dark-mode Tkinter interface
- **Service architecture** — clean separation of concerns
- **File system automation** — dynamic folder creation, path sanitisation
- **Error handling** — retries, cancellation, graceful degradation
- **CLI design** — argparse with interactive fallback
- **Logging** — structured dual-output (console + file)

---

## License

For educational and portfolio use only.  
Respect copyright and platform terms of service.

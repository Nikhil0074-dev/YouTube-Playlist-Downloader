"""
services/converter_service.py - Post-download conversion helpers
"""

from __future__ import annotations

import os
import subprocess
import shutil
from typing import Optional
from utils.logger import log


def ffmpeg_available() -> bool:
    """Return True if ffmpeg is installed and on PATH."""
    return shutil.which("ffmpeg") is not None


def convert_to_mp3(
    input_path: str,
    output_path: Optional[str] = None,
    bitrate: str = "192k",
    remove_original: bool = False,
) -> Optional[str]:
    """
    Convert *input_path* to MP3 using ffmpeg.

    Parameters
    ----------
    input_path      : Path to source audio/video file.
    output_path     : Destination path.  Defaults to same dir with .mp3 ext.
    bitrate         : Target bitrate string, e.g. ``"192k"``.
    remove_original : Delete the source file after successful conversion.

    Returns
    -------
    The output path on success, or ``None`` on failure.
    """
    if not ffmpeg_available():
        log.error("ffmpeg is not installed or not on PATH.")
        return None

    if not os.path.isfile(input_path):
        log.error(f"Input file not found: {input_path}")
        return None

    if output_path is None:
        base, _ = os.path.splitext(input_path)
        output_path = base + ".mp3"

    cmd = [
        "ffmpeg",
        "-y",                   # overwrite without prompt
        "-i", input_path,
        "-vn",                  # no video stream
        "-ab", bitrate,
        "-ar", "44100",
        "-ac", "2",
        output_path,
    ]

    log.info(f"Converting: {os.path.basename(input_path)} → {os.path.basename(output_path)}")

    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=600,        # 10-minute safety cap
        )
        if result.returncode != 0:
            log.error(f"ffmpeg error: {result.stderr.decode(errors='replace')[-500:]}")
            return None
    except subprocess.TimeoutExpired:
        log.error("ffmpeg timed out.")
        return None
    except FileNotFoundError:
        log.error("ffmpeg executable not found.")
        return None

    if remove_original and os.path.isfile(output_path):
        try:
            os.remove(input_path)
            log.debug(f"Removed original: {input_path}")
        except OSError as exc:
            log.warning(f"Could not remove original: {exc}")

    log.info(f"Conversion complete → {output_path}")
    return output_path


def extract_audio_batch(
    directory: str,
    extensions: tuple[str, ...] = (".mp4", ".webm", ".mkv"),
    bitrate: str = "192k",
    remove_originals: bool = False,
) -> list[str]:
    """
    Batch-convert all video files in *directory* to MP3.

    Returns a list of successfully created MP3 paths.
    """
    converted: list[str] = []

    if not os.path.isdir(directory):
        log.error(f"Directory not found: {directory}")
        return converted

    for fname in sorted(os.listdir(directory)):
        if not any(fname.lower().endswith(ext) for ext in extensions):
            continue
        src  = os.path.join(directory, fname)
        dest = convert_to_mp3(src, bitrate=bitrate, remove_original=remove_originals)
        if dest:
            converted.append(dest)

    log.info(f"Batch conversion done: {len(converted)} file(s) converted.")
    return converted

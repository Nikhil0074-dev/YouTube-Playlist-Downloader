"""
utils/file_manager.py - File system helpers
"""

import os
import re
import shutil
from pathlib import Path
from typing import List, Optional
from utils.logger import log


# Characters that are illegal in directory/file names on most OSes
_ILLEGAL_CHARS = r'[<>:"/\\|?*\x00-\x1f]'


def sanitize_filename(name: str, max_length: int = 200) -> str:
    """Remove or replace characters that are not safe in file/folder names."""
    sanitized = re.sub(_ILLEGAL_CHARS, "_", name)
    sanitized = sanitized.strip(". ")     # leading/trailing dots & spaces
    sanitized = sanitized[:max_length]
    return sanitized or "Untitled"


def ensure_dir(path: str) -> str:
    """Create directory (including parents) if it does not exist."""
    os.makedirs(path, exist_ok=True)
    log.debug(f"Directory ensured: {path}")
    return path


def get_playlist_dir(playlist_title: str, base_dir: str) -> str:
    """Return (and create) the folder for a given playlist."""
    folder_name = sanitize_filename(playlist_title)
    full_path    = os.path.join(base_dir, folder_name)
    return ensure_dir(full_path)


def list_downloaded_files(directory: str) -> List[str]:
    """Return sorted list of files in a directory (non-recursive)."""
    if not os.path.isdir(directory):
        return []
    files = sorted(
        f for f in os.listdir(directory)
        if os.path.isfile(os.path.join(directory, f))
    )
    return files


def get_directory_size(directory: str) -> int:
    """Return total size of all files in a directory tree (bytes)."""
    total = 0
    for dirpath, _, filenames in os.walk(directory):
        for fname in filenames:
            fp = os.path.join(dirpath, fname)
            if os.path.isfile(fp):
                total += os.path.getsize(fp)
    return total


def format_file_size(size_bytes: int) -> str:
    """Human-readable file size string."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def delete_file(filepath: str) -> bool:
    """Delete a single file safely."""
    try:
        if os.path.isfile(filepath):
            os.remove(filepath)
            log.info(f"Deleted: {filepath}")
            return True
    except OSError as exc:
        log.error(f"Could not delete {filepath}: {exc}")
    return False


def move_file(src: str, dest_dir: str) -> Optional[str]:
    """Move a file to dest_dir, returning the new path or None on failure."""
    try:
        ensure_dir(dest_dir)
        dest_path = os.path.join(dest_dir, os.path.basename(src))
        shutil.move(src, dest_path)
        log.info(f"Moved {src} → {dest_path}")
        return dest_path
    except OSError as exc:
        log.error(f"Could not move {src} to {dest_dir}: {exc}")
        return None

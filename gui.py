"""
gui.py - Dark-mode Tkinter GUI for YouTube Playlist Downloader
"""

from __future__ import annotations

import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional

import config
from services.playlist_service   import PlaylistService, PlaylistInfo
from services.downloader_service import DownloaderService, DownloadRequest, DownloadStatus
from services.converter_service  import ffmpeg_available
from utils.file_manager          import format_file_size, get_directory_size
from utils.logger                import log


# ── Colour palette ─────────────────────────────────────────────────────────────
BG       = "#0d0d0d"
SURFACE  = "#1a1a1a"
BORDER   = "#2a2a2a"
ACCENT   = "#ff0000"
ACCENT2  = "#ff4444"
FG       = "#f0f0f0"
FG_DIM   = "#888888"
FG_MID   = "#cccccc"
SUCCESS  = "#00cc66"
WARNING  = "#ffaa00"
ERROR    = "#ff4444"
PROGRESS = "#ff2222"


class App(tk.Tk):
    """Main application window."""

    # ── construction ──────────────────────────────────────────────────────────

    def __init__(self) -> None:
        super().__init__()
        self.title(f"▶  {config.APP_NAME}  v{config.APP_VERSION}")
        self.geometry("880x720")
        self.minsize(780, 600)
        self.configure(bg=BG)
        self.resizable(True, True)

        # Services
        self._playlist_svc  = PlaylistService()
        self._downloader     = DownloaderService()
        self._playlist:       Optional[PlaylistInfo] = None

        # State
        self._total_videos   = 0
        self._done_count     = 0
        self._fail_count     = 0

        self._style_ttk()
        self._build_ui()

    # ── ttk theme ─────────────────────────────────────────────────────────────

    def _style_ttk(self) -> None:
        s = ttk.Style(self)
        s.theme_use("default")

        s.configure("TFrame",       background=BG)
        s.configure("Card.TFrame",  background=SURFACE)
        s.configure("TLabel",       background=BG, foreground=FG,
                    font=("Segoe UI", 10))
        s.configure("Card.TLabel",  background=SURFACE, foreground=FG,
                    font=("Segoe UI", 10))
        s.configure("Title.TLabel", background=BG, foreground=ACCENT,
                    font=("Segoe UI", 22, "bold"))
        s.configure("Sub.TLabel",   background=BG, foreground=FG_DIM,
                    font=("Segoe UI", 9))
        s.configure("Head.TLabel",  background=SURFACE, foreground=ACCENT,
                    font=("Segoe UI", 11, "bold"))
        s.configure("Status.TLabel",background=BG, foreground=FG_DIM,
                    font=("Segoe UI", 9))
        s.configure("TCombobox",    fieldbackground=SURFACE, background=SURFACE,
                    foreground=FG, arrowcolor=ACCENT,
                    selectbackground=SURFACE, selectforeground=FG)
        s.map("TCombobox",
              fieldbackground=[("readonly", SURFACE)],
              foreground=[("readonly", FG)],
              selectbackground=[("readonly", SURFACE)],
              selectforeground=[("readonly", FG)])
        s.configure("TCheckbutton", background=SURFACE, foreground=FG_MID,
                    font=("Segoe UI", 9))
        s.map("TCheckbutton",
              background=[("active", SURFACE), ("!active", SURFACE)],
              indicatorcolor=[("selected", ACCENT), ("!selected", BORDER)])
        s.configure("Horizontal.TProgressbar",
                    troughcolor=BORDER, background=PROGRESS,
                    thickness=6)

    # ── UI layout ─────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root_pad = dict(padx=24, pady=0)

        # ── Header ────────────────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x", padx=24, pady=(20, 4))

        tk.Label(hdr, text="▶", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 24, "bold")).pack(side="left")
        tk.Label(hdr, text="  YouTube Playlist Downloader", bg=BG, fg=FG,
                 font=("Segoe UI", 18, "bold")).pack(side="left")
        tk.Label(hdr, text=f"v{config.APP_VERSION}", bg=BG, fg=FG_DIM,
                 font=("Segoe UI", 9)).pack(side="left", padx=(8, 0), pady=(6, 0))

        tk.Frame(self, bg=ACCENT, height=2).pack(fill="x", padx=24, pady=(8, 16))

        # ── URL card ──────────────────────────────────────────────────────────
        url_card = self._card("Playlist URL")

        url_row = tk.Frame(url_card, bg=SURFACE)
        url_row.pack(fill="x", padx=16, pady=(0, 12))

        self._url_var = tk.StringVar()
        url_entry = tk.Entry(
            url_row,
            textvariable=self._url_var,
            bg=BORDER, fg=FG, insertbackground=FG,
            relief="flat", font=("Consolas", 10),
            bd=0, highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=ACCENT,
        )
        url_entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        url_entry.bind("<Return>", lambda _: self._fetch_playlist())

        self._fetch_btn = self._red_button(url_row, "Fetch Info", self._fetch_playlist)
        self._fetch_btn.pack(side="left")

        # ── Options card ──────────────────────────────────────────────────────
        opt_card = self._card("Download Options")
        opt_inner = tk.Frame(opt_card, bg=SURFACE)
        opt_inner.pack(fill="x", padx=16, pady=(0, 12))
        opt_inner.columnconfigure(1, weight=1)
        opt_inner.columnconfigure(3, weight=1)

        # Quality
        self._lbl(opt_inner, "Quality:", col=0)
        self._quality_var = tk.StringVar(value="best")
        quality_cb = ttk.Combobox(
            opt_inner,
            textvariable=self._quality_var,
            values=list(config.QUALITY_OPTIONS.values()),
            state="readonly", width=22,
        )
        quality_cb.current(0)
        quality_cb.grid(row=0, column=1, sticky="w", padx=(0, 32))

        # Mode
        self._lbl(opt_inner, "Mode:", col=2)
        self._mode_var = tk.StringVar(value="Video")
        mode_cb = ttk.Combobox(
            opt_inner,
            textvariable=self._mode_var,
            values=["Video (MP4)", "Audio Only (MP3)"],
            state="readonly", width=18,
        )
        mode_cb.current(0)
        mode_cb.grid(row=0, column=3, sticky="w")

        # Limit
        self._lbl(opt_inner, "Max Videos:", col=0, row=1)
        self._limit_var = tk.StringVar(value="")
        tk.Entry(
            opt_inner, textvariable=self._limit_var,
            bg=BORDER, fg=FG, insertbackground=FG,
            relief="flat", font=("Segoe UI", 10), width=8,
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT, bd=0,
        ).grid(row=1, column=1, sticky="w", ipady=5, padx=(0, 32), pady=(8, 0))
        tk.Label(opt_inner, text="(blank = all)", bg=SURFACE, fg=FG_DIM,
                 font=("Segoe UI", 8)).grid(row=1, column=1, sticky="sw",
                                             padx=(80, 0), pady=(8, 0))

        # Output dir
        self._lbl(opt_inner, "Save To:", col=2, row=1)
        out_frame = tk.Frame(opt_inner, bg=SURFACE)
        out_frame.grid(row=1, column=3, sticky="w", pady=(8, 0))

        self._out_var = tk.StringVar(value=config.DOWNLOADS_DIR)
        tk.Entry(
            out_frame, textvariable=self._out_var,
            bg=BORDER, fg=FG, insertbackground=FG,
            relief="flat", font=("Segoe UI", 9), width=20,
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT, bd=0,
        ).pack(side="left", ipady=5, padx=(0, 6))
        tk.Button(
            out_frame, text="…", bg=BORDER, fg=FG_DIM,
            relief="flat", font=("Segoe UI", 9), cursor="hand2",
            activebackground=SURFACE, activeforeground=FG,
            command=self._browse_dir,
        ).pack(side="left")

        # Extras checkboxes
        chk_frame = tk.Frame(opt_card, bg=SURFACE)
        chk_frame.pack(fill="x", padx=16, pady=(0, 14))

        self._sub_var  = tk.BooleanVar(value=False)
        self._meta_var = tk.BooleanVar(value=True)
        self._thumb_var= tk.BooleanVar(value=False)

        for text, var in [
            ("Embed Subtitles",  self._sub_var),
            ("Embed Metadata",   self._meta_var),
            ("Save Thumbnail",   self._thumb_var),
        ]:
            ttk.Checkbutton(chk_frame, text=text, variable=var).pack(
                side="left", padx=(0, 20)
            )

        # ── Playlist info card ────────────────────────────────────────────────
        pl_card = self._card("Playlist Info")

        self._pl_title_var = tk.StringVar(value="— paste a URL above and click Fetch Info —")
        tk.Label(pl_card, textvariable=self._pl_title_var,
                 bg=SURFACE, fg=FG_MID,
                 font=("Segoe UI", 10, "italic"),
                 anchor="w").pack(fill="x", padx=16, pady=(0, 6))

        # Video list
        list_frame = tk.Frame(pl_card, bg=SURFACE)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self._tree = ttk.Treeview(
            list_frame,
            columns=("index", "title", "duration"),
            show="headings",
            height=8,
            selectmode="none",
        )
        self._tree.heading("index",    text="#")
        self._tree.heading("title",    text="Title")
        self._tree.heading("duration", text="Duration")
        self._tree.column("index",    width=40,  anchor="center", stretch=False)
        self._tree.column("title",    width=500, anchor="w")
        self._tree.column("duration", width=80,  anchor="center", stretch=False)

        style = ttk.Style()
        style.configure("Treeview",
                         background=BORDER, fieldbackground=BORDER,
                         foreground=FG, font=("Segoe UI", 9),
                         rowheight=22)
        style.configure("Treeview.Heading",
                         background=SURFACE, foreground=ACCENT,
                         font=("Segoe UI", 9, "bold"), relief="flat")
        style.map("Treeview",
                  background=[("selected", "#333333")],
                  foreground=[("selected", FG)])

        vsb = ttk.Scrollbar(list_frame, orient="vertical",   command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        # ── Progress / action bar ─────────────────────────────────────────────
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=24, pady=(8, 20))

        # Progress bar
        prog_frame = tk.Frame(bottom, bg=BG)
        prog_frame.pack(fill="x", pady=(0, 6))

        self._prog_var = tk.DoubleVar(value=0)
        self._prog_bar = ttk.Progressbar(
            prog_frame,
            variable=self._prog_var,
            maximum=100,
            style="Horizontal.TProgressbar",
        )
        self._prog_bar.pack(fill="x")

        # Status + buttons
        action_row = tk.Frame(bottom, bg=BG)
        action_row.pack(fill="x")

        self._status_var = tk.StringVar(value="Ready.")
        self._status_lbl = tk.Label(
            action_row, textvariable=self._status_var,
            bg=BG, fg=FG_DIM, font=("Segoe UI", 9), anchor="w",
        )
        self._status_lbl.pack(side="left", expand=True, fill="x")

        self._cancel_btn = tk.Button(
            action_row, text="Cancel",
            bg=BORDER, fg=FG_DIM,
            relief="flat", font=("Segoe UI", 10),
            padx=18, pady=7, cursor="hand2",
            activebackground="#333", activeforeground=FG,
            command=self._cancel,
            state="disabled",
        )
        self._cancel_btn.pack(side="right", padx=(8, 0))

        self._dl_btn = self._red_button(action_row, "⬇  Download Playlist", self._start_download)
        self._dl_btn.pack(side="right")

    # ── widget factory helpers ────────────────────────────────────────────────

    def _card(self, title: str) -> tk.Frame:
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="x", padx=24, pady=(0, 10))

        tk.Label(outer, text=title.upper(),
                 bg=BG, fg=ACCENT,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 4))

        card = tk.Frame(outer, bg=SURFACE, bd=0,
                        highlightthickness=1, highlightbackground=BORDER)
        card.pack(fill="both", expand=True)

        card.pack_propagate(True)
        tk.Frame(card, bg=SURFACE, height=10).pack()  # top padding
        return card

    @staticmethod
    def _red_button(parent, text: str, cmd) -> tk.Button:
        return tk.Button(
            parent, text=text, command=cmd,
            bg=ACCENT, fg="white",
            activebackground=ACCENT2, activeforeground="white",
            relief="flat", font=("Segoe UI", 10, "bold"),
            padx=18, pady=7, cursor="hand2", bd=0,
        )

    @staticmethod
    def _lbl(parent, text: str, col: int, row: int = 0) -> None:
        tk.Label(parent, text=text, bg=SURFACE, fg=FG_DIM,
                 font=("Segoe UI", 9)).grid(
            row=row, column=col, sticky="w",
            padx=(0, 6), pady=(0, 0) if row == 0 else (8, 0))

    # ── actions ───────────────────────────────────────────────────────────────

    def _browse_dir(self) -> None:
        path = filedialog.askdirectory(initialdir=self._out_var.get())
        if path:
            self._out_var.set(path)

    def _fetch_playlist(self) -> None:
        url = self._url_var.get().strip()
        if not url:
            messagebox.showwarning("No URL", "Please paste a playlist URL first.")
            return

        self._set_status("Fetching playlist info…", FG_DIM)
        self._fetch_btn.config(state="disabled", text="Fetching…")
        self._clear_tree()

        def worker():
            playlist = self._playlist_svc.fetch(url)
            self.after(0, lambda: self._on_playlist_fetched(playlist))

        threading.Thread(target=worker, daemon=True).start()

    def _on_playlist_fetched(self, playlist: Optional[PlaylistInfo]) -> None:
        self._fetch_btn.config(state="normal", text="Fetch Info")
        if playlist is None:
            self._set_status("✗ Failed to fetch playlist.", ERROR)
            messagebox.showerror("Error", "Could not fetch playlist.\nCheck the URL and your connection.")
            return

        self._playlist = playlist
        self._pl_title_var.set(
            f"{playlist.title}   ·   {playlist.count} videos   ·   {playlist.uploader or 'Unknown'}"
        )
        self._populate_tree(playlist)
        self._set_status(f"Fetched {playlist.count} videos. Ready to download.", SUCCESS)

    def _populate_tree(self, playlist: PlaylistInfo) -> None:
        self._clear_tree()
        for v in playlist.videos:
            self._tree.insert("", "end", values=(v.index, v.title, v.duration_str))

    def _clear_tree(self) -> None:
        for row in self._tree.get_children():
            self._tree.delete(row)

    def _start_download(self) -> None:
        if self._playlist is None:
            messagebox.showinfo("No Playlist", "Please fetch a playlist first.")
            return
        if self._downloader.is_running:
            messagebox.showinfo("In Progress", "A download is already in progress.")
            return

        # Parse options
        quality_label = self._quality_var.get()
        quality_key   = next(
            (k for k, v in config.QUALITY_OPTIONS.items() if v == quality_label),
            "best",
        )
        mode      = "audio" if "Audio" in self._mode_var.get() else "video"
        limit_raw = self._limit_var.get().strip()
        limit     = int(limit_raw) if limit_raw.isdigit() else None
        out_dir   = self._out_var.get() or config.DOWNLOADS_DIR

        if mode == "audio" and not ffmpeg_available():
            messagebox.showwarning(
                "FFmpeg Missing",
                "FFmpeg is required for MP3 conversion but was not found.\n\n"
                "Install FFmpeg from https://ffmpeg.org/download.html\n"
                "and ensure it is on your system PATH.",
            )
            return

        total = min(limit, self._playlist.count) if limit else self._playlist.count
        self._total_videos = total
        self._done_count   = 0
        self._fail_count   = 0

        self._prog_var.set(0)
        self._dl_btn.config(state="disabled")
        self._cancel_btn.config(state="normal")
        self._set_status(f"Downloading 0 / {total}…", FG_DIM)

        request = DownloadRequest(
            playlist=self._playlist,
            quality=quality_key,
            mode=mode,
            output_dir=out_dir,
            limit=limit,
            subtitles=self._sub_var.get(),
            thumbnail=self._thumb_var.get(),
            metadata=self._meta_var.get(),
            on_done=self._on_video_done,
            on_complete=self._on_complete,
        )
        self._downloader.start(request)

    def _on_video_done(self, result) -> None:
        """Called from download thread – must schedule GUI updates via after()."""
        def _update():
            if result.status == DownloadStatus.DONE:
                self._done_count += 1
            else:
                self._fail_count += 1

            done_total = self._done_count + self._fail_count
            pct = done_total / self._total_videos * 100 if self._total_videos else 0
            self._prog_var.set(pct)

            status_txt = (
                f"Downloading {done_total} / {self._total_videos}"
                + (f"   ✗ {self._fail_count} failed" if self._fail_count else "")
            )
            self._set_status(status_txt, FG_DIM)

        self.after(0, _update)

    def _on_complete(self, results) -> None:
        def _update():
            self._prog_var.set(100)
            size = format_file_size(get_directory_size(self._out_var.get()))
            self._set_status(
                f"✓ Complete — {self._done_count} downloaded, "
                f"{self._fail_count} failed · {size} total",
                SUCCESS if not self._fail_count else WARNING,
            )
            self._dl_btn.config(state="normal")
            self._cancel_btn.config(state="disabled")
            messagebox.showinfo(
                "Download Complete",
                f"Finished!\n\n"
                f"✓ {self._done_count} videos downloaded\n"
                f"✗ {self._fail_count} failed\n\n"
                f"Saved to: {self._out_var.get()}",
            )

        self.after(0, _update)

    def _cancel(self) -> None:
        self._downloader.cancel()
        self._set_status("Cancellation requested…", WARNING)
        self._cancel_btn.config(state="disabled")

    def _set_status(self, text: str, colour: str = FG_DIM) -> None:
        self._status_var.set(text)
        self._status_lbl.config(fg=colour)


# ── Entry point ───────────────────────────────────────────────────────────────

def run() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    run()

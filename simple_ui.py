#!/usr/bin/env python
"""Minimal desktop UI for download_videos.py."""

from __future__ import annotations

import queue
import subprocess
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


class DownloaderUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Video Downloader UI")
        self.root.geometry("980x720")

        self.process: subprocess.Popen[str] | None = None
        self.log_queue: queue.Queue[str | tuple[str, int]] = queue.Queue()

        self.script_path = Path(__file__).with_name("download_videos.py")

        self.mode_var = tk.StringVar(value="human")
        self.outdir_var = tk.StringVar(value="downloads")
        self.input_file_var = tk.StringVar(value="")
        self.max_height_var = tk.StringVar(value="")
        self.sub_langs_var = tk.StringVar(value="en-US,en,en-orig")
        self.impersonate_var = tk.StringVar(value="chrome-136")
        self.retries_var = tk.StringVar(value="15")
        self.retry_sleep_var = tk.StringVar(value="http:exp=1:30")
        self.sleep_requests_var = tk.StringVar(value="1.5")
        self.sleep_subtitles_var = tk.StringVar(value="2")
        self.proxy_var = tk.StringVar(value="")

        self.playlist_var = tk.BooleanVar(value=False)
        self.no_auto_subs_var = tk.BooleanVar(value=False)
        self.overwrite_if_better_var = tk.BooleanVar(value=True)
        self.overwrite_var = tk.BooleanVar(value=False)
        self.audio_only_var = tk.BooleanVar(value=False)
        self.skip_download_var = tk.BooleanVar(value=False)
        self.metadata_var = tk.BooleanVar(value=False)
        self.subs_var = tk.BooleanVar(value=False)

        self._build_widgets()
        self._poll_log_queue()

    def _build_widgets(self) -> None:
        root_frame = ttk.Frame(self.root, padding=10)
        root_frame.pack(fill=tk.BOTH, expand=True)

        urls_box = ttk.LabelFrame(root_frame, text="URLs (one per line)")
        urls_box.pack(fill=tk.BOTH, expand=False, pady=(0, 10))

        self.urls_text = tk.Text(urls_box, height=7, wrap="word")
        self.urls_text.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        file_row = ttk.Frame(root_frame)
        file_row.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(file_row, text="Input file:").pack(side=tk.LEFT)
        ttk.Entry(file_row, textvariable=self.input_file_var).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=6
        )
        ttk.Button(file_row, text="Browse", command=self._choose_input_file).pack(side=tk.LEFT)

        basic_box = ttk.LabelFrame(root_frame, text="Basic")
        basic_box.pack(fill=tk.X, expand=False, pady=(0, 10))

        ttk.Label(basic_box, text="Mode").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(
            basic_box, textvariable=self.mode_var, values=("human", "ai"), state="readonly", width=10
        ).grid(row=0, column=1, sticky="w", pady=6)

        ttk.Label(basic_box, text="Outdir").grid(row=0, column=2, sticky="w", padx=8, pady=6)
        ttk.Entry(basic_box, textvariable=self.outdir_var, width=28).grid(
            row=0, column=3, sticky="we", pady=6
        )

        ttk.Label(basic_box, text="Max height").grid(
            row=1, column=0, sticky="w", padx=8, pady=6
        )
        ttk.Entry(basic_box, textvariable=self.max_height_var, width=12).grid(
            row=1, column=1, sticky="w", pady=6
        )

        ttk.Label(basic_box, text="Sub langs").grid(row=1, column=2, sticky="w", padx=8, pady=6)
        ttk.Entry(basic_box, textvariable=self.sub_langs_var, width=28).grid(
            row=1, column=3, sticky="we", pady=6
        )

        checks_row_1 = ttk.Frame(basic_box)
        checks_row_1.grid(row=2, column=0, columnspan=4, sticky="w", padx=8, pady=(0, 6))
        ttk.Checkbutton(
            checks_row_1, text="overwrite-if-better", variable=self.overwrite_if_better_var
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(checks_row_1, text="overwrite", variable=self.overwrite_var).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Checkbutton(checks_row_1, text="playlist", variable=self.playlist_var).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Checkbutton(checks_row_1, text="no-auto-subs", variable=self.no_auto_subs_var).pack(
            side=tk.LEFT
        )

        checks_row_2 = ttk.Frame(basic_box)
        checks_row_2.grid(row=3, column=0, columnspan=4, sticky="w", padx=8, pady=(0, 8))
        ttk.Checkbutton(checks_row_2, text="audio-only", variable=self.audio_only_var).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Checkbutton(checks_row_2, text="skip-download", variable=self.skip_download_var).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Checkbutton(checks_row_2, text="subs", variable=self.subs_var).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Checkbutton(checks_row_2, text="metadata", variable=self.metadata_var).pack(side=tk.LEFT)

        basic_box.grid_columnconfigure(3, weight=1)

        adv_box = ttk.LabelFrame(root_frame, text="Network / Retry")
        adv_box.pack(fill=tk.X, expand=False, pady=(0, 10))

        ttk.Label(adv_box, text="Impersonate").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Entry(adv_box, textvariable=self.impersonate_var, width=16).grid(
            row=0, column=1, sticky="w", pady=6
        )
        ttk.Label(adv_box, text="Retries").grid(row=0, column=2, sticky="w", padx=8, pady=6)
        ttk.Entry(adv_box, textvariable=self.retries_var, width=8).grid(
            row=0, column=3, sticky="w", pady=6
        )
        ttk.Label(adv_box, text="Retry sleep").grid(row=0, column=4, sticky="w", padx=8, pady=6)
        ttk.Entry(adv_box, textvariable=self.retry_sleep_var, width=16).grid(
            row=0, column=5, sticky="w", pady=6
        )

        ttk.Label(adv_box, text="Sleep requests").grid(
            row=1, column=0, sticky="w", padx=8, pady=6
        )
        ttk.Entry(adv_box, textvariable=self.sleep_requests_var, width=8).grid(
            row=1, column=1, sticky="w", pady=6
        )
        ttk.Label(adv_box, text="Sleep subtitles").grid(
            row=1, column=2, sticky="w", padx=8, pady=6
        )
        ttk.Entry(adv_box, textvariable=self.sleep_subtitles_var, width=8).grid(
            row=1, column=3, sticky="w", pady=6
        )
        ttk.Label(adv_box, text="Proxy").grid(row=1, column=4, sticky="w", padx=8, pady=6)
        ttk.Entry(adv_box, textvariable=self.proxy_var, width=16).grid(
            row=1, column=5, sticky="w", pady=6
        )

        button_row = ttk.Frame(root_frame)
        button_row.pack(fill=tk.X, pady=(0, 10))
        self.start_btn = ttk.Button(button_row, text="Start", command=self.start_download)
        self.start_btn.pack(side=tk.LEFT)
        self.stop_btn = ttk.Button(button_row, text="Stop", command=self.stop_download, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=8)
        ttk.Button(button_row, text="Clear log", command=self.clear_log).pack(side=tk.LEFT)

        self.status_var = tk.StringVar(value="Idle")
        ttk.Label(button_row, textvariable=self.status_var).pack(side=tk.RIGHT)

        log_box = ttk.LabelFrame(root_frame, text="Log")
        log_box.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(log_box, wrap="word")
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0), pady=8)
        scroll = ttk.Scrollbar(log_box, orient=tk.VERTICAL, command=self.log_text.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 8), pady=8)
        self.log_text.configure(yscrollcommand=scroll.set)

    def _choose_input_file(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Select URL file",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if file_path:
            self.input_file_var.set(file_path)

    def _append_log(self, line: str) -> None:
        self.log_text.insert(tk.END, line.rstrip("\n") + "\n")
        self.log_text.see(tk.END)

    def clear_log(self) -> None:
        self.log_text.delete("1.0", tk.END)

    def _collect_urls(self) -> list[str]:
        raw = self.urls_text.get("1.0", tk.END)
        return [line.strip() for line in raw.splitlines() if line.strip()]

    def _build_command(self) -> list[str]:
        if self.overwrite_var.get() and self.overwrite_if_better_var.get():
            raise ValueError("overwrite and overwrite-if-better cannot both be enabled.")
        if self.audio_only_var.get() and self.skip_download_var.get():
            raise ValueError("audio-only cannot be used with skip-download.")

        urls = self._collect_urls()
        input_file = self.input_file_var.get().strip()
        if not urls and not input_file:
            raise ValueError("Provide at least one URL or choose an input file.")

        cmd = [sys.executable, str(self.script_path)]
        cmd.extend(urls)

        if input_file:
            cmd += ["-i", input_file]

        cmd += ["--mode", self.mode_var.get()]

        outdir = self.outdir_var.get().strip()
        if outdir:
            cmd += ["-o", outdir]

        max_height = self.max_height_var.get().strip()
        if max_height:
            cmd += ["--max-height", max_height]

        sub_langs = self.sub_langs_var.get().strip()
        if sub_langs:
            cmd += ["--sub-langs", sub_langs]

        impersonate = self.impersonate_var.get().strip()
        if impersonate:
            cmd += ["--impersonate", impersonate]

        retries = self.retries_var.get().strip()
        if retries:
            cmd += ["--retries", retries]

        retry_sleep = self.retry_sleep_var.get().strip()
        if retry_sleep:
            cmd += ["--retry-sleep", retry_sleep]

        sleep_requests = self.sleep_requests_var.get().strip()
        if sleep_requests:
            cmd += ["--sleep-requests", sleep_requests]

        sleep_subtitles = self.sleep_subtitles_var.get().strip()
        if sleep_subtitles:
            cmd += ["--sleep-subtitles", sleep_subtitles]

        proxy = self.proxy_var.get().strip()
        if proxy:
            cmd += ["--proxy", proxy]

        if self.playlist_var.get():
            cmd.append("--playlist")
        if self.no_auto_subs_var.get():
            cmd.append("--no-auto-subs")
        if self.overwrite_if_better_var.get():
            cmd.append("--overwrite-if-better")
        if self.overwrite_var.get():
            cmd.append("--overwrite")
        if self.audio_only_var.get():
            cmd.append("--audio-only")
        if self.skip_download_var.get():
            cmd.append("--skip-download")
        if self.metadata_var.get():
            cmd.append("--metadata")
        if self.subs_var.get():
            cmd.append("--subs")

        return cmd

    def _set_running(self, running: bool) -> None:
        self.start_btn.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.stop_btn.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.status_var.set("Running..." if running else "Idle")

    def start_download(self) -> None:
        if self.process and self.process.poll() is None:
            return
        try:
            cmd = self._build_command()
        except ValueError as exc:
            messagebox.showerror("Invalid config", str(exc))
            return

        self._append_log("[info] running: " + " ".join(cmd))
        self._set_running(True)
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        thread = threading.Thread(target=self._reader_thread, daemon=True)
        thread.start()

    def _reader_thread(self) -> None:
        if not self.process or not self.process.stdout:
            return
        for line in self.process.stdout:
            self.log_queue.put(line)
        return_code = self.process.wait()
        self.log_queue.put(("__DONE__", return_code))

    def _poll_log_queue(self) -> None:
        try:
            while True:
                item = self.log_queue.get_nowait()
                if isinstance(item, tuple) and item[0] == "__DONE__":
                    self._append_log(f"[info] finished with code {item[1]}")
                    self._set_running(False)
                else:
                    self._append_log(str(item))
        except queue.Empty:
            pass
        self.root.after(100, self._poll_log_queue)

    def stop_download(self) -> None:
        if self.process and self.process.poll() is None:
            self._append_log("[warn] stopping process...")
            self.process.terminate()


def main() -> int:
    root = tk.Tk()
    DownloaderUI(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

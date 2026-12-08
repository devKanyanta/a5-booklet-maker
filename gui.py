#!/usr/bin/env python3
"""Simple window for the A6 booklet maker (this is what the .exe runs)."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from booklet import INSTRUCTIONS, make_booklet

APP_NAME = "A6 Booklet Maker"


def open_folder(path: Path):
    """Open a folder in the system file manager."""
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class App(ttk.Frame):
    def __init__(self, root: tk.Tk):
        super().__init__(root, padding=12)
        self.root = root
        self.files: list[Path] = []
        self.last_out: Path | None = None

        self.out_dir = tk.StringVar(value="")
        self.margin = tk.DoubleVar(value=3.0)
        self.guides = tk.BooleanVar(value=True)
        self.manual = tk.BooleanVar(value=False)

        self._build()
        self.grid(sticky="nsew")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)

    # ------------------------------------------------------------------ UI --
    def _build(self):
        self.columnconfigure(0, weight=1)

        # 1. Files
        box = ttk.LabelFrame(self, text=" 1. Choose PDF past papers ", padding=8)
        box.grid(row=0, column=0, sticky="nsew")
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.listbox = tk.Listbox(box, height=7, selectmode="extended", activestyle="none")
        self.listbox.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(box, orient="vertical", command=self.listbox.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.listbox.config(yscrollcommand=sb.set)

        btns = ttk.Frame(box)
        btns.grid(row=0, column=2, sticky="n", padx=(8, 0))
        ttk.Button(btns, text="Add PDFs…", command=self.add_files).pack(fill="x")
        ttk.Button(btns, text="Remove", command=self.remove_selected).pack(fill="x", pady=4)
        ttk.Button(btns, text="Clear", command=self.clear_files).pack(fill="x")

        # 2. Options
        opt = ttk.LabelFrame(self, text=" 2. Options ", padding=8)
        opt.grid(row=1, column=0, sticky="ew", pady=10)
        opt.columnconfigure(1, weight=1)

        ttk.Label(opt, text="Save to:").grid(row=0, column=0, sticky="w")
        self.out_entry = ttk.Entry(opt, textvariable=self.out_dir)
        self.out_entry.grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(opt, text="Browse…", command=self.pick_out_dir).grid(row=0, column=2)
        ttk.Label(opt, text="(leave empty to save next to each PDF)",
                  foreground="gray").grid(row=1, column=1, sticky="w", padx=6)

        ttk.Label(opt, text="Margin (mm):").grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Spinbox(opt, from_=0, to=15, increment=0.5, width=6,
                    textvariable=self.margin).grid(row=2, column=1, sticky="w", padx=6, pady=(8, 0))

        ttk.Checkbutton(opt, text="Print cut line and fold marks",
                        variable=self.guides).grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Checkbutton(opt, text="My printer can't print both sides automatically "
                                  "(make separate fronts / backs PDFs)",
                        variable=self.manual).grid(row=4, column=0, columnspan=3, sticky="w")

        # 3. Go
        go = ttk.Frame(self)
        go.grid(row=2, column=0, sticky="ew")
        go.columnconfigure(0, weight=1)
        self.go_btn = ttk.Button(go, text="3. Make booklets", command=self.start)
        self.go_btn.grid(row=0, column=0, sticky="ew", ipady=6)
        self.open_btn = ttk.Button(go, text="Open output folder", command=self.open_output,
                                   state="disabled")
        self.open_btn.grid(row=0, column=1, padx=(8, 0), ipady=6)
        self.progress = ttk.Progressbar(go, mode="determinate")
        self.progress.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        # Log / instructions
        logbox = ttk.LabelFrame(self, text=" Status & instructions ", padding=8)
        logbox.grid(row=3, column=0, sticky="nsew", pady=(10, 0))
        logbox.columnconfigure(0, weight=1)
        logbox.rowconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        self.log_text = tk.Text(logbox, height=11, wrap="word", state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        self._log(INSTRUCTIONS)

    # ------------------------------------------------------------- actions --
    def _log(self, msg: str):
        self.log_text.config(state="normal")
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def log(self, msg: str):
        """Thread-safe log."""
        self.root.after(0, self._log, msg)

    def add_files(self):
        picked = filedialog.askopenfilenames(title="Choose PDF files",
                                             filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")])
        for f in picked:
            p = Path(f)
            if p not in self.files:
                self.files.append(p)
                self.listbox.insert("end", p.name)

    def remove_selected(self):
        for i in reversed(self.listbox.curselection()):
            self.listbox.delete(i)
            del self.files[i]

    def clear_files(self):
        self.listbox.delete(0, "end")
        self.files.clear()

    def pick_out_dir(self):
        d = filedialog.askdirectory(title="Choose where to save the booklets")
        if d:
            self.out_dir.set(d)

    def open_output(self):
        if self.last_out:
            open_folder(self.last_out)

    def start(self):
        if not self.files:
            messagebox.showwarning(APP_NAME, "Add at least one PDF first.")
            return
        try:
            margin = float(self.margin.get())
        except (tk.TclError, ValueError):
            messagebox.showwarning(APP_NAME, "Margin must be a number (e.g. 3).")
            return
        out = Path(self.out_dir.get()) if self.out_dir.get().strip() else None

        self.go_btn.config(state="disabled")
        self.progress.config(maximum=len(self.files), value=0)
        self._log("\n--- Working… ---")
        args = (list(self.files), out, margin, self.guides.get(), self.manual.get())
        threading.Thread(target=self._work, args=args, daemon=True).start()

    def _work(self, files, out, margin, guides, manual):
        errors, last = 0, None
        if out:
            try:
                out.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                self.log(f"Can't use output folder: {e}")
                self.root.after(0, self._done, 1, None, manual)
                return
        for f in files:
            try:
                saved = make_booklet(f, out, margin, guides, manual, log=self.log)
                last = saved[0].parent
            except Exception as e:  # noqa: BLE001
                errors += 1
                self.log(f"ERROR with {f.name}: {e}")
            self.root.after(0, self.progress.step, 1)
        self.root.after(0, self._done, errors, last, manual)

    def _done(self, errors, last, manual):
        self.go_btn.config(state="normal")
        if last:
            self.last_out = last
            self.open_btn.config(state="normal")
        if manual:
            self._log("\nManual double-sided: print the *_1_fronts PDF, put the printed "
                      "stack back in the tray (same order, same top edge), then print "
                      "the *_2_backs PDF.")
        if errors:
            self._log(f"\nFinished with {errors} error(s).")
            messagebox.showwarning(APP_NAME, f"Finished with {errors} error(s). See the status box.")
        else:
            self._log("\nAll done! Print double-sided, flip on LONG edge, at 100% / actual size.")
            messagebox.showinfo(APP_NAME, "Booklets created!\n\n" + INSTRUCTIONS)


def run():
    root = tk.Tk()
    root.title(APP_NAME)
    root.minsize(560, 600)
    try:
        ttk.Style().theme_use("vista" if sys.platform.startswith("win") else "clam")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    run()

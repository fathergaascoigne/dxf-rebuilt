from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .io_utils import rebuilt_path_for
from .models import CleanupOptions
from .service import rebuild_dxf


PALETTE = {
    "bg": "#F8F8FB",
    "panel": "#FCFCFD",
    "title": "#243042",
    "text": "#344054",
    "muted": "#98A2B3",
    "ok": "#7CB891",
    "warning": "#E6B06D",
    "error": "#D99393",
    "path": "#7CA7D8",
    "json": "#667085",
}


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("DXF Rebuilder")
        self.geometry("1040x760")
        self.minsize(940, 660)
        self.configure(bg=PALETTE["bg"])

        icon_path = Path(__file__).resolve().parents[2] / "assets" / "app.ico"
        try:
            self.iconbitmap(default=str(icon_path))
        except Exception:
            pass

        self.file_path = tk.StringVar()
        self.target_version = tk.StringVar(value="R12")
        self.purge_layers = tk.BooleanVar(value=True)
        self.purge_blocks = tk.BooleanVar(value=True)
        self.purge_regapps = tk.BooleanVar(value=True)
        self.compact_tables = tk.BooleanVar(value=True)

        self._build_ui()

    def _build_ui(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        ttk.Label(root, text="DXF Rebuilder", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(
            root,
            text="Rebuild a damaged DXF into a clean, usable file.",
            foreground="#667085",
        ).pack(anchor="w", pady=(0, 10))

        source_box = ttk.LabelFrame(root, text="Source DXF file", padding=10)
        source_box.pack(fill="x", pady=(0, 10))
        ttk.Entry(source_box, textvariable=self.file_path).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(source_box, text="Browse DXF…", command=self.pick_file).pack(side="left")

        output_box = ttk.LabelFrame(root, text="Output", padding=10)
        output_box.pack(fill="x", pady=(0, 10))
        self.output_preview = ttk.Label(output_box, text="The rebuilt file will be created next to the source file.")
        self.output_preview.pack(anchor="w")

        options_box = ttk.LabelFrame(root, text="Options", padding=10)
        options_box.pack(fill="x", pady=(0, 10))
        ttk.Label(options_box, text="Target version:").grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Combobox(
            options_box,
            textvariable=self.target_version,
            state="readonly",
            values=["R12", "R2000", "R2007", "R2010", "R2013", "R2018"],
            width=10,
        ).grid(row=0, column=1, sticky="w")

        cleanup_box = ttk.LabelFrame(root, text="Cleanup", padding=10)
        cleanup_box.pack(fill="x", pady=(0, 10))
        ttk.Checkbutton(cleanup_box, text="Unused layers", variable=self.purge_layers).grid(row=0, column=0, sticky="w", padx=(0, 24))
        ttk.Checkbutton(cleanup_box, text="Unused blocks", variable=self.purge_blocks).grid(row=0, column=1, sticky="w", padx=(0, 24))
        ttk.Checkbutton(cleanup_box, text="Unused RegApps", variable=self.purge_regapps).grid(row=1, column=0, sticky="w", padx=(0, 24), pady=(6, 0))
        ttk.Checkbutton(cleanup_box, text="Compact tables", variable=self.compact_tables).grid(row=1, column=1, sticky="w", padx=(0, 24), pady=(6, 0))

        actions = ttk.Frame(root)
        actions.pack(fill="x", pady=(0, 10))
        self.run_btn = ttk.Button(actions, text="Rebuild", command=self.run)
        self.run_btn.pack(side="left")
        ttk.Button(actions, text="Clear logs", command=self.clear_logs).pack(side="left", padx=(8, 0))

        logs_box = ttk.LabelFrame(root, text="Live logs", padding=10)
        logs_box.pack(fill="both", expand=True)

        self.logs = tk.Text(
            logs_box,
            wrap="word",
            font=("Consolas", 10),
            bg=PALETTE["panel"],
            fg=PALETTE["text"],
            relief="flat",
            borderwidth=0,
        )
        self.logs.pack(side="left", fill="both", expand=True)

        scroll = ttk.Scrollbar(logs_box, command=self.logs.yview)
        scroll.pack(side="right", fill="y")
        self.logs.configure(yscrollcommand=scroll.set)

        self.logs.tag_configure("title", foreground=PALETTE["title"], font=("Segoe UI", 11, "bold"))
        self.logs.tag_configure("info", foreground=PALETTE["text"])
        self.logs.tag_configure("ok", foreground=PALETTE["ok"], font=("Consolas", 10, "bold"))
        self.logs.tag_configure("warning", foreground=PALETTE["warning"], font=("Consolas", 10, "bold"))
        self.logs.tag_configure("error", foreground=PALETTE["error"], font=("Consolas", 10, "bold"))
        self.logs.tag_configure("path", foreground=PALETTE["path"])
        self.logs.tag_configure("json", foreground=PALETTE["json"])
        self.logs.tag_configure("muted", foreground=PALETTE["muted"])

        self.write_log("Ready.", "ok")

    def pick_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose a source DXF file",
            filetypes=[("DXF files", "*.dxf"), ("All files", "*.*")],
        )
        if path:
            self.file_path.set(path)
            self.output_preview.config(text=str(rebuilt_path_for(Path(path))))
            self.write_log("Selected source file", "title")
            self.write_log(path, "path")

    def clear_logs(self) -> None:
        self.logs.delete("1.0", "end")

    def write_log(self, message: str, tag: str = "info") -> None:
        self.logs.insert("end", message + "\n", tag)
        self.logs.see("end")
        self.update_idletasks()

    def write_separator(self) -> None:
        self.logs.insert("end", "─" * 92 + "\n", "muted")
        self.logs.see("end")
        self.update_idletasks()

    def set_busy(self, busy: bool) -> None:
        self.run_btn.config(state="disabled" if busy else "normal")

    def _cleanup_options(self) -> CleanupOptions:
        return CleanupOptions(
            purge_layers=self.purge_layers.get(),
            purge_blocks=self.purge_blocks.get(),
            purge_regapps=self.purge_regapps.get(),
            compact_tables=self.compact_tables.get(),
        )

    def run(self) -> None:
        if not self.file_path.get().strip():
            messagebox.showerror("Missing input", "Choose a source DXF file.")
            return
        self.set_busy(True)
        threading.Thread(target=self._run_single, daemon=True).start()

    def _open_folder(self, target: Path) -> None:
        try:
            if os.name == "nt":
                subprocess.Popen(["explorer", "/select,", str(target)], shell=False)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target.parent)])
            else:
                subprocess.Popen(["xdg-open", str(target.parent)])
        except Exception:
            pass

    def _log_summary(self, report: dict) -> None:
        for key, label in [
            ("removed_layers", "Removed layers"),
            ("recreated_layers", "Recreated layers"),
            ("removed_blocks", "Removed blocks"),
            ("removed_regapps", "Removed RegApps"),
            ("removed_linetypes", "Removed linetypes"),
            ("removed_text_styles", "Removed text styles"),
        ]:
            count = len(report.get(key, []))
            if not count:
                continue
            tag = "warning" if key == "recreated_layers" else "error"
            self.write_log(f"{label}: {count}", tag)

    def _run_single(self) -> None:
        try:
            source = Path(self.file_path.get().strip())
            target = rebuilt_path_for(source)
            version = self.target_version.get()
            cleanup = self._cleanup_options()

            self.after(0, self.write_separator)
            self.after(0, lambda: self.write_log("Rebuild started", "title"))
            self.after(0, lambda: self.write_log(f"Source  : {source}", "path"))
            self.after(0, lambda: self.write_log(f"Output  : {target}", "path"))
            self.after(0, lambda: self.write_log(f"Version : {version}", "info"))
            self.after(0, lambda: self.write_log(f"Cleanup : {', '.join(cleanup.enabled_labels()) or 'none'}", "info"))

            report = rebuild_dxf(source, target, target_version=version, cleanup=cleanup)

            self.after(0, self.write_separator)
            self.after(0, lambda: self.write_log("Summary", "title"))
            self.after(0, lambda: self._log_summary(report.to_dict()))
            self.after(0, self.write_separator)
            self.after(0, lambda: self.write_log("Full report", "title"))
            self.after(0, lambda: self.write_log(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), "json"))

            if report.errors:
                self.after(0, lambda: self.write_log("FAILED", "error"))
                self.after(0, lambda: messagebox.showwarning("Completed with errors", "The rebuild finished with errors."))
            else:
                if report.warnings:
                    self.after(0, lambda: self.write_log(f"COMPLETED WITH {len(report.warnings)} WARNING(S)", "warning"))
                else:
                    self.after(0, lambda: self.write_log("SUCCESS", "ok"))

                def done():
                    messagebox.showinfo("Done", f"Generated file:\n{target}")
                    self._open_folder(target)
                self.after(0, done)
        except Exception as exc:
            self.after(0, lambda: self.write_log(f"Exception: {exc}", "error"))
            self.after(0, lambda: messagebox.showerror("Error", str(exc)))
        finally:
            self.after(0, lambda: self.set_busy(False))


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()

from __future__ import annotations

import contextlib
import io
import queue
import re
import threading
import traceback
from pathlib import Path
from typing import Callable, Any

from . import __version__
from .i18n import LANG, t
from .registry import PROFILES, TESTS
from .config import is_termux_environment


# The normal startup suite is the entire Standard Research Suite. Additional
# high-impact operations are deliberately placed behind one explicit OK/Cancel.
AUTOMATIC_TEST_IDS = tuple(PROFILES["standard"])
HEAVY_TEST_IDS = ("llm", "large_model", "lora", "qlora", "energy", "thermal", "stress")


class _QueueWriter(io.TextIOBase):
    def __init__(self, events: queue.Queue):
        self.events = events

    def write(self, text: str) -> int:
        if text:
            self.events.put(("log", text))
        return len(text)

    def flush(self) -> None:
        return None

    @property
    def encoding(self) -> str:
        return "utf-8"


class ViaiDesktopApp:
    # Quiet sage-grey base; brighter yellow-sage is reserved for emphasis.
    BG = "#111713"
    PANEL = "#19211b"
    PANEL_ALT = "#232d24"
    BORDER = "#3a493b"
    FG = "#e8ede3"
    MUTED = "#a0ad9b"
    CYAN = "#b0bea3"
    GREEN = "#a9bd92"
    RED = "#d9857a"
    AMBER = "#c6bf8c"
    GOLD = "#d8df91"
    ICON = "#aab99e"
    HIGHLIGHT = "#d8df91"

    def __init__(self, root, project_root: Path):
        import tkinter as tk
        from tkinter import ttk

        from .app import _get_latest_summary
        from .config import load_config
        from .hardware import ensure_local_profile
        from .storage import ResultStore

        self.tk = tk
        self.ttk = ttk
        self.root = root
        self.project_root = project_root
        self.config = load_config(project_root)
        self.profile = ensure_local_profile(self.config.data_dir)
        self.store = ResultStore(self.config.db_path)
        self.profile_uuid = self.profile.get("profile_uuid")
        self.hardware = self.profile.get("hardware", {})
        self.selected_model: str | None = None
        self.events: queue.Queue = queue.Queue()
        self.busy = False
        self._active_action = ""
        self._after_job: Callable[[Any], None] | None = None
        self._closing = False
        self._get_latest_summary = _get_latest_summary

        self._configure_window()
        self._build_layout()
        self._update_score_cards()
        self.root.after(80, self._poll_events)
        self.root.after(700, self._start_automatic_suite)

    def _configure_window(self) -> None:
        self.root.title(f"VIAI {__version__} — VIAISCORE")
        self.root.geometry("1400x900")
        self.root.minsize(1000, 680)
        self.root.configure(bg=self.BG)

    def _build_layout(self) -> None:
        tk = self.tk
        ttk = self.ttk

        header = tk.Frame(self.root, bg=self.BG, padx=22, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="VIAI", bg=self.BG, fg=self.CYAN,
                 font=("Segoe UI", 28, "bold")).pack(side="left")
        tk.Label(header, text=t("gui_subtitle"), bg=self.BG, fg=self.MUTED,
                 font=("Segoe UI", 10)).pack(side="left", padx=(16, 0), pady=(11, 0))
        tk.Label(header, text=f"v{__version__}  •  {LANG.upper()}  •  VIAISCORE",
                 bg=self.BG, fg=self.MUTED, font=("Segoe UI", 9, "bold")).pack(side="right", pady=(10, 0))

        cards = tk.Frame(self.root, bg=self.BG, padx=18, pady=12)
        cards.pack(fill="x")
        self.score_card = self._metric_card(cards, t("gui_score"), "—", self.GOLD, width=360)
        self.score_card.pack(side="left", fill="x", expand=True, padx=4)
        self.coverage_card = self._metric_card(cards, t("gui_coverage"), "—", self.CYAN, width=260)
        self.coverage_card.pack(side="left", fill="x", expand=True, padx=4)
        self.state_card = self._metric_card(cards, t("gui_state"), t("gui_ready"), self.GREEN, width=260)
        self.state_card.pack(side="left", fill="x", expand=True, padx=4)

        main = tk.Frame(self.root, bg=self.BG, padx=18, pady=4)
        main.pack(fill="both", expand=True)
        sidebar = tk.Frame(main, bg=self.PANEL, highlightbackground=self.BORDER,
                           highlightthickness=1, padx=10, pady=10, width=275)
        sidebar.pack(side="left", fill="y", padx=(0, 12))
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text=t("gui_hw").upper(), bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=7, pady=(3, 5))
        cpu = self.hardware.get("cpu_model") or self.hardware.get("architecture") or "CPU"
        ram = (self.hardware.get("ram_bytes") or 0) / (1024 ** 3)
        gpus = self.hardware.get("gpu_devices") or []
        gpu_names = ", ".join(str(item.get("name", "GPU")) for item in gpus) or self.hardware.get("gpu_backend") or "GPU —"
        hw_text = f"{cpu}\nRAM: {ram:.1f} GiB\nGPU: {gpu_names}"
        self.hw_label = tk.Label(sidebar, text=hw_text, bg=self.PANEL_ALT, fg=self.FG,
                                 justify="left", anchor="w", wraplength=240,
                                 font=("Segoe UI", 8), padx=9, pady=8)
        self.hw_label.pack(fill="x", padx=3, pady=(0, 10))

        self._add_button(sidebar, t("gui_run_all"), self._start_automatic_suite, accent=True, icon="play")
        self._add_button(sidebar, t("gui_quick"), self._run_quick, icon="gauge")
        self._add_button(sidebar, t("gui_standard"), self._run_standard, icon="layers")
        self._add_button(sidebar, t("gui_llm"), self._run_llm_comparison, icon="cpu")
        self._add_button(sidebar, t("gui_finetune"), self._run_finetuning, icon="flask")
        self._add_button(sidebar, t("gui_stress"), self._run_stress, icon="pulse")
        self._add_button(sidebar, t("gui_large"), self._run_large_generation, icon="network")
        self._add_button(sidebar, t("gui_matrix"), self._show_matrix, icon="table")
        self._add_button(sidebar, t("gui_export"), self._export_reports, icon="file")
        self._add_button(sidebar, t("gui_upload"), self._upload_results, icon="share", accent=True)
        self._add_button(sidebar, t("gui_clear"), self._clear_output, secondary=True, icon="trash")

        output_panel = tk.Frame(main, bg=self.PANEL, highlightbackground=self.BORDER,
                                highlightthickness=1, padx=10, pady=9)
        output_panel.pack(side="left", fill="both", expand=True)
        output_header = tk.Frame(output_panel, bg=self.PANEL)
        output_header.pack(fill="x", padx=4, pady=(0, 6))
        tk.Label(output_header, text=t("gui_log"), bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.progress_label = tk.Label(
            output_header, text=t("gui_ready"), bg=self.PANEL_ALT,
            fg=self.HIGHLIGHT, font=("Segoe UI", 9, "bold"),
            padx=9, pady=4, anchor="e",
        )
        self.progress_label.pack(side="right", padx=(10, 0))

        from tkinter.scrolledtext import ScrolledText
        self.output = ScrolledText(
            output_panel, wrap="word", bg="#101710", fg=self.FG,
            insertbackground=self.FG, selectbackground="#46533e",
            relief="flat", borderwidth=0, padx=12, pady=12,
            font=("Consolas", 9), undo=False,
        )
        self.output.pack(fill="both", expand=True)
        self.output.tag_configure("pass", foreground=self.GREEN)
        self.output.tag_configure("fail", foreground=self.RED, font=("Consolas", 9, "bold"))
        self.output.tag_configure("skip", foreground=self.AMBER)
        self.output.tag_configure("score", foreground=self.GOLD, font=("Consolas", 15, "bold"), spacing1=5, spacing3=5)
        self.output.tag_configure("score_points", foreground=self.GOLD, font=("Consolas", 10, "bold"))
        self.output.tag_configure("heading", foreground=self.CYAN, font=("Consolas", 10, "bold"), spacing1=5, spacing3=2)
        self.output.tag_configure("muted", foreground=self.MUTED)

        footer = tk.Frame(self.root, bg=self.BG, padx=20, pady=9)
        footer.pack(fill="x")
        tk.Label(footer, text=t("gui_auto_start"), bg=self.BG, fg=self.MUTED,
                 font=("Segoe UI", 8), justify="left", anchor="w").pack(side="left", fill="x", expand=True)
        self.status_var = tk.StringVar(value=t("gui_ready"))
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "VIAI.Horizontal.TProgressbar",
            troughcolor="#293429", background=self.HIGHLIGHT,
            bordercolor=self.BORDER, lightcolor=self.HIGHLIGHT, darkcolor=self.HIGHLIGHT,
        )
        self.progress = ttk.Progressbar(
            footer, mode="indeterminate", length=130,
            style="VIAI.Horizontal.TProgressbar",
        )
        self.progress.pack(side="right", padx=(10, 12))
        tk.Label(footer, textvariable=self.status_var, bg=self.BG, fg=self.CYAN,
                 font=("Segoe UI", 9, "bold")).pack(side="right")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._append(t("gui_auto_start") + "\n", "heading")
        self._append("\n", None)

    def _metric_card(self, parent, title: str, value: str, color: str, width: int):
        frame = self.tk.Frame(parent, bg=self.PANEL, highlightbackground=self.BORDER,
                              highlightthickness=1, padx=14, pady=10, width=width)
        self.tk.Label(frame, text=title, bg=self.PANEL, fg=self.MUTED,
                      font=("Segoe UI", 8, "bold")).pack(anchor="w")
        value_label = self.tk.Label(frame, text=value, bg=self.PANEL, fg=color,
                                    font=("Segoe UI", 20, "bold"), anchor="w")
        value_label.pack(anchor="w", pady=(4, 0))
        frame.value_label = value_label
        return frame

    def _draw_icon(self, canvas, name: str, color: str) -> None:
        """Draw a small monochrome line icon using Tk Canvas primitives."""
        c = canvas
        common = {"fill": color, "width": 1.65, "capstyle": "round", "joinstyle": "round"}

        def line(*points):
            c.create_line(*points, **common)

        def rect(x1, y1, x2, y2):
            c.create_rectangle(x1, y1, x2, y2, outline=color, width=1.5)

        def oval(x1, y1, x2, y2):
            c.create_oval(x1, y1, x2, y2, outline=color, width=1.5)

        if name == "play":
            c.create_polygon(6, 4, 18, 12, 6, 20, fill="", outline=color, width=1.8, joinstyle="round")
        elif name == "gauge":
            c.create_arc(3, 3, 21, 21, start=205, extent=130, style="arc", outline=color, width=1.6)
            line(12, 13, 17, 8)
            oval(10, 11, 14, 15)
        elif name == "layers":
            line(3, 8, 12, 3, 21, 8, 12, 13, 3, 8)
            line(4, 12, 12, 17, 20, 12)
            line(4, 16, 12, 21, 20, 16)
        elif name == "cpu":
            rect(6, 6, 18, 18)
            rect(9, 9, 15, 15)
            for p in (8, 12, 16):
                line(p, 3, p, 6); line(p, 18, p, 21)
                line(3, p, 6, p); line(18, p, 21, p)
        elif name == "flask":
            line(9, 3, 15, 3); line(11, 3, 11, 9); line(13, 3, 13, 9)
            line(11, 9, 5, 19, 6, 21, 18, 21, 19, 19, 13, 9)
            line(8, 16, 16, 16)
        elif name == "pulse":
            line(2, 13, 6, 13, 9, 6, 13, 18, 16, 11, 18, 13, 22, 13)
        elif name == "network":
            line(6, 6, 12, 12, 18, 6); line(12, 12, 12, 19); line(6, 6, 6, 17, 12, 19, 18, 17, 18, 6)
            oval(3, 3, 9, 9); oval(15, 3, 21, 9); oval(9, 16, 15, 22)
        elif name == "table":
            rect(3, 4, 21, 20)
            line(3, 10, 21, 10); line(3, 15, 21, 15)
            line(9, 4, 9, 20); line(15, 4, 15, 20)
        elif name == "file":
            line(6, 3, 15, 3, 19, 7, 19, 21, 6, 21, 6, 3)
            line(15, 3, 15, 7, 19, 7)
            line(9, 12, 16, 12); line(9, 16, 16, 16)
        elif name == "share":
            line(12, 16, 12, 4); line(7, 9, 12, 4, 17, 9)
            line(5, 13, 5, 20, 19, 20, 19, 13)
        elif name == "trash":
            line(5, 7, 19, 7); line(9, 4, 15, 4); line(7, 7, 8, 20, 16, 20, 17, 7)
            line(10, 10, 10, 17); line(14, 10, 14, 17)
        else:
            oval(4, 4, 20, 20)

    def _add_button(self, parent, label: str, command: Callable[[], None],
                    accent: bool = False, secondary: bool = False,
                    icon: str = "dot") -> None:
        if accent:
            bg, active, fg = "#344132", "#46543b", "#f0f3e7"
        elif secondary:
            bg, active, fg = "#263128", "#374439", self.MUTED
        else:
            bg, active, fg = "#202a22", "#314035", self.FG

        row = self.tk.Frame(parent, bg=bg)
        row.pack(fill="x", padx=2, pady=2)
        icon_canvas = self.tk.Canvas(
            row, width=22, height=28, bg=bg, highlightthickness=0,
            borderwidth=0, cursor="hand2",
        )
        icon_canvas.pack(side="left", padx=(7, 6), pady=1)
        self._draw_icon(icon_canvas, icon, self.HIGHLIGHT if accent else self.ICON)

        button = self.tk.Button(
            row, text=label, command=command, bg=bg, fg=fg,
            activebackground=active, activeforeground=fg,
            disabledforeground="#7d8b7b", relief="flat", bd=0,
            anchor="w", justify="left", padx=2, pady=7,
            font=("Segoe UI", 9, "bold" if accent else "normal"),
            wraplength=220, cursor="hand2", highlightthickness=0,
        )
        button.pack(side="left", fill="x", expand=True)
        icon_canvas.bind("<Button-1>", lambda _event, fn=command: fn())

        def hover(_event=None, on=True):
            shade = active if on else bg
            row.configure(bg=shade)
            icon_canvas.configure(bg=shade)
            button.configure(bg=shade)

        button.bind("<Enter>", lambda event: hover(event, True))
        button.bind("<Leave>", lambda event: hover(event, False))

    @staticmethod
    def _is_download_progress(line: str) -> bool:
        """Recognize Ollama pull and Hugging Face/tqdm download updates."""
        value = line.strip()
        if not value:
            return False
        ollama_status = re.search(
            r"\b(pulling|downloading|verifying|writing manifest|success)\b", value, re.I
        )
        if ollama_status and ("%" in value or re.search(r"\(\s*\d+\s*/\s*\d+\s*(?:MiB|GiB)", value, re.I)):
            return True
        if re.search(r"\b\d{1,3}%\s*\|", value):
            return True
        if re.search(r"\b(?:Downloading|Fetching|Resolving|Loading)\b", value, re.I) and re.search(
            r"(?:\d{1,3}%|\d+\s*/\s*\d+|it/s|s/it|MiB/s|MB/s)", value, re.I
        ):
            return True
        return False

    def _append(self, text: str, tag: str | None = None) -> None:
        if not text:
            return
        clean = re.sub(r"\x1b\[[0-9;]*m", "", text)
        if not clean:
            return
        # tqdm uses carriage returns to repaint one progress row. splitlines()
        # handles both CR and LF, so each refresh replaces the status label.
        lines = clean.splitlines(keepends=True) or [clean]
        for line in lines:
            body = line.rstrip("\r\n")
            if self._is_download_progress(body):
                compact = body if len(body) <= 116 else body[:113] + "…"
                if hasattr(self, "progress_label"):
                    self.progress_label.configure(text=compact)
                if hasattr(self, "status_var"):
                    self.status_var.set(t("gui_downloading"))
                continue
            # A stray carriage return should never visually overwrite old log text.
            line = line.replace("\r", "\n")
            lowered = line.strip().lower()
            tags: list[str] = [tag] if tag else []
            if "viaiscore" in lowered or "overall result" in lowered or "общая оценка" in lowered:
                tags.append("score")
            elif re.search(r"\bpass\b", lowered):
                tags.append("pass")
            elif re.search(r"\bfail\b", lowered):
                tags.append("fail")
            elif re.search(r"\bskip\b", lowered):
                tags.append("skip")
            elif re.search(r"\[\s*\d+(?:[.,]\d+)?\s*\]", lowered):
                tags.append("score_points")
            elif any(key in lowered for key in ("running profile", "запуск профиля", "expanded research", "расширенная исследовательская", "test catalogue", "полный каталог", "overall performance")):
                tags.append("heading")
            self.output.insert("end", line, tuple(dict.fromkeys(tags)))
        self.output.see("end")
        # Avoid unbounded GUI memory use during long stress and generation tests.
        try:
            line_count = int(self.output.index("end-1c").split(".")[0])
            if line_count > 18000:
                self.output.delete("1.0", f"{line_count - 15000}.0")
        except Exception:
            pass

    def _write_log(self, text: str) -> None:
        self.events.put(("log", text))

    def _start_job(self, name: str, action: str, operation: Callable[[], Any],
                   on_done: Callable[[Any], None] | None = None) -> None:
        if self.busy:
            from tkinter import messagebox
            messagebox.showinfo("VIAI", t("gui_busy"), parent=self.root)
            return
        self.busy = True
        self._active_action = action
        self._after_job = on_done
        self.status_var.set(t("gui_running", name=name))
        self.progress_label.configure(text=t("gui_running", name=name))
        self._progress_start()
        self._append(f"\n{'=' * 76}\n{name}\n{'=' * 76}\n", "heading")

        def worker() -> None:
            writer = _QueueWriter(self.events)
            result = None
            error = None
            try:
                with contextlib.redirect_stdout(writer), contextlib.redirect_stderr(writer):
                    result = operation()
            except Exception as exc:
                error = exc
                self.events.put(("log", f"\nERROR: {type(exc).__name__}: {exc}\n"))
                # Upload errors are already rendered in a concise, safe form by the
                # upload action; other failures retain a traceback for diagnostics.
                if type(exc).__name__ != "UploadError":
                    self.events.put(("log", traceback.format_exc() + "\n"))
            except BaseException as exc:
                error = exc
                self.events.put(("log", f"\nFATAL ERROR: {type(exc).__name__}: {exc}\n"))
                self.events.put(("log", traceback.format_exc() + "\n"))
            self.events.put(("done", action, result, error))

        thread = threading.Thread(target=worker, name=f"VIAI-{action}", daemon=True)
        thread.start()

    def _progress_start(self) -> None:
        if hasattr(self, "progress"):
            self.progress.start(12)

    def _progress_stop(self) -> None:
        if hasattr(self, "progress"):
            self.progress.stop()

    def _poll_events(self) -> None:
        if self._closing:
            return
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "log":
                    self._append(event[1])
                elif event[0] == "done":
                    _, action, result, error = event
                    self.busy = False
                    self._progress_stop()
                    self.status_var.set(t("gui_done") if not error else "Error")
                    self.progress_label.configure(text=t("gui_done") if not error else "Error")
                    self._append("\n" + ("JOB FINISHED\n" if not error else "JOB FINISHED WITH ERROR\n"), "heading" if not error else "fail")
                    self._update_score_cards()
                    callback = self._after_job
                    self._after_job = None
                    if callback and not error:
                        self.root.after(100, lambda cb=callback, value=result: cb(value))
        except queue.Empty:
            pass
        self.root.after(80, self._poll_events)

    def _update_score_cards(self) -> None:
        from .scoring import calculate_viaiscore
        latest = self.store.latest_results(self.profile_uuid)
        score, coverage, count = calculate_viaiscore(TESTS, latest.values())
        if score is None:
            self.score_card.value_label.configure(text="—")
        else:
            self.score_card.value_label.configure(text=f"{score:,.2f} VIAI")
        self.coverage_card.value_label.configure(text=f"{coverage:.1f}%  •  {count}")
        has_results = bool(latest)
        self.state_card.value_label.configure(
            text=t("gui_done") if has_results else t("gui_ready"),
            fg=self.GREEN if has_results else self.CYAN,
        )

    def _prepare_models(self, need_embedding: bool = False) -> str | None:
        from .app import _prepare_ollama
        self.selected_model = _prepare_ollama(self.config, self.hardware, need_embedding=need_embedding)
        return self.selected_model

    def _execute_profile(self, profile_name: str, test_ids: tuple[str, ...],
                         need_embedding: bool = False, model: str | None = None):
        from .app import _run_profile
        selected = model
        if selected is None and any(test_id in {
            "ai_cpu", "ai_gpu", "llm", "large_model", "long_context", "concurrency",
            "embeddings_v2", "rag_semantic", "rag_pipeline",
        } for test_id in test_ids):
            selected = self._prepare_models(need_embedding=need_embedding)
        return _run_profile(profile_name, self.config, self.store, self.profile,
                            selected_model=selected, custom_test_ids=test_ids)

    def _start_automatic_suite(self) -> None:
        from tkinter import messagebox
        # First run happens automatically on opening the application; subsequent
        # clicks intentionally rerun the same full Standard Research Suite.
        if self.busy:
            messagebox.showinfo("VIAI", t("gui_busy"), parent=self.root)
            return

        def after_standard(_result: Any) -> None:
            from tkinter import messagebox
            self._update_score_cards()
            if messagebox.askokcancel("VIAI — VIAISCORE", t("gui_confirm_heavy"), parent=self.root):
                self._run_heavy_suite()
            else:
                self._append(t("gui_cancelled") + ": high-load tests were not run.\n", "muted")

        self._start_job(
            t("gui_standard"), "automatic-standard",
            lambda: self._execute_profile("automatic-standard", AUTOMATIC_TEST_IDS, need_embedding=True),
            after_standard,
        )

    def _run_standard(self) -> None:
        self._start_job(
            t("gui_standard"), "standard",
            lambda: self._execute_profile("standard", AUTOMATIC_TEST_IDS, need_embedding=True),
        )

    def _run_quick(self) -> None:
        from .app import PROFILES as _profiles
        self._start_job(
            t("gui_quick"), "quick",
            lambda: self._execute_profile("quick", tuple(_profiles["quick"]), need_embedding=False),
        )

    def _run_llm_comparison(self) -> None:
        self._start_job(
            t("gui_llm"), "llm-comparison",
            lambda: self._execute_profile("llm-comparison", tuple(PROFILES["llm"]), need_embedding=False),
        )

    def _run_heavy_suite(self) -> None:
        self._start_job(
            t("gui_large") + " + LoRA/QLoRA + stress", "heavy-suite",
            lambda: self._execute_profile("heavy-suite", HEAVY_TEST_IDS, need_embedding=False,
                                          model=self.selected_model),
        )

    def _run_finetuning(self) -> None:
        from tkinter import messagebox
        if not messagebox.askokcancel("VIAI — Fine-tuning", t("gui_confirm_finetune"), parent=self.root):
            self._append(t("gui_cancelled") + ": fine-tuning.\n", "muted")
            return
        self._start_job(
            t("gui_finetune"), "finetune",
            lambda: self._execute_profile("finetune", tuple(PROFILES["finetune"]), model=None),
        )

    def _run_stress(self) -> None:
        from tkinter import messagebox
        if not messagebox.askokcancel("VIAI — Stress", t("gui_confirm_stress"), parent=self.root):
            self._append(t("gui_cancelled") + ": stress test.\n", "muted")
            return
        stress_ids = tuple(PROFILES["stress"])
        self._start_job(
            t("gui_stress"), "stress",
            lambda: self._execute_profile("stress", stress_ids, model=None),
        )

    def _run_large_generation(self) -> None:
        from tkinter import simpledialog, messagebox
        from .backends.ollama_setup import ensure_model, ensure_server

        default = self.selected_model or "qwen3:8b"
        model = simpledialog.askstring("VIAI — Large model", t("gui_select_model"), initialvalue=default, parent=self.root)
        if not model or not model.strip():
            return
        model = model.strip()
        if not messagebox.askokcancel("VIAI — Large model", t("gui_large_download"), parent=self.root):
            self._append(t("gui_cancelled") + ": model preparation.\n", "muted")
            return

        def operation():
            client, message = ensure_server(self.config.ollama_url, auto_install=not is_termux_environment())
            print(message)
            if client is None:
                print("Large-model test skipped because Ollama is unavailable.")
                return None
            ok, detail = ensure_model(client, model)
            print(detail)
            if not ok:
                return None
            from .app import _run_profile
            return _run_profile("large", self.config, self.store, self.profile,
                                selected_model=model, custom_test_ids=("large_model", "long_context", "concurrency"))

        self._start_job(t("gui_large") + f" ({model})", "large-model", operation)

    def _show_matrix(self) -> None:
        from .app import _get_latest_summary
        from .console import print_results_matrix, print_run_summary
        from .scoring import calculate_viaiscore

        def operation():
            latest = self.store.latest_results(self.profile_uuid)
            print_results_matrix(latest)
            if latest:
                summary = _get_latest_summary(self.store, self.profile_uuid)
                if summary:
                    summary.results = []
                    summary.score, summary.coverage, summary.scored_tests = calculate_viaiscore(TESTS, latest.values())
                    print_run_summary(summary, latest)
            else:
                print(t("gui_no_results"))
            return latest

        self._start_job(t("gui_matrix"), "matrix", operation)

    def _export_reports(self) -> None:
        from .app import _export_reports
        self._start_job(
            t("gui_export"), "export",
            lambda: _export_reports(self.store, self.config, self.profile_uuid),
        )

    def _upload_results(self) -> None:
        from tkinter import messagebox
        from .app import _get_latest_summary
        from .sharing import prepare_submission, send_submission, is_upload_configured
        from .uploader import UploadError

        summary = _get_latest_summary(self.store, self.profile_uuid)
        if not summary:
            messagebox.showinfo("VIAI", t("gui_no_results"), parent=self.root)
            return

        if is_upload_configured(self.config):
            if not messagebox.askokcancel(t("gui_upload_title"), t("gui_confirm_upload"), parent=self.root):
                self._append(t("gui_cancelled") + ": upload.\n", "muted")
                return
        else:
            if not messagebox.askokcancel(
                "VIAI", t("gui_upload_missing") + "\n\nСоздать локальный обезличенный архив без отправки?",
                parent=self.root,
            ):
                return

        def operation():
            print(t("gui_upload_preparing"))
            try:
                prepared = prepare_submission(summary, self.config, self.store)
                print(t("archive_created", path=prepared.archive_path))
                if not is_upload_configured(self.config):
                    print(t("api_not_configured"))
                    print(t("archive_local_note"))
                    return prepared
                print(t("gui_upload_sending"))
                result = send_submission(prepared, self.config, self.store)
                print(t("gui_upload_success", id=result.submission_id))
                if result.duplicate:
                    print("This submission was already accepted; no duplicate was created.")
                if self.config.public_results_url:
                    print("Public comparison page (available after moderation): " + self.config.public_results_url)
                return result
            except UploadError as exc:
                print(t("gui_upload_failed", message=str(exc)))
                raise

        self._start_job(t("gui_upload"), "upload", operation)

    def _clear_output(self) -> None:
        self.output.delete("1.0", "end")

    def _on_close(self) -> None:
        from tkinter import messagebox
        if self.busy and not messagebox.askokcancel("VIAI", "A benchmark is running. Close the application anyway?", parent=self.root):
            return
        self._closing = True
        self.root.destroy()


def launch_gui(project_root: Path) -> int:
    try:
        import tkinter as tk
        from tkinter import messagebox
    except Exception as exc:
        print(f"Tk GUI is unavailable: {exc}. Use `python main.py -i` for the interactive console.")
        return 2
    try:
        root = tk.Tk()
        ViaiDesktopApp(root, project_root)
        root.mainloop()
        return 0
    except tk.TclError as exc:
        try:
            messagebox.showerror("VIAI", f"Unable to create the desktop window: {exc}\nUse `python main.py -i` for the interactive console.")
        except Exception:
            print(f"Unable to create the desktop window: {exc}")
        return 2

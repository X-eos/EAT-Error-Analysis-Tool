"""Main window: wires the editor, panels and the analyzer together."""
from __future__ import annotations

import tkinter as tk
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, messagebox

from . import config
from .analyzer import Analyzer, AnalyzerError
from .models import AnalysisResult, Diagnostic
from .samples import Sample, list_samples
from .theme import Theme
from .widgets.common import TabBar, app_icon
from .widgets.dialogs import AboutDialog, ChecksDialog
from .widgets.editor import CodeEditor
from .widgets.header import Header, HeaderActions
from .widgets.problems import ProblemsPanel
from .widgets.statusbar import StatusBar
from .widgets.tables import ReportView, SymbolTableView, TokenView

UNTITLED = "untitled.c"


class EATApp:
    def __init__(self, root: tk.Tk, initial_file: Path | None = None):
        self.root = root
        self.theme = Theme(root, dark=True)
        self.analyzer = Analyzer()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.samples = list_samples()

        self.file_path: Path | None = None
        self.sample_name: str | None = None     # set while an unsaved sample copy is open
        self.dirty = False
        self.result: AnalysisResult | None = None
        self.live = tk.BooleanVar(value=True)
        self._generation = 0
        self._live_job: str | None = None
        self._error_shown = False

        root.title(config.APP_NAME)
        root.geometry("1380x840")
        root.minsize(1040, 620)
        self._icon = app_icon(root, size=64, accent=self.theme.palette.accent)
        root.iconphoto(True, self._icon)

        self._build_layout()
        self._build_menu()
        self._bind_shortcuts()
        self.theme.subscribe(self._apply_theme)
        root.protocol("WM_DELETE_WINDOW", self.quit)

        if initial_file:
            self._load_file(initial_file)
        elif self.samples:
            mixed = next((s for s in self.samples if "mixed" in s.path.stem), self.samples[0])
            self._load_file(mixed.path, as_sample=True)
        else:
            self._update_title()
        root.after(150, self.analyze)

    # ---- layout --------------------------------------------------------------------------

    def _build_layout(self) -> None:
        root = self.root
        actions = HeaderActions(
            new=self.new_file, open=self.open_file, save=self.save_file,
            load_sample=self.load_sample, analyze=self.analyze,
            toggle_theme=self.theme.toggle, live_changed=self._live_changed,
        )
        self.header = Header(root, self.theme, actions, self.samples, self.live)
        self.header.pack(fill="x")
        self.header_line = tk.Frame(root, height=1)
        self.header_line.pack(fill="x")

        self.status = StatusBar(root, self.theme)
        self.status.pack(fill="x", side="bottom")
        self.status_line = tk.Frame(root, height=1)
        self.status_line.pack(fill="x", side="bottom")

        self.paned = tk.PanedWindow(root, orient="horizontal", sashwidth=10, bd=0,
                                    sashrelief="flat", opaqueresize=True, showhandle=False)
        self.paned.pack(fill="both", expand=True, padx=10, pady=10)

        # editor card
        self.editor_card = tk.Frame(self.paned, padx=1, pady=1)
        editor_inner = tk.Frame(self.editor_card)
        editor_inner.pack(fill="both", expand=True)
        bar = tk.Frame(editor_inner, padx=14, pady=8)
        bar.pack(fill="x")
        self.file_label = tk.Label(bar, anchor="w")
        self.file_label.pack(side="left")
        self.dirty_label = tk.Label(bar, text="●")
        self.path_label = tk.Label(bar, anchor="e")
        self.path_label.pack(side="right")
        self.editor_bar = bar
        self.editor_bar_line = tk.Frame(editor_inner, height=1)
        self.editor_bar_line.pack(fill="x")
        self.editor = CodeEditor(editor_inner, self.theme, on_modified=self._on_modified,
                                 on_cursor=self.status.set_position)
        self.editor.pack(fill="both", expand=True)
        self.editor_inner = editor_inner

        # side panel with tabs
        self.side_card = tk.Frame(self.paned, padx=1, pady=1)
        side_inner = tk.Frame(self.side_card)
        side_inner.pack(fill="both", expand=True)
        self.tabs = TabBar(side_inner, self.theme,
                           [("problems", "Problems"), ("symbols", "Symbols"),
                            ("tokens", "Tokens"), ("report", "Report")],
                           self._show_tab)
        self.tabs.pack(fill="x", padx=8, pady=(4, 0))
        self.tabs_line = tk.Frame(side_inner, height=1)
        self.tabs_line.pack(fill="x")
        stack = tk.Frame(side_inner)
        stack.pack(fill="both", expand=True)
        stack.grid_rowconfigure(0, weight=1)
        stack.grid_columnconfigure(0, weight=1)
        self.pages = {
            "problems": ProblemsPanel(stack, self.theme, on_navigate=self._navigate),
            "symbols": SymbolTableView(stack, self.theme, on_activate=self.editor.goto),
            "tokens": TokenView(stack, self.theme, on_activate=self.editor.goto),
            "report": ReportView(stack, self.theme, on_export=self.export_report),
        }
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")
        self.pages["problems"].tkraise()
        self.side_inner = side_inner

        self.paned.add(self.editor_card, minsize=460, stretch="always")
        self.paned.add(self.side_card, minsize=420, width=560, stretch="never")

    def _apply_theme(self, theme: Theme) -> None:
        p, f = theme.palette, theme.fonts
        self.paned.configure(bg=p.window)
        for line in (self.header_line, self.status_line):
            line.configure(bg=p.border)
        for card in (self.editor_card, self.side_card):
            card.configure(bg=p.border)
        self.editor_inner.configure(bg=p.editor_bg)
        self.editor_bar.configure(bg=p.surface)
        self.editor_bar_line.configure(bg=p.border)
        self.file_label.configure(bg=p.surface, fg=p.text, font=f.ui_bold)
        self.dirty_label.configure(bg=p.surface, fg=p.accent, font=f.ui_small)
        self.path_label.configure(bg=p.surface, fg=p.text_faint, font=f.ui_small)
        self.side_inner.configure(bg=p.surface)
        self.tabs_line.configure(bg=p.border)

    def _build_menu(self) -> None:
        m = config.MOD_LABEL
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="New", accelerator=f"{m}N", command=self.new_file)
        file_menu.add_command(label="Open…", accelerator=f"{m}O", command=self.open_file)
        file_menu.add_command(label="Save", accelerator=f"{m}S", command=self.save_file)
        file_menu.add_command(label="Save As…", accelerator=f"{m}⇧S" if config.IS_MAC else "Ctrl+Shift+S",
                              command=self.save_file_as)
        file_menu.add_separator()
        file_menu.add_command(label="Export Report…", accelerator=f"{m}E", command=self.export_report)
        if not config.IS_MAC:
            file_menu.add_separator()
            file_menu.add_command(label="Exit", command=self.quit)
        menubar.add_cascade(label="File", menu=file_menu)

        text = self.editor.text
        edit_menu = tk.Menu(menubar, tearoff=False)
        edit_menu.add_command(label="Undo", accelerator=f"{m}Z", command=lambda: text.event_generate("<<Undo>>"))
        edit_menu.add_command(label="Redo", accelerator=f"{m}⇧Z" if config.IS_MAC else "Ctrl+Y",
                              command=lambda: text.event_generate("<<Redo>>"))
        edit_menu.add_separator()
        edit_menu.add_command(label="Cut", accelerator=f"{m}X", command=lambda: text.event_generate("<<Cut>>"))
        edit_menu.add_command(label="Copy", accelerator=f"{m}C", command=lambda: text.event_generate("<<Copy>>"))
        edit_menu.add_command(label="Paste", accelerator=f"{m}V", command=lambda: text.event_generate("<<Paste>>"))
        edit_menu.add_command(label="Select All", accelerator=f"{m}A",
                              command=lambda: text.tag_add("sel", "1.0", "end-1c"))
        edit_menu.add_separator()
        edit_menu.add_command(label="Filter Problems…", accelerator=f"{m}F", command=self._focus_filter)
        menubar.add_cascade(label="Edit", menu=edit_menu)

        analyze_menu = tk.Menu(menubar, tearoff=False)
        analyze_menu.add_command(label="Run Analysis", accelerator="F5", command=self.analyze)
        analyze_menu.add_checkbutton(label="Live Analysis", variable=self.live, command=self._live_changed)
        analyze_menu.add_separator()
        analyze_menu.add_command(label="Next Problem", accelerator="F8", command=lambda: self.jump_problem(1))
        analyze_menu.add_command(label="Previous Problem", accelerator="⇧F8",
                                 command=lambda: self.jump_problem(-1))
        menubar.add_cascade(label="Analyze", menu=analyze_menu)

        view_menu = tk.Menu(menubar, tearoff=False)
        view_menu.add_command(label="Toggle Light / Dark Theme", accelerator=f"{m}T", command=self.theme.toggle)
        view_menu.add_separator()
        view_menu.add_command(label="Zoom In", accelerator=f"{m}+", command=lambda: self.editor.zoom(1))
        view_menu.add_command(label="Zoom Out", accelerator=f"{m}-", command=lambda: self.editor.zoom(-1))
        view_menu.add_command(label="Actual Size", accelerator=f"{m}0", command=lambda: self.editor.zoom(0))
        view_menu.add_separator()
        for i, (key, title) in enumerate((("problems", "Problems"), ("symbols", "Symbol Table"),
                                          ("tokens", "Tokens"), ("report", "Report")), start=1):
            view_menu.add_command(label=title, accelerator=f"{m}{i}",
                                  command=lambda k=key: self.tabs.select(k))
        menubar.add_cascade(label="View", menu=view_menu)

        samples_menu = tk.Menu(menubar, tearoff=False)
        for sample in self.samples:
            samples_menu.add_command(label=sample.title, command=lambda s=sample: self.load_sample(s))
        menubar.add_cascade(label="Samples", menu=samples_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="Supported Checks", command=lambda: ChecksDialog(self.root, self.theme))
        help_menu.add_command(label=f"About {config.APP_SHORT}", command=lambda: AboutDialog(self.root, self.theme))
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.configure(menu=menubar)

    def _bind_shortcuts(self) -> None:
        mod = config.MOD
        bindings = {
            f"<{mod}-n>": self.new_file,
            f"<{mod}-o>": self.open_file,
            f"<{mod}-s>": self.save_file,
            f"<{mod}-S>": self.save_file_as,
            f"<{mod}-e>": self.export_report,
            f"<{mod}-Return>": self.analyze,
            "<F5>": self.analyze,
            "<F8>": lambda: self.jump_problem(1),
            "<Shift-F8>": lambda: self.jump_problem(-1),
            f"<{mod}-t>": self.theme.toggle,
            f"<{mod}-f>": self._focus_filter,
            f"<{mod}-equal>": lambda: self.editor.zoom(1),
            f"<{mod}-plus>": lambda: self.editor.zoom(1),
            f"<{mod}-minus>": lambda: self.editor.zoom(-1),
            f"<{mod}-0>": lambda: self.editor.zoom(0),
            f"<{mod}-1>": lambda: self.tabs.select("problems"),
            f"<{mod}-2>": lambda: self.tabs.select("symbols"),
            f"<{mod}-3>": lambda: self.tabs.select("tokens"),
            f"<{mod}-4>": lambda: self.tabs.select("report"),
        }
        if not config.IS_MAC:
            bindings["<Control-y>"] = lambda: self.editor.text.event_generate("<<Redo>>")

        for sequence, action in bindings.items():
            handler = lambda event, a=action: (a(), "break")[1]
            self.root.bind(sequence, handler)
            # bind on the editor too, so Tk's own Text shortcuts do not run first
            self.editor.text.bind(sequence, handler)

    # ---- tabs and navigation ----------------------------------------------------------------

    def _show_tab(self, key: str) -> None:
        self.pages[key].tkraise()

    def _focus_filter(self) -> None:
        self.tabs.select("problems")
        self.pages["problems"].focus_search()

    def _navigate(self, d: Diagnostic) -> None:
        self.editor.goto(d.line, d.column)

    def jump_problem(self, direction: int) -> None:
        if not self.result or not self.result.diagnostics:
            return
        current = int(self.editor.text.index("insert").split(".")[0])
        lines = sorted({d.line for d in self.result.diagnostics})
        if direction > 0:
            target = next((l for l in lines if l > current), lines[0])
        else:
            target = next((l for l in reversed(lines) if l < current), lines[-1])
        d = next(d for d in self.result.diagnostics if d.line == target)
        self.editor.goto(d.line, d.column)
        self.status.set_message(f"{config.CATEGORY_BY_KEY[d.category].label}: {d.message}",
                                "error" if d.severity == "error" else "warning")

    # ---- analysis ----------------------------------------------------------------------------

    def _on_modified(self) -> None:
        if not self.dirty:
            self.dirty = True
            self._update_title()
        if self._live_job:
            self.root.after_cancel(self._live_job)
            self._live_job = None
        if self.live.get():
            self._live_job = self.root.after(config.LIVE_ANALYSIS_DELAY_MS, self.analyze)

    def _live_changed(self) -> None:
        if self.live.get():
            self.analyze()

    def analyze(self) -> None:
        self._live_job = None
        source = self.editor.get_text()
        name = self.display_name
        self._generation += 1
        generation = self._generation

        self.header.set_busy(True)
        if not self.analyzer.available:
            self.status.set_message("Building the analyzer with make…", "busy")
        else:
            self.status.set_message("Analyzing…", "busy")

        future = self.executor.submit(self._run_analysis, source, name)
        self._wait(future, generation)

    def _run_analysis(self, source: str, name: str) -> tuple[AnalysisResult, str]:
        return self.analyzer.analyze(source, name), self.analyzer.report(source)

    def _wait(self, future: Future, generation: int) -> None:
        if not future.done():
            self.root.after(25, lambda: self._wait(future, generation))
            return
        if generation != self._generation:
            return  # a newer analysis was started; ignore this one
        self.header.set_busy(False)
        try:
            result, report = future.result()
        except AnalyzerError as exc:
            self.status.set_message("Analyzer unavailable", "error")
            if not self._error_shown:
                self._error_shown = True
                messagebox.showerror("Analyzer error", str(exc), parent=self.root)
            return
        self._error_shown = False
        self._show_result(result, report)

    def _show_result(self, result: AnalysisResult, report: str) -> None:
        self.result = result
        self.editor.show_diagnostics(result.diagnostics)
        for page in ("problems", "symbols", "tokens"):
            self.pages[page].show_result(result)
        self.pages["report"].set_report(report)

        n = len(result.diagnostics)
        self.tabs.set_badge("problems", str(n) if n else "")
        self.tabs.set_badge("symbols", str(len(result.symbols)) if result.symbols else "")
        self.tabs.set_badge("tokens", str(len(result.tokens)) if result.tokens else "")

        e, w = result.errors, result.warnings
        timing = f"in {result.elapsed_ms:.0f} ms"
        if not n:
            self.status.set_message(f"No problems found  ·  analyzed {timing}", "ok")
        else:
            state = "error" if e else "warning"
            self.status.set_message(
                f"{e} error{'s' * (e != 1)}, {w} warning{'s' * (w != 1)}  ·  analyzed {timing}", state)

    # ---- files ------------------------------------------------------------------------------------

    @property
    def display_name(self) -> str:
        if self.file_path:
            return self.file_path.name
        return self.sample_name or UNTITLED

    def _update_title(self) -> None:
        name = self.display_name
        self.root.title(f"{name}{' •' if self.dirty else ''} — {config.APP_NAME}")
        self.file_label.configure(text=name)
        if self.file_path:
            folder = str(self.file_path.parent)
            home = str(Path.home())
            where = "~" + folder[len(home):] if folder.startswith(home) else folder
        else:
            where = "Sample program (read-only copy)" if self.sample_name else "Not saved"
        self.path_label.configure(text=where)
        if self.dirty:
            self.dirty_label.pack(side="left", padx=(6, 0))
        else:
            self.dirty_label.pack_forget()

    def _confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        name = self.display_name
        answer = messagebox.askyesnocancel("Unsaved changes", f"Save changes to {name}?", parent=self.root)
        if answer is None:
            return False
        return self.save_file() if answer else True

    def _load_file(self, path: Path, as_sample: bool = False) -> None:
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            messagebox.showerror("Open failed", str(exc), parent=self.root)
            return
        self.editor.set_text(source)
        # samples open as untitled copies so the originals are not overwritten
        self.file_path = None if as_sample else path
        self.sample_name = path.name if as_sample else None
        self.dirty = False
        self.result = None
        self._update_title()
        self.status.set_message(f"Opened {path.name}", "idle")

    def new_file(self) -> None:
        if not self._confirm_discard():
            return
        self.editor.set_text('#include <stdio.h>\n\nint main() {\n    \n    return 0;\n}\n')
        self.editor.text.mark_set("insert", "4.4")
        self.file_path = None
        self.sample_name = None
        self.dirty = False
        self._update_title()
        self.analyze()

    def open_file(self) -> None:
        if not self._confirm_discard():
            return
        name = filedialog.askopenfilename(parent=self.root, title="Open C source file",
                                          filetypes=config.FILE_TYPES)
        if name:
            self._load_file(Path(name))
            self.analyze()

    def load_sample(self, sample: Sample) -> None:
        if not self._confirm_discard():
            return
        self._load_file(sample.path, as_sample=True)
        self.analyze()

    def save_file(self) -> bool:
        if self.file_path is None:
            return self.save_file_as()
        try:
            self.file_path.write_text(self.editor.get_text(), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Save failed", str(exc), parent=self.root)
            return False
        self.dirty = False
        self._update_title()
        self.status.set_message(f"Saved {self.file_path.name}", "ok")
        return True

    def save_file_as(self) -> bool:
        name = filedialog.asksaveasfilename(parent=self.root, title="Save C source file",
                                            defaultextension=".c", filetypes=config.FILE_TYPES,
                                            initialfile=self.file_path.name if self.file_path else UNTITLED)
        if not name:
            return False
        self.file_path = Path(name)
        self.sample_name = None
        return self.save_file()

    def export_report(self) -> None:
        base = self.file_path.stem if self.file_path else "untitled"
        name = filedialog.asksaveasfilename(parent=self.root, title="Export analysis report",
                                            defaultextension=".txt", initialfile=f"{base}_report.txt",
                                            filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not name:
            return
        try:
            report = self.analyzer.report(self.editor.get_text())
            Path(name).write_text(report, encoding="utf-8")
        except (AnalyzerError, OSError) as exc:
            messagebox.showerror("Export failed", str(exc), parent=self.root)
            return
        self.status.set_message(f"Report exported to {Path(name).name}", "ok")

    def quit(self) -> None:
        if self._confirm_discard():
            self.executor.shutdown(wait=False, cancel_futures=True)
            self.root.destroy()

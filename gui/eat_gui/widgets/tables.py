"""Read-only views of the analysis internals: symbol table, token stream
and the plain-text report in the proposal's TYPE | LINE | MESSAGE format."""
from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from typing import Callable, Sequence

from ..models import AnalysisResult
from ..theme import Theme
from .common import RoundedButton


@dataclass(frozen=True)
class Column:
    key: str
    title: str
    width: int
    anchor: str = "w"
    stretch: bool = False


class DataTable(tk.Frame):
    """A titled Treeview with themed rows; subclasses fill it from a result."""

    columns: Sequence[Column] = ()
    title = ""
    empty_text = "Run the analyzer to fill this table."

    def __init__(self, master, theme: Theme, on_activate: Callable[[int], None] | None = None):
        super().__init__(master)
        self.theme = theme
        self.on_activate = on_activate
        self.lines: dict[str, int] = {}

        head = tk.Frame(self)
        head.pack(fill="x", padx=16, pady=(14, 8))
        self.heading = tk.Label(head, text=self.title, anchor="w")
        self.heading.pack(side="left")
        self.count = tk.Label(head, anchor="e")
        self.count.pack(side="right")
        self.head = head

        body = tk.Frame(self)
        body.pack(fill="both", expand=True, padx=(16, 8), pady=(0, 16))
        self.tree = ttk.Treeview(body, style="EAT.Treeview", show="headings", selectmode="browse",
                                 columns=[c.key for c in self.columns])
        for c in self.columns:
            self.tree.heading(c.key, text=c.title.upper(), anchor=c.anchor)
            self.tree.column(c.key, width=c.width, minwidth=40, anchor=c.anchor, stretch=c.stretch)
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview,
                               style="EAT.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.body = body
        self.placeholder = tk.Label(body, text=self.empty_text)
        self.tree.bind("<Double-1>", self._activate)
        self.tree.bind("<Return>", self._activate)
        theme.subscribe(self.apply_theme)

    def apply_theme(self, theme: Theme) -> None:
        p, f = theme.palette, theme.fonts
        for w in (self, self.head, self.body):
            w.configure(bg=p.surface)
        self.heading.configure(bg=p.surface, fg=p.text, font=f.ui_bold)
        self.count.configure(bg=p.surface, fg=p.text_muted, font=f.ui_small)
        self.placeholder.configure(bg=p.surface, fg=p.text_muted, font=f.ui_small)
        self.style_rows(theme)

    def style_rows(self, theme: Theme) -> None:
        """Subclasses configure row tags here."""

    def _activate(self, _event=None) -> None:
        selection = self.tree.selection()
        if selection and self.on_activate and selection[0] in self.lines:
            self.on_activate(self.lines[selection[0]])

    def set_rows(self, rows: list[tuple[tuple, tuple[str, ...], int]], summary: str) -> None:
        """rows: (values, tags, source line)."""
        self.tree.delete(*self.tree.get_children())
        self.lines.clear()
        for values, tags, line in rows:
            iid = self.tree.insert("", "end", values=values, tags=tags)
            self.lines[iid] = line
        self.count.configure(text=summary)
        if rows:
            self.placeholder.place_forget()
        else:
            self.placeholder.place(relx=0.5, rely=0.4, anchor="center")

    def show_result(self, result: AnalysisResult | None) -> None:
        raise NotImplementedError


class SymbolTableView(DataTable):
    title = "Symbol Table"
    empty_text = "No symbols declared."
    columns = (
        Column("name", "Name", 80, stretch=True),
        Column("type", "Type", 50),
        Column("kind", "Kind", 70),
        Column("scope", "Scope", 80),
        Column("line", "Line", 44, "center"),
        Column("reads", "Reads", 50, "center"),
        Column("writes", "Writes", 54, "center"),
        Column("status", "Status", 84),
    )

    def style_rows(self, theme: Theme) -> None:
        p = theme.palette
        self.tree.tag_configure("unused", foreground=p.cat_fg("LOGICAL"))
        self.tree.tag_configure("function", foreground=p.syntax["builtin"])
        self.tree.tag_configure("used", foreground=p.text)

    def show_result(self, result: AnalysisResult | None) -> None:
        symbols = result.symbols if result else []
        rows = []
        for s in symbols:
            tag = "function" if s.kind == "function" else ("used" if s.reads else "unused")
            rows.append(((s.name, s.type, s.kind, s.scope, s.line, s.reads, s.writes, s.status),
                         (tag,), s.line))
        n = len(symbols)
        self.set_rows(rows, f"{n} symbol{'s' * (n != 1)}  ·  double-click to locate")


class TokenView(DataTable):
    title = "Token Stream"
    empty_text = "No tokens."
    columns = (
        Column("index", "#", 52, "center"),
        Column("pos", "Line:Col", 76, "center"),
        Column("kind", "Kind", 120),
        Column("lexeme", "Lexeme", 200, stretch=True),
    )

    KIND_COLORS = {
        "KEYWORD": "keyword", "BUILTIN": "builtin", "INT_CONST": "number",
        "FLOAT_CONST": "number", "CHAR_CONST": "char", "STRING": "string",
        "PREPROCESSOR": "preproc",
    }

    def style_rows(self, theme: Theme) -> None:
        p = theme.palette
        for kind, syntax_key in self.KIND_COLORS.items():
            self.tree.tag_configure(kind, foreground=p.syntax[syntax_key])
        self.tree.tag_configure("INVALID", foreground=p.cat_fg("LEXICAL"))
        self.tree.tag_configure("IDENTIFIER", foreground=p.text)
        self.tree.tag_configure("OPERATOR", foreground=p.text_muted)
        self.tree.tag_configure("PUNCTUATOR", foreground=p.text_muted)

    def show_result(self, result: AnalysisResult | None) -> None:
        tokens = result.tokens if result else []
        rows = [((i, f"{t.line}:{t.column}", t.kind, t.lexeme), (t.kind,), t.line)
                for i, t in enumerate(tokens, start=1)]
        invalid = sum(1 for t in tokens if t.kind == "INVALID")
        summary = f"{len(tokens)} tokens" + (f"  ·  {invalid} invalid" if invalid else "")
        self.set_rows(rows, summary)


class ReportView(tk.Frame):
    """The analyzer's terminal output, exactly as `eat file.c` prints it."""

    def __init__(self, master, theme: Theme, on_export: Callable[[], None]):
        super().__init__(master)
        self.theme = theme
        head = tk.Frame(self)
        head.pack(fill="x", padx=16, pady=(14, 8))
        self.heading = tk.Label(head, text="Analyzer Report", anchor="w")
        self.heading.pack(side="left")
        RoundedButton(head, theme, "Export…", on_export, variant="secondary",
                      padx=10, pady=4, tooltip="Save this report as a text file").pack(side="right")
        self.copy_button = RoundedButton(head, theme, "Copy", self.copy, variant="secondary",
                                         padx=10, pady=4)
        self.copy_button.pack(side="right", padx=(0, 6))
        self.head = head

        frame = tk.Frame(self, padx=1, pady=1)
        frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.text = tk.Text(frame, wrap="none", bd=0, highlightthickness=0, padx=12, pady=10,
                            state="disabled")
        self.text.pack(fill="both", expand=True)
        self.frame = frame
        theme.subscribe(self.apply_theme)

    def apply_theme(self, theme: Theme) -> None:
        p, f = theme.palette, theme.fonts
        for w in (self, self.head):
            w.configure(bg=p.surface)
        self.heading.configure(bg=p.surface, fg=p.text, font=f.ui_bold)
        self.frame.configure(bg=p.border)
        self.text.configure(bg=p.editor_bg, fg=p.editor_fg, font=f.code_small,
                            selectbackground=p.selection, insertbackground=p.text)
        for key in ("LEXICAL", "SYNTAX", "SEMANTIC", "LOGICAL"):
            self.text.tag_configure(key, foreground=p.cat_fg(key))
        self.text.tag_configure("header", foreground=p.text_faint)

    def set_report(self, report: str) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        for i, line in enumerate(report.splitlines()):
            key = line.split("|", 1)[0].strip()
            tag = "header" if i == 0 else key
            self.text.insert("end", line + "\n", (tag,))
        self.text.configure(state="disabled")

    def copy(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.text.get("1.0", "end-1c"))
        self.copy_button.configure_text("Copied ✓")
        self.after(1400, lambda: self.copy_button.configure_text("Copy"))

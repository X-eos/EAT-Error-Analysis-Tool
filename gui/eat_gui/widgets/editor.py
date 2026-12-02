"""Code editor: text area, line-number gutter with issue markers, syntax
highlighting, color-coded problem lines and hover explanations."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Iterable

from .. import config
from ..models import Diagnostic
from ..theme import Theme
from .common import Tooltip
from .highlighter import Highlighter


class _ObservedText(tk.Text):
    """tk.Text that emits <<Change>> after edits, cursor moves and scrolling."""

    _WATCHED = {"insert", "delete", "replace", "edit"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._orig = self._w + "_orig"
        self.tk.call("rename", self._w, self._orig)
        self.tk.createcommand(self._w, self._proxy)

    def _proxy(self, *args):
        try:
            result = self.tk.call((self._orig,) + args)
        except tk.TclError:
            # e.g. deleting "sel.first" with no selection; Tk's own bindings expect this
            return None
        if (args and (args[0] in self._WATCHED
                      or args[0:3] == ("mark", "set", "insert")
                      or args[0] in ("xview", "yview"))):
            self.event_generate("<<Change>>", when="tail")
        return result


class CodeEditor(tk.Frame):
    def __init__(self, master, theme: Theme,
                 on_modified: Callable[[], None] | None = None,
                 on_cursor: Callable[[int, int], None] | None = None):
        super().__init__(master)
        self.theme = theme
        self.on_modified = on_modified
        self.on_cursor = on_cursor
        self._diagnostics: list[tuple[str, Diagnostic]] = []   # (text mark, diagnostic)
        self._highlight_job = None
        self._flash_job = None
        self._hover_job = None

        self.gutter = tk.Canvas(self, width=56, highlightthickness=0, bd=0)
        self.text = _ObservedText(
            self, wrap="none", undo=True, autoseparators=True, maxundo=-1,
            bd=0, highlightthickness=0, padx=10, pady=8, spacing1=2, spacing3=2,
            tabstyle="wordprocessor", insertwidth=2, exportselection=True,
        )
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.text.yview,
                                  style="Editor.Vertical.TScrollbar")
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.text.xview,
                                  style="Editor.Horizontal.TScrollbar")
        self.text.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)

        self.gutter.grid(row=0, column=0, sticky="ns")
        self.text.grid(row=0, column=1, sticky="nsew")
        self.vbar.grid(row=0, column=2, sticky="ns")
        self.hbar.grid(row=1, column=1, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.highlighter = Highlighter(self.text)
        self.tooltip = Tooltip(self.text, theme, text=None)    # shown manually on hover
        self._hover_line = 0

        self.text.bind("<<Change>>", self._on_change)
        self.text.bind("<<Modified>>", self._on_modified)
        self.text.bind("<Configure>", lambda e: self._redraw_gutter())
        self.text.bind("<Tab>", self._on_tab)
        self.text.bind("<Shift-Tab>", self._on_shift_tab)
        if not config.IS_MAC:
            self.text.bind("<ISO_Left_Tab>", self._on_shift_tab)
        self.text.bind("<Return>", self._on_return)
        self.text.bind("<KeyRelease-braceright>", self._on_close_brace)
        self.text.bind("<Motion>", self._on_motion)
        self.text.bind("<Leave>", lambda e: self._hide_hover())
        self.text.bind(f"<{config.MOD}-a>", self._select_all)
        self.gutter.bind("<MouseWheel>", lambda e: self.text.event_generate(
            "<MouseWheel>", delta=e.delta))

        theme.subscribe(self.apply_theme)

    # ---- theme ------------------------------------------------------------------

    def apply_theme(self, theme: Theme) -> None:
        p, f = theme.palette, theme.fonts
        self.configure(bg=p.editor_bg)
        self.gutter.configure(bg=p.editor_bg)
        self.text.configure(
            bg=p.editor_bg, fg=p.editor_fg, insertbackground=p.cursor,
            selectbackground=p.selection, selectforeground=p.editor_fg,
            inactiveselectbackground=p.selection, font=f.code,
            tabs=(f.code.measure(" " * 4),),
        )
        self.text.tag_configure("current_line", background=p.current_line)
        for cat in config.CATEGORIES:
            self.text.tag_configure(f"issue_{cat.key}", background=p.cat_bg(cat.key))
            try:
                self.text.tag_configure(f"mark_{cat.key}", underline=True,
                                        underlinefg=p.cat_fg(cat.key))
            except tk.TclError:   # Tk < 8.6.11 has no underlinefg
                self.text.tag_configure(f"mark_{cat.key}", underline=True)
        self.text.tag_configure("flash", background=p.accent_soft)

        # priority: current line < warnings < errors < flash < selection
        self.text.tag_lower("current_line")
        for cat in reversed(config.CATEGORIES):
            self.text.tag_raise(f"issue_{cat.key}")
        self.text.tag_raise("flash")
        self.text.tag_raise("sel")
        self.highlighter.configure(p.syntax)
        self._redraw_gutter()

    def zoom(self, delta: int) -> None:
        if delta:
            self.theme.fonts.zoom(delta)
        else:
            self.theme.fonts.reset_zoom()
        self.apply_theme(self.theme)

    # ---- content ------------------------------------------------------------------

    def get_text(self) -> str:
        return self.text.get("1.0", "end-1c")

    def set_text(self, source: str) -> None:
        self.text.delete("1.0", "end")
        self.text.insert("1.0", source)
        self.text.edit_reset()
        self.text.edit_modified(False)
        self.text.mark_set("insert", "1.0")
        self.text.see("1.0")
        self.clear_diagnostics()
        self.highlighter.highlight()

    # ---- diagnostics -------------------------------------------------------------------

    def clear_diagnostics(self) -> None:
        for mark, _ in self._diagnostics:
            self.text.mark_unset(mark)
        self._diagnostics.clear()
        for cat in config.CATEGORIES:
            self.text.tag_remove(f"issue_{cat.key}", "1.0", "end")
            self.text.tag_remove(f"mark_{cat.key}", "1.0", "end")
        self._redraw_gutter()

    def show_diagnostics(self, diagnostics: Iterable[Diagnostic]) -> None:
        self.clear_diagnostics()
        last_line = int(self.text.index("end-1c").split(".")[0])
        for i, d in enumerate(diagnostics):
            line = min(max(d.line, 1), last_line)
            mark = f"diag{i}"
            col = max(d.column - 1, 0)
            self.text.mark_set(mark, f"{line}.{col}")
            self.text.mark_gravity(mark, "left")
            self._diagnostics.append((mark, d))
            self.text.tag_add(f"issue_{d.category}", f"{line}.0", f"{line}.0 lineend +1c")
            if d.column > 0:
                start = f"{line}.{col}"
                end = self.text.index(f"{start} wordend")
                if self.text.compare(end, "==", start) or self.text.compare(end, ">", f"{line}.0 lineend"):
                    end = f"{start} +1c"
                self.text.tag_add(f"mark_{d.category}", start, end)
        self._redraw_gutter()

    def _diagnostics_on(self, line: int) -> list[Diagnostic]:
        return [d for mark, d in self._diagnostics
                if int(self.text.index(mark).split(".")[0]) == line]

    def goto(self, line: int, column: int = 0) -> None:
        index = f"{line}.{max(column - 1, 0)}"
        self.text.mark_set("insert", index)
        self.text.see(index)
        self.text.focus_set()
        self.text.tag_remove("flash", "1.0", "end")
        self.text.tag_add("flash", f"{line}.0", f"{line}.0 lineend +1c")
        if self._flash_job:
            self.after_cancel(self._flash_job)
        self._flash_job = self.after(700, lambda: self.text.tag_remove("flash", "1.0", "end"))

    # ---- events ---------------------------------------------------------------------------

    def _on_change(self, _event=None) -> None:
        self._redraw_gutter()
        self.text.tag_remove("current_line", "1.0", "end")
        self.text.tag_add("current_line", "insert linestart", "insert lineend +1c")
        if self.on_cursor:
            line, col = (int(x) for x in self.text.index("insert").split("."))
            self.on_cursor(line, col + 1)

    def _on_modified(self, _event=None) -> None:
        if not self.text.edit_modified():
            return
        self.text.edit_modified(False)
        if self._highlight_job:
            self.after_cancel(self._highlight_job)
        self._highlight_job = self.after(80, self.highlighter.highlight)
        if self.on_modified:
            self.on_modified()

    def _current_indent(self) -> str:
        line = self.text.get("insert linestart", "insert lineend")
        return line[: len(line) - len(line.lstrip(" \t"))]

    def _on_tab(self, _event=None):
        if self.text.tag_ranges("sel"):
            self._indent_selection(+1)
        else:
            self.text.insert("insert", config.INDENT)
        return "break"

    def _on_shift_tab(self, _event=None):
        self._indent_selection(-1)
        return "break"

    def _indent_selection(self, direction: int) -> None:
        if self.text.tag_ranges("sel"):
            first = int(self.text.index("sel.first").split(".")[0])
            last = int(self.text.index("sel.last").split(".")[0])
        else:
            first = last = int(self.text.index("insert").split(".")[0])
        self.text.edit_separator()
        for line in range(first, last + 1):
            if direction > 0:
                self.text.insert(f"{line}.0", config.INDENT)
            else:
                head = self.text.get(f"{line}.0", f"{line}.{len(config.INDENT)}")
                strip = len(head) - len(head.lstrip(" "))
                if strip:
                    self.text.delete(f"{line}.0", f"{line}.{strip}")
        self.text.edit_separator()

    def _on_return(self, _event=None):
        indent = self._current_indent()
        before = self.text.get("insert linestart", "insert").rstrip()
        after = self.text.get("insert", "insert lineend").strip()
        self.text.edit_separator()
        if self.text.tag_ranges("sel"):
            self.text.delete("sel.first", "sel.last")
        if before.endswith("{"):
            if after.startswith("}"):
                self.text.insert("insert", "\n" + indent + config.INDENT + "\n" + indent)
                self.text.mark_set("insert", "insert -1l lineend")
            else:
                self.text.insert("insert", "\n" + indent + config.INDENT)
        else:
            self.text.insert("insert", "\n" + indent)
        self.text.see("insert")
        self.text.edit_separator()
        return "break"

    def _on_close_brace(self, _event=None):
        # "    }" typed on an otherwise empty line: dedent one level
        line = self.text.get("insert linestart", "insert lineend")
        if line.strip() == "}" and line.startswith(config.INDENT):
            self.text.delete("insert linestart", f"insert linestart +{len(config.INDENT)}c")

    def _select_all(self, _event=None):
        self.text.tag_add("sel", "1.0", "end-1c")
        return "break"

    # ---- hover explanations -------------------------------------------------------------------

    def _on_motion(self, event) -> None:
        line = int(self.text.index(f"@{event.x},{event.y}").split(".")[0])
        bbox = self.text.dlineinfo(f"{line}.0")
        if not bbox or not (bbox[1] <= event.y <= bbox[1] + bbox[3]):
            line = 0
        if line == self._hover_line:
            return
        self._hide_hover()
        self._hover_line = line
        issues = self._diagnostics_on(line) if line else []
        if issues:
            self._hover_job = self.after(350, lambda: self._show_hover(issues))

    def _show_hover(self, issues: list[Diagnostic]) -> None:
        text = "\n".join(f"{config.CATEGORY_BY_KEY[d.category].label}:  {d.message}" for d in issues)
        self.tooltip.show(text, self.winfo_pointerx() + 14, self.winfo_pointery() + 20)

    def _hide_hover(self) -> None:
        if self._hover_job:
            self.after_cancel(self._hover_job)
            self._hover_job = None
        self._hover_line = 0
        self.tooltip.hide()

    # ---- gutter -----------------------------------------------------------------------------

    def _line_categories(self) -> dict[int, str]:
        """Most severe category per line, following the issue tags as text moves."""
        result: dict[int, str] = {}
        for cat in reversed(config.CATEGORIES):         # errors overwrite warnings
            ranges = self.text.tag_ranges(f"issue_{cat.key}")
            for start, end in zip(ranges[0::2], ranges[1::2]):
                first = int(str(start).split(".")[0])
                last = int(self.text.index(f"{end} -1c").split(".")[0])
                for line in range(first, last + 1):
                    result[line] = cat.key
        return result

    def _redraw_gutter(self) -> None:
        p, f = self.theme.palette, self.theme.fonts
        g = self.gutter
        g.delete("all")
        total = int(self.text.index("end-1c").split(".")[0])
        width = f.code_small.measure("0" * max(3, len(str(total)))) + 30
        if int(g.cget("width")) != width:
            g.configure(width=width)

        current = int(self.text.index("insert").split(".")[0])
        markers = self._line_categories()
        index = self.text.index("@0,0")
        while True:
            info = self.text.dlineinfo(index)
            if info is None:
                break
            y, height = info[1], info[3]
            line = int(index.split(".")[0])
            middle = y + height / 2
            g.create_text(width - 10, middle, anchor="e", text=str(line), font=f.code_small,
                          fill=p.gutter_active if line == current else p.gutter_fg)
            if line in markers:
                color = p.cat_fg(markers[line])
                g.create_oval(6, middle - 4, 14, middle + 4, fill=color, outline=color)
            next_index = self.text.index(f"{index} +1line")
            if next_index == index:
                break
            index = next_index

"""Problems panel: category summary cards (also used as filters), the
problem table, a search box and a detail card with a plain-language hint."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from .. import config
from ..models import AnalysisResult, Diagnostic
from ..theme import Theme
from .common import dot_image


class CategoryCard(tk.Frame):
    """Shows the count for one category; clicking toggles the filter."""

    def __init__(self, master, theme: Theme, category: config.Category,
                 on_click: Callable[[str], None]):
        super().__init__(master, padx=1, pady=1, cursor="hand2")
        self.theme = theme
        self.category = category
        self.selected = False
        self.hover = False
        self.count = 0

        self.body = tk.Frame(self, padx=12, pady=10)
        self.body.pack(fill="both", expand=True)
        self.title = tk.Label(self.body, text=category.label.upper(), anchor="w")
        self.title.pack(fill="x")
        self.value = tk.Label(self.body, text="–", anchor="w")
        self.value.pack(fill="x")
        self.caption = tk.Label(self.body, text=category.description, anchor="w")
        self.caption.pack(fill="x")

        for w in (self, self.body, self.title, self.value, self.caption):
            w.bind("<Button-1>", lambda e: on_click(category.key))
            w.bind("<Enter>", lambda e: self._set_hover(True))
            w.bind("<Leave>", lambda e: self._set_hover(False))
        theme.subscribe(lambda t: self.redraw())

    def _set_hover(self, hover: bool) -> None:
        self.hover = hover
        self.redraw()

    def set_count(self, count: int | None) -> None:
        self.count = count or 0
        self.value.configure(text="–" if count is None else str(count))
        self.redraw()

    def set_selected(self, selected: bool) -> None:
        self.selected = selected
        self.redraw()

    def redraw(self) -> None:
        p, f = self.theme.palette, self.theme.fonts
        color = p.cat_fg(self.category.key)
        bg = p.surface_hover if (self.hover or self.selected) else p.surface_alt
        self.configure(bg=color if self.selected else p.border)
        self.body.configure(bg=bg)
        self.title.configure(bg=bg, fg=color, font=f.caption)
        self.value.configure(bg=bg, fg=p.text if self.count else p.text_faint, font=f.metric)
        self.caption.configure(bg=bg, fg=p.text_muted, font=f.ui_small)


class ProblemsPanel(tk.Frame):
    def __init__(self, master, theme: Theme, on_navigate: Callable[[Diagnostic], None]):
        super().__init__(master)
        self.theme = theme
        self.on_navigate = on_navigate
        self.result: AnalysisResult | None = None
        self.filter_key: str | None = None
        self.items: dict[str, Diagnostic] = {}
        self.images: dict[str, tk.PhotoImage] = {}

        # summary + search
        top = tk.Frame(self)
        top.pack(fill="x", padx=16, pady=(14, 10))
        self.summary = tk.Label(top, anchor="w")
        self.summary.pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self._refresh_rows())
        self.search_box = tk.Frame(top, padx=1, pady=1)
        self.search_box.pack(side="right")
        self.search = tk.Entry(self.search_box, textvariable=self.search_var, width=22,
                               relief="flat", bd=0, highlightthickness=0)
        self.search.pack(ipady=5, padx=8)
        self._placeholder = "Filter problems…"
        self._show_placeholder()
        self.search.bind("<FocusIn>", self._hide_placeholder)
        self.search.bind("<FocusOut>", lambda e: self._show_placeholder())

        # category cards
        cards = tk.Frame(self)
        cards.pack(fill="x", padx=12)
        self.cards: dict[str, CategoryCard] = {}
        for i, cat in enumerate(config.CATEGORIES):
            card = CategoryCard(cards, theme, cat, self._toggle_filter)
            card.grid(row=0, column=i, sticky="nsew", padx=4)
            cards.grid_columnconfigure(i, weight=1, uniform="cards")
            self.cards[cat.key] = card
        self.cards_frame = cards

        self.filter_label = tk.Label(self, anchor="w")
        self.filter_label.pack(fill="x", padx=16, pady=(12, 4))

        # detail card (packed at the bottom first, so the table never squeezes it out)
        self.detail = tk.Frame(self, padx=1, pady=1)
        self.detail.pack(side="bottom", fill="x", padx=16, pady=(8, 16))

        # table
        table = tk.Frame(self)
        table.pack(fill="both", expand=True, padx=(16, 8))
        self.tree = ttk.Treeview(table, style="EAT.Treeview", columns=("line", "message"),
                                 show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="TYPE", anchor="w")
        self.tree.heading("line", text="LINE", anchor="center")
        self.tree.heading("message", text="MESSAGE", anchor="w")
        self.tree.column("#0", width=118, minwidth=100, stretch=False, anchor="w")
        self.tree.column("line", width=56, minwidth=48, stretch=False, anchor="center")
        self.tree.column("message", width=320, minwidth=160, stretch=True, anchor="w")
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview,
                               style="EAT.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Return>", lambda e: self._navigate_selected())
        self.table = table

        self.empty = tk.Frame(table)
        self.empty_icon = tk.Label(self.empty)
        self.empty_icon.pack()
        self.empty_title = tk.Label(self.empty)
        self.empty_title.pack(pady=(6, 2))
        self.empty_text = tk.Label(self.empty, justify="center")
        self.empty_text.pack()

        inner = tk.Frame(self.detail, padx=14, pady=12)
        inner.pack(fill="both", expand=True)
        self.detail_inner = inner
        head = tk.Frame(inner)
        head.pack(fill="x")
        self.badge = tk.Label(head, padx=8, pady=2)
        self.badge.pack(side="left")
        self.where = tk.Label(head, padx=10)
        self.where.pack(side="left")
        self.goto_link = tk.Label(head, text="Go to line  →", cursor="hand2")
        self.goto_link.pack(side="right")
        self.goto_link.bind("<Button-1>", lambda e: self._navigate_selected())
        self.detail_message = tk.Label(inner, anchor="w", justify="left")
        self.detail_message.pack(fill="x", pady=(10, 4))
        self.detail_hint = tk.Label(inner, anchor="w", justify="left")
        self.detail_hint.pack(fill="x")
        self.detail_head = head
        inner.bind("<Configure>", self._rewrap)

        theme.subscribe(self.apply_theme)
        self.show_result(None)

    # ---- theme ---------------------------------------------------------------------

    def apply_theme(self, theme: Theme) -> None:
        p, f = theme.palette, theme.fonts
        for w in (self, self.cards_frame, self.table, self.summary.master, self.empty):
            w.configure(bg=p.surface)
        self.summary.configure(bg=p.surface, fg=p.text, font=f.ui_bold)
        self.filter_label.configure(bg=p.surface, fg=p.text_faint, font=f.caption)
        self.search_box.configure(bg=p.border)
        self.search.configure(bg=p.surface_alt, insertbackground=p.text, font=f.ui_small,
                              fg=p.text_faint if self._placeholder_shown else p.text)
        self.empty_icon.configure(bg=p.surface, fg=p.success, font=f.metric)
        self.empty_title.configure(bg=p.surface, fg=p.text, font=f.ui_bold)
        self.empty_text.configure(bg=p.surface, fg=p.text_muted, font=f.ui_small)

        self.detail.configure(bg=p.border)
        for w in (self.detail_inner, self.detail_head, self.where, self.detail_message,
                  self.detail_hint, self.goto_link):
            w.configure(bg=p.surface_alt)
        self.where.configure(fg=p.text_muted, font=f.ui_small)
        self.goto_link.configure(fg=p.accent, font=f.ui_small)
        self.detail_message.configure(fg=p.text, font=f.ui_bold)
        self.detail_hint.configure(fg=p.text_muted, font=f.ui)

        self.images = {c.key: dot_image(self, p.cat_fg(c.key)) for c in config.CATEGORIES}
        for c in config.CATEGORIES:
            self.tree.tag_configure(c.key, foreground=p.text)
        self._refresh_rows()

    # ---- search placeholder ------------------------------------------------------------

    _placeholder_shown = False

    def _show_placeholder(self) -> None:
        if not self.search_var.get():
            self._placeholder_shown = True
            self.search.insert(0, self._placeholder)
            self.search.configure(fg=self.theme.palette.text_faint)

    def _hide_placeholder(self, _event=None) -> None:
        if self._placeholder_shown:
            self._placeholder_shown = False
            self.search.delete(0, "end")
            self.search.configure(fg=self.theme.palette.text)

    def _query(self) -> str:
        return "" if self._placeholder_shown else self.search_var.get().strip().lower()

    # ---- data ---------------------------------------------------------------------------

    def show_result(self, result: AnalysisResult | None) -> None:
        self.result = result
        for key, card in self.cards.items():
            card.set_count(None if result is None else result.counts.get(key, 0))
        if result is None:
            self.summary.configure(text="Not analyzed yet")
        elif not result.diagnostics:
            self.summary.configure(text="No problems found")
        else:
            e, w = result.errors, result.warnings
            self.summary.configure(
                text=f"{e} error{'s' * (e != 1)}  ·  {w} warning{'s' * (w != 1)}")
        self._refresh_rows()

    def _toggle_filter(self, key: str) -> None:
        self.filter_key = None if self.filter_key == key else key
        for k, card in self.cards.items():
            card.set_selected(k == self.filter_key)
        self._refresh_rows()

    def _visible(self) -> list[Diagnostic]:
        if not self.result:
            return []
        query = self._query()
        return [d for d in self.result.diagnostics
                if (self.filter_key is None or d.category == self.filter_key)
                and (not query or query in d.message.lower() or query in d.category.lower())]

    def _refresh_rows(self) -> None:
        if not hasattr(self, "tree"):
            return
        self.tree.delete(*self.tree.get_children())
        self.items.clear()
        rows = self._visible()
        for i, d in enumerate(rows):
            label = config.CATEGORY_BY_KEY[d.category].label
            iid = self.tree.insert("", "end", text=f"  {label}", image=self.images.get(d.category, ""),
                                   values=(d.line, d.message), tags=(d.category,))
            self.items[iid] = d

        if self.filter_key:
            name = config.CATEGORY_BY_KEY[self.filter_key].label.upper()
            self.filter_label.configure(text=f"SHOWING {name} ONLY  ·  CLICK THE CARD AGAIN TO SHOW ALL")
        else:
            total = len(self.result.diagnostics) if self.result else 0
            self.filter_label.configure(text=f"ALL PROBLEMS  ·  {len(rows)} OF {total}" if total else "PROBLEMS")
        self._update_empty_state(rows)
        if rows:
            first = self.tree.get_children()[0]
            self.tree.selection_set(first)
            self._show_detail(self.items[first])
        else:
            self._show_detail(None)

    def _update_empty_state(self, rows: list[Diagnostic]) -> None:
        if rows:
            self.empty.place_forget()
            return
        if self.result is None:
            icon, title, text = "▶", "Ready to analyze", \
                f"Press Analyze ({config.MOD_LABEL}Enter) to check your program."
        elif not self.result.diagnostics:
            icon, title, text = "✓", "No problems found", \
                "The program passed lexical, syntax,\nsemantic and logical analysis."
        else:
            icon, title, text = "∅", "Nothing matches", "Try another filter or search term."
        self.empty_icon.configure(text=icon,
                                  fg=self.theme.palette.success if icon == "✓" else self.theme.palette.text_faint)
        self.empty_title.configure(text=title)
        self.empty_text.configure(text=text)
        self.empty.place(relx=0.5, rely=0.42, anchor="center")

    # ---- selection and details ----------------------------------------------------------------

    def _on_select(self, _event=None) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        d = self.items.get(selection[0])
        self._show_detail(d)
        if d and self.focus_get() == self.tree:
            self.on_navigate(d)

    def _navigate_selected(self) -> None:
        selection = self.tree.selection()
        if selection and selection[0] in self.items:
            self.on_navigate(self.items[selection[0]])

    def _show_detail(self, d: Diagnostic | None) -> None:
        p = self.theme.palette
        if d is None:
            self.detail.pack_forget()
            return
        if not self.detail.winfo_manager():
            self.detail.pack(side="bottom", fill="x", padx=16, pady=(8, 16), before=self.table)
        cat = config.CATEGORY_BY_KEY[d.category]
        self.badge.configure(text=f"{cat.label.upper()} {cat.severity.upper()}",
                             fg=p.cat_fg(d.category), bg=p.cat_bg(d.category),
                             font=self.theme.fonts.caption)
        where = f"Line {d.line}" + (f"  ·  Column {d.column}" if d.column else "")
        self.where.configure(text=where)
        self.detail_message.configure(text=d.message)
        self.detail_hint.configure(text=f"Hint:  {d.hint}" if d.hint else "")
        if d.hint:
            self.detail_hint.pack(fill="x")
        else:
            self.detail_hint.pack_forget()

    def _rewrap(self, event) -> None:
        width = max(event.width - 30, 200)
        self.detail_message.configure(wraplength=width)
        self.detail_hint.configure(wraplength=width)

    def focus_search(self) -> None:
        self.search.focus_set()

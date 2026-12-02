"""Colors, fonts and ttk styles.

Every widget gets its colors from the active Palette. Components register a
callback with Theme.subscribe() and are re-colored when the user switches
between the dark and light themes.
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, field
from tkinter import ttk
from typing import Callable


@dataclass(frozen=True)
class Palette:
    name: str
    window: str
    surface: str
    surface_alt: str
    surface_hover: str
    border: str
    text: str
    text_muted: str
    text_faint: str
    accent: str
    accent_hover: str
    accent_text: str
    accent_soft: str
    success: str
    editor_bg: str
    editor_fg: str
    gutter_fg: str
    gutter_active: str
    current_line: str
    selection: str
    cursor: str
    scroll_thumb: str
    scroll_thumb_hover: str
    syntax: dict[str, str] = field(default_factory=dict)
    # category key -> (foreground, line background)
    category: dict[str, tuple[str, str]] = field(default_factory=dict)

    def cat_fg(self, key: str) -> str:
        return self.category.get(key, (self.text, self.surface))[0]

    def cat_bg(self, key: str) -> str:
        return self.category.get(key, (self.text, self.surface))[1]


DARK = Palette(
    name="dark",
    window="#0d1017",
    surface="#151922",
    surface_alt="#1b202b",
    surface_hover="#232937",
    border="#262c3a",
    text="#e6e9f0",
    text_muted="#9ba4b6",
    text_faint="#5d6678",
    accent="#4c8dff",
    accent_hover="#6aa1ff",
    accent_text="#ffffff",
    accent_soft="#1c2b47",
    success="#4ade80",
    editor_bg="#11151d",
    editor_fg="#d5dbe6",
    gutter_fg="#4a5366",
    gutter_active="#c9d1e0",
    current_line="#171c26",
    selection="#27406b",
    cursor="#ffcc66",
    scroll_thumb="#2c3342",
    scroll_thumb_hover="#3a4356",
    syntax={
        "keyword": "#c792ea",
        "type": "#82aaff",
        "builtin": "#ffcb6b",
        "number": "#f78c6c",
        "string": "#c3e88d",
        "char": "#c3e88d",
        "comment": "#5f6b82",
        "preproc": "#89ddff",
    },
    category={
        "LEXICAL": ("#c084fc", "#2a2140"),
        "SYNTAX": ("#f87171", "#3a1d24"),
        "SEMANTIC": ("#fb923c", "#3a281a"),
        "LOGICAL": ("#facc15", "#34301a"),
    },
)

LIGHT = Palette(
    name="light",
    window="#eef1f6",
    surface="#ffffff",
    surface_alt="#f5f7fb",
    surface_hover="#e9edf5",
    border="#dce1ea",
    text="#1d2330",
    text_muted="#5a6478",
    text_faint="#9aa3b4",
    accent="#2f6fed",
    accent_hover="#1d5bd6",
    accent_text="#ffffff",
    accent_soft="#e3ecfe",
    success="#16a34a",
    editor_bg="#ffffff",
    editor_fg="#1d2330",
    gutter_fg="#a5adbd",
    gutter_active="#1d2330",
    current_line="#f4f7fc",
    selection="#cfe0ff",
    cursor="#1d2330",
    scroll_thumb="#d3d9e3",
    scroll_thumb_hover="#bcc4d2",
    syntax={
        "keyword": "#8b3fd9",
        "type": "#1f62d6",
        "builtin": "#b45309",
        "number": "#c2410c",
        "string": "#15803d",
        "char": "#15803d",
        "comment": "#8a94a6",
        "preproc": "#0e7490",
    },
    category={
        "LEXICAL": ("#9333ea", "#f3e8ff"),
        "SYNTAX": ("#dc2626", "#fde5e5"),
        "SEMANTIC": ("#ea580c", "#ffedd8"),
        "LOGICAL": ("#b7791f", "#fdf5c4"),
    },
)

MONO_CANDIDATES = ("JetBrains Mono", "SF Mono", "Menlo", "Cascadia Code", "Consolas",
                   "DejaVu Sans Mono", "Liberation Mono", "Courier New")


class Fonts:
    def __init__(self, root: tk.Misc, code_size: int = 13):
        families = set(tkfont.families(root))
        mono = next((f for f in MONO_CANDIDATES if f in families), "TkFixedFont")
        ui = tkfont.nametofont("TkDefaultFont").actual("family")

        self.ui = tkfont.Font(root, family=ui, size=12)
        self.ui_small = tkfont.Font(root, family=ui, size=11)
        self.ui_bold = tkfont.Font(root, family=ui, size=12, weight="bold")
        self.caption = tkfont.Font(root, family=ui, size=10, weight="bold")
        self.title = tkfont.Font(root, family=ui, size=15, weight="bold")
        self.metric = tkfont.Font(root, family=ui, size=20, weight="bold")
        self.icon = tkfont.Font(root, family=ui, size=14)
        self.code = tkfont.Font(root, family=mono, size=code_size)
        self.code_small = tkfont.Font(root, family=mono, size=11)

    def zoom(self, delta: int) -> None:
        size = max(9, min(28, int(self.code.actual("size")) + delta))
        self.code.configure(size=size)

    def reset_zoom(self) -> None:
        self.code.configure(size=13)


class Theme:
    def __init__(self, root: tk.Tk, dark: bool = True):
        self.root = root
        self.fonts = Fonts(root)
        self.palette = DARK if dark else LIGHT
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self._listeners: list[Callable[["Theme"], None]] = []
        self._apply()

    @property
    def is_dark(self) -> bool:
        return self.palette is DARK

    def subscribe(self, callback: Callable[["Theme"], None]) -> None:
        """Call `callback(theme)` now and whenever the theme changes."""
        self._listeners.append(callback)
        callback(self)

    def toggle(self) -> None:
        self.palette = LIGHT if self.is_dark else DARK
        self._apply()
        for callback in list(self._listeners):
            callback(self)

    # ---- ttk -----------------------------------------------------------------

    def _apply(self) -> None:
        p, s, f = self.palette, self.style, self.fonts
        self.root.configure(bg=p.window)

        s.configure(".", background=p.surface, foreground=p.text, fieldbackground=p.surface,
                    bordercolor=p.border, lightcolor=p.surface, darkcolor=p.surface,
                    troughcolor=p.surface, focuscolor=p.accent, font=f.ui)

        # tables without borders
        s.layout("EAT.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        row_height = int(f.ui.metrics("linespace") * 2.0)
        s.configure("EAT.Treeview", background=p.surface, fieldbackground=p.surface,
                    foreground=p.text, rowheight=row_height, borderwidth=0, relief="flat",
                    font=f.ui, indent=0)
        s.map("EAT.Treeview",
              background=[("selected", p.accent_soft)],
              foreground=[("selected", p.text)])
        s.configure("EAT.Treeview.Heading", background=p.surface, foreground=p.text_faint,
                    relief="flat", borderwidth=0, font=f.caption, padding=(8, 6),
                    lightcolor=p.surface, darkcolor=p.surface, bordercolor=p.border)
        s.map("EAT.Treeview.Heading",
              background=[("active", p.surface_hover)],
              foreground=[("active", p.text)])

        # slim scrollbars without arrows: "EAT" for panels, "Editor" for the code view
        for prefix, trough in (("EAT", p.surface), ("Editor", p.editor_bg)):
            for orient, sticky in (("Vertical", "ns"), ("Horizontal", "ew")):
                name = f"{prefix}.{orient}.TScrollbar"
                s.layout(name, [(f"{orient}.Scrollbar.trough", {
                    "sticky": sticky,
                    "children": [(f"{orient}.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})],
                })])
                s.configure(name, troughcolor=trough, background=p.scroll_thumb,
                            bordercolor=trough, lightcolor=p.scroll_thumb,
                            darkcolor=p.scroll_thumb, gripcount=0, relief="flat",
                            borderwidth=0, arrowsize=9, width=9)
                s.map(name, background=[("active", p.scroll_thumb_hover),
                                        ("pressed", p.scroll_thumb_hover)])

"""Bottom status bar: analysis status, cursor position and file info."""
from __future__ import annotations

import tkinter as tk

from .. import config
from ..theme import Theme

STATES = ("idle", "busy", "ok", "warning", "error")


class StatusBar(tk.Frame):
    def __init__(self, master, theme: Theme):
        super().__init__(master, padx=14, pady=5)
        self.theme = theme
        self.state = "idle"

        self.dot = tk.Canvas(self, width=10, height=10, highlightthickness=0, bd=0)
        self.dot.pack(side="left", padx=(0, 8))
        self.message = tk.Label(self, text="Ready", anchor="w")
        self.message.pack(side="left")

        self.right_labels = []
        for text in (f"Analyzer v{config.VERSION}", "UTF-8", "Mini C"):
            label = tk.Label(self, text=text, padx=10)
            label.pack(side="right")
            self.right_labels.append(label)
        self.position = tk.Label(self, text="Ln 1, Col 1", padx=10)
        self.position.pack(side="right")
        self.right_labels.append(self.position)
        theme.subscribe(self.apply_theme)

    def set_message(self, text: str, state: str = "idle") -> None:
        self.state = state if state in STATES else "idle"
        self.message.configure(text=text)
        self._draw_dot()

    def set_position(self, line: int, column: int) -> None:
        self.position.configure(text=f"Ln {line}, Col {column}")

    def _draw_dot(self) -> None:
        p = self.theme.palette
        color = {
            "idle": p.text_faint, "busy": p.accent, "ok": p.success,
            "warning": p.cat_fg("LOGICAL"), "error": p.cat_fg("SYNTAX"),
        }[self.state]
        self.dot.delete("all")
        self.dot.create_oval(1, 1, 9, 9, fill=color, outline=color)

    def apply_theme(self, theme: Theme) -> None:
        p, f = theme.palette, theme.fonts
        self.configure(bg=p.surface)
        self.dot.configure(bg=p.surface)
        self.message.configure(bg=p.surface, fg=p.text_muted, font=f.ui_small)
        for label in self.right_labels:
            label.configure(bg=p.surface, fg=p.text_faint, font=f.ui_small)
        self._draw_dot()

"""Top bar: brand, file actions, samples menu, live toggle, theme and Analyze."""
from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from typing import Callable

from .. import config
from ..samples import Sample
from ..theme import Theme
from .common import RoundedButton, ToggleSwitch, app_icon


@dataclass
class HeaderActions:
    new: Callable[[], None]
    open: Callable[[], None]
    save: Callable[[], None]
    load_sample: Callable[[Sample], None]
    analyze: Callable[[], None]
    toggle_theme: Callable[[], None]
    live_changed: Callable[[], None]


class Header(tk.Frame):
    def __init__(self, master, theme: Theme, actions: HeaderActions,
                 samples: list[Sample], live: tk.BooleanVar):
        super().__init__(master, padx=16, pady=10)
        self.theme = theme
        self.actions = actions
        self.samples = samples

        # brand
        brand = tk.Frame(self)
        brand.pack(side="left")
        self.logo = tk.Label(brand)
        self.logo.pack(side="left", padx=(0, 10))
        text = tk.Frame(brand)
        text.pack(side="left")
        self.title = tk.Label(text, text=config.APP_NAME, anchor="w")
        self.title.pack(anchor="w")
        self.subtitle = tk.Label(text, text=f"{config.APP_TAGLINE}  ·  v{config.VERSION}", anchor="w")
        self.subtitle.pack(anchor="w")
        self.brand_frames = (brand, text)

        self.sep1 = tk.Frame(self, width=1)
        self.sep1.pack(side="left", fill="y", padx=18, pady=4)

        # file actions
        m = config.MOD_LABEL
        files = tk.Frame(self)
        files.pack(side="left")
        RoundedButton(files, theme, "New", actions.new, variant="ghost",
                      tooltip=f"New file ({m}N)").pack(side="left")
        RoundedButton(files, theme, "Open…", actions.open, variant="ghost",
                      tooltip=f"Open a .c file ({m}O)").pack(side="left", padx=2)
        RoundedButton(files, theme, "Save", actions.save, variant="ghost",
                      tooltip=f"Save ({m}S)").pack(side="left")
        self.samples_button = RoundedButton(files, theme, "Samples  ▾", self._show_samples,
                                            variant="ghost", tooltip="Load a demonstration program")
        self.samples_button.pack(side="left", padx=2)
        self.files = files

        # right side
        right = tk.Frame(self)
        right.pack(side="right")
        self.analyze_button = RoundedButton(right, theme, "▶  Analyze", actions.analyze,
                                            variant="primary", padx=18,
                                            tooltip=f"Run all four phases ({m}Enter / F5)")
        self.analyze_button.pack(side="right")
        self.theme_button = RoundedButton(right, theme, "", actions.toggle_theme, variant="ghost",
                                          tooltip="Switch light / dark theme", padx=10)
        self.theme_button.pack(side="right", padx=(0, 10))
        ToggleSwitch(right, theme, "Live", live, command=actions.live_changed,
                     tooltip="Re-analyze automatically while you type").pack(side="right", padx=(0, 12))
        self.right = right

        self.menu = tk.Menu(self, tearoff=False)
        for sample in samples:
            self.menu.add_command(label=sample.title, command=lambda s=sample: actions.load_sample(s))

        theme.subscribe(self.apply_theme)

    def _show_samples(self) -> None:
        b = self.samples_button
        try:
            self.menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height() + 4)
        finally:
            self.menu.grab_release()

    def set_busy(self, busy: bool) -> None:
        self.analyze_button.configure_text("Analyzing…" if busy else "▶  Analyze")

    def apply_theme(self, theme: Theme) -> None:
        p, f = theme.palette, theme.fonts
        for w in (self, *self.brand_frames, self.files, self.right):
            w.configure(bg=p.surface)
        self._icon = app_icon(self, size=36, accent=p.accent)
        self.logo.configure(image=self._icon, bg=p.surface)
        self.title.configure(bg=p.surface, fg=p.text, font=f.title)
        self.subtitle.configure(bg=p.surface, fg=p.text_muted, font=f.ui_small)
        self.sep1.configure(bg=p.border)
        self.theme_button.configure_text("☀" if theme.is_dark else "☾")
        self.menu.configure(bg=p.surface_alt, fg=p.text, activebackground=p.accent,
                            activeforeground=p.accent_text, font=f.ui, bd=0)

"""Small reusable widgets: rounded buttons, toggle switch, tab bar, tooltip
and anti-aliased icons (rendered to PNG in memory, no Pillow needed)."""
from __future__ import annotations

import base64
import struct
import tkinter as tk
import zlib
from typing import Callable

from ..theme import Theme

# ---- image helpers -----------------------------------------------------------


def _hex_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def _png(width: int, height: int, rgba_rows: list[bytes]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rgba_rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def render_image(master: tk.Misc, width: int, height: int,
                 painter: Callable[[float, float], tuple[str, float] | None],
                 supersample: int = 4) -> tk.PhotoImage:
    """Render `painter(x, y) -> (color, alpha)` with anti-aliasing."""
    rows = []
    n = supersample
    for py in range(height):
        row = bytearray()
        for px in range(width):
            r = g = b = 0.0
            alpha = 0.0
            for sy in range(n):
                for sx in range(n):
                    hit = painter(px + (sx + 0.5) / n, py + (sy + 0.5) / n)
                    if hit:
                        cr, cg, cb = _hex_rgb(hit[0])
                        a = hit[1]
                        r += cr * a
                        g += cg * a
                        b += cb * a
                        alpha += a
            if alpha:
                row += bytes((int(r / alpha), int(g / alpha), int(b / alpha),
                              int(255 * alpha / (n * n))))
            else:
                row += b"\x00\x00\x00\x00"
        rows.append(bytes(row))
    data = base64.b64encode(_png(width, height, rows))
    return tk.PhotoImage(master=master, data=data)


def dot_image(master: tk.Misc, color: str, size: int = 14, diameter: float = 8) -> tk.PhotoImage:
    c = size / 2
    r2 = (diameter / 2) ** 2
    return render_image(master, size, size,
                        lambda x, y: (color, 1.0) if (x - c) ** 2 + (y - c) ** 2 <= r2 else None)


def _in_round_rect(x: float, y: float, x0: float, y0: float, x1: float, y1: float, r: float) -> bool:
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def app_icon(master: tk.Misc, size: int = 64, accent: str = "#4c8dff") -> tk.PhotoImage:
    """Rounded square with code lines and an error marker."""
    s = size
    lines = [(0.22, 0.30, 0.62), (0.22, 0.47, 0.78), (0.22, 0.64, 0.50)]

    def paint(x: float, y: float):
        u, v = x / s, y / s
        if (u - 0.74) ** 2 + (v - 0.70) ** 2 <= 0.13 ** 2:
            return "#ff5d5d", 1.0
        for x0, yy, x1 in lines:
            if _in_round_rect(u, v, x0, yy - 0.045, x1, yy + 0.045, 0.045):
                return "#ffffff", 1.0
        if _in_round_rect(u, v, 0.04, 0.04, 0.96, 0.96, 0.22):
            return accent, 1.0
        return None

    return render_image(master, s, s, paint, supersample=3)


def round_rect_points(x0: float, y0: float, x1: float, y1: float, r: float) -> list[float]:
    """Polygon points for a smooth rounded rectangle on a Canvas."""
    return [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
            x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]


# ---- tooltip -------------------------------------------------------------------


class Tooltip:
    """Hover tooltip; `text` may be a string or a callable returning one.
    With text=None nothing is bound and the owner calls show()/hide()."""

    def __init__(self, widget: tk.Widget, theme: Theme, text, delay: int = 450):
        self.widget = widget
        self.theme = theme
        self.text = text
        self.delay = delay
        self._job = None
        self._tip: tk.Toplevel | None = None
        if text is not None:
            widget.bind("<Enter>", self._schedule, add="+")
            widget.bind("<Leave>", self.hide, add="+")
            widget.bind("<ButtonPress>", self.hide, add="+")

    def _schedule(self, _event=None):
        self.hide()
        self._job = self.widget.after(self.delay, self._show_at_pointer)

    def _show_at_pointer(self):
        x = self.widget.winfo_pointerx() + 12
        y = self.widget.winfo_pointery() + 18
        text = self.text() if callable(self.text) else self.text
        if text:
            self.show(text, x, y)

    def show(self, text: str, x: int, y: int):
        self.hide()
        p, f = self.theme.palette, self.theme.fonts
        tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        try:
            tip.wm_attributes("-topmost", True)
        except tk.TclError:
            pass
        frame = tk.Frame(tip, bg=p.border, padx=1, pady=1)
        frame.pack()
        tk.Label(frame, text=text, justify="left", bg=p.surface_alt, fg=p.text, font=f.ui_small,
                 padx=10, pady=6, wraplength=420).pack()
        tip.wm_geometry(f"+{x}+{y}")
        self._tip = tip

    def hide(self, _event=None):
        if self._job:
            self.widget.after_cancel(self._job)
            self._job = None
        if self._tip:
            self._tip.destroy()
            self._tip = None


# ---- rounded button ------------------------------------------------------------


class RoundedButton(tk.Canvas):
    """Canvas-drawn button. Variants: primary, secondary, ghost."""

    def __init__(self, master, theme: Theme, text: str, command: Callable[[], None] | None = None,
                 variant: str = "secondary", tooltip: str | None = None, surface: str = "surface",
                 padx: int = 14, pady: int = 7, radius: int = 8, font=None):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2")
        self.theme = theme
        self.text = text
        self.command = command
        self.variant = variant
        self.surface = surface
        self.padx, self.pady, self.radius = padx, pady, radius
        self.font = font
        self._hover = False
        self._pressed = False
        self.enabled = True

        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False, pressed=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(pressed=True))
        self.bind("<ButtonRelease-1>", self._release)
        if tooltip:
            Tooltip(self, theme, tooltip)
        theme.subscribe(lambda t: self.redraw())

    def configure_text(self, text: str) -> None:
        self.text = text
        self.redraw()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self.redraw()

    def _set(self, hover=None, pressed=None):
        if hover is not None:
            self._hover = hover
        if pressed is not None:
            self._pressed = pressed
        self.redraw()

    def _release(self, event):
        inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        self._set(pressed=False)
        if inside and self.enabled and self.command:
            self.command()

    def _colors(self):
        p = self.theme.palette
        if not self.enabled:
            return p.surface_alt, p.text_faint, p.border
        if self.variant == "primary":
            fill = p.accent_hover if (self._hover or self._pressed) else p.accent
            return fill, p.accent_text, fill
        if self.variant == "ghost":
            fill = p.surface_hover if self._hover else getattr(p, self.surface)
            return fill, p.text if self._hover else p.text_muted, fill
        fill = p.surface_hover if self._hover else p.surface_alt
        return fill, p.text, p.border

    def redraw(self):
        p = self.theme.palette
        font = self.font or self.theme.fonts.ui
        width = font.measure(self.text) + 2 * self.padx
        height = font.metrics("linespace") + 2 * self.pady
        self.configure(width=width, height=height, bg=getattr(p, self.surface))
        self.delete("all")
        fill, fg, outline = self._colors()
        offset = 1 if self._pressed else 0
        self.create_polygon(round_rect_points(1, 1, width - 1, height - 1, self.radius),
                            smooth=True, fill=fill, outline=outline)
        self.create_text(width / 2, height / 2 + offset, text=self.text, fill=fg, font=font)


# ---- toggle switch ------------------------------------------------------------------


class ToggleSwitch(tk.Frame):
    """A labelled on/off switch bound to a BooleanVar."""

    def __init__(self, master, theme: Theme, text: str, variable: tk.BooleanVar,
                 command: Callable[[], None] | None = None, tooltip: str | None = None):
        super().__init__(master)
        self.theme = theme
        self.variable = variable
        self.command = command
        self.canvas = tk.Canvas(self, width=34, height=20, highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.pack(side="left")
        self.label = tk.Label(self, text=text, cursor="hand2", padx=6)
        self.label.pack(side="left")
        for w in (self.canvas, self.label):
            w.bind("<Button-1>", self._toggle)
            if tooltip:
                Tooltip(w, theme, tooltip)
        variable.trace_add("write", lambda *a: self.redraw())
        theme.subscribe(lambda t: self.redraw())

    def _toggle(self, _event=None):
        self.variable.set(not self.variable.get())
        if self.command:
            self.command()

    def redraw(self):
        p, f = self.theme.palette, self.theme.fonts
        on = self.variable.get()
        self.configure(bg=p.surface)
        self.label.configure(bg=p.surface, fg=p.text if on else p.text_muted, font=f.ui_small)
        c = self.canvas
        c.configure(bg=p.surface)
        c.delete("all")
        track = p.accent if on else p.surface_hover
        c.create_polygon(round_rect_points(1, 2, 33, 18, 8), smooth=True, fill=track, outline=track)
        x = 24 if on else 10
        c.create_oval(x - 6, 4, x + 6, 16, fill="#ffffff", outline="")


# ---- tab bar --------------------------------------------------------------------------


class TabBar(tk.Frame):
    """Text tabs with an accent underline; calls on_select(key)."""

    def __init__(self, master, theme: Theme, tabs: list[tuple[str, str]],
                 on_select: Callable[[str], None]):
        super().__init__(master)
        self.theme = theme
        self.on_select = on_select
        self.selected = tabs[0][0]
        self.labels: dict[str, tk.Label] = {}
        self.bars: dict[str, tk.Frame] = {}
        self.badges: dict[str, str] = {}
        self.titles = dict(tabs)

        for key, title in tabs:
            cell = tk.Frame(self)
            cell.pack(side="left", padx=(0, 4))
            label = tk.Label(cell, text=title, padx=10, pady=8, cursor="hand2")
            label.pack()
            bar = tk.Frame(cell, height=2)
            bar.pack(fill="x", padx=8)
            label.bind("<Button-1>", lambda e, k=key: self.select(k))
            label.bind("<Enter>", lambda e, k=key: self._hover(k, True))
            label.bind("<Leave>", lambda e, k=key: self._hover(k, False))
            self.labels[key] = label
            self.bars[key] = bar
        theme.subscribe(lambda t: self.redraw())

    def set_badge(self, key: str, value: str) -> None:
        self.badges[key] = value
        text = self.titles[key] + (f"  {value}" if value else "")
        self.labels[key].configure(text=text)

    def select(self, key: str) -> None:
        self.selected = key
        self.redraw()
        self.on_select(key)

    def _hover(self, key: str, inside: bool) -> None:
        if key != self.selected:
            p = self.theme.palette
            self.labels[key].configure(fg=p.text if inside else p.text_muted)

    def redraw(self):
        p, f = self.theme.palette, self.theme.fonts
        self.configure(bg=p.surface)
        for key, label in self.labels.items():
            active = key == self.selected
            label.master.configure(bg=p.surface)
            label.configure(bg=p.surface, fg=p.text if active else p.text_muted,
                            font=f.ui_bold if active else f.ui)
            self.bars[key].configure(bg=p.accent if active else p.surface)

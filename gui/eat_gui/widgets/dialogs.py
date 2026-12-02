"""Help dialogs: the list of supported checks and the About box."""
from __future__ import annotations

import tkinter as tk

from .. import config
from ..theme import Theme
from .common import RoundedButton, app_icon

CHECKS = {
    "LEXICAL": [
        ("Invalid character", "int a = 5 @ 2;"),
        ("Identifier starting with a digit", "int 2count;"),
        ("Malformed number", "float x = 12.3.4;"),
        ("Unterminated string, char or comment", 'printf("hi);'),
        ("Invalid character constant", "char c = 'ab';"),
        ("Unsupported operator / preprocessor directive", "#define N 10"),
    ],
    "SYNTAX": [
        ("Missing semicolon", "int a = 5"),
        ("Unbalanced parentheses or braces", "if (a > 5 {"),
        ("Missing condition", "if () { ... }"),
        ("Incomplete expression", "x = 5 + ;"),
        ("'else' without 'if', missing '(' after if/while", "if x > 5 {"),
        ("Unsupported keyword or type", "switch (x)  /  double d;"),
    ],
    "SEMANTIC": [
        ("Undeclared variable", "sum = 10;"),
        ("Redeclared variable", "int a; int a;"),
        ("Type mismatch", 'int a = "text";'),
        ("Keyword used as identifier", "int while = 3;"),
        ("Invalid operands", "int r = 7 % 2.5;"),
        ("break/continue outside a loop, bad return", "break;"),
    ],
    "LOGICAL": [
        ("Unused variable", "int temp;  (never used)"),
        ("Used before initialization", "int a; b = a + 1;"),
        ("Division by zero", "x = y / 0;"),
        ("Assignment inside condition", "if (x = 5)"),
        ("Unreachable code after return", "return 0; a = 1;"),
        ("Possible infinite loop", "while (1) { ... }"),
        ("Empty body, no-effect statement, self-assignment", "if (x);   y == 3;"),
        ("printf format mismatch, float → int conversion", 'printf("%d %d", x);'),
    ],
}


class _Dialog(tk.Toplevel):
    def __init__(self, master, theme: Theme, title: str, width: int, height: int):
        super().__init__(master)
        self.theme = theme
        self.title(title)
        self.transient(master)
        self.resizable(False, False)
        p = theme.palette
        self.configure(bg=p.surface, padx=24, pady=20)
        x = master.winfo_rootx() + (master.winfo_width() - width) // 2
        y = master.winfo_rooty() + (master.winfo_height() - height) // 3
        self.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
        self.bind("<Escape>", lambda e: self.destroy())

    def label(self, parent, text, font, fg, **kw):
        return tk.Label(parent, text=text, font=font, fg=fg, bg=self.theme.palette.surface,
                        justify="left", anchor="w", **kw)


class ChecksDialog(_Dialog):
    def __init__(self, master, theme: Theme):
        super().__init__(master, theme, "Supported Checks", 640, 640)
        p, f = theme.palette, theme.fonts
        self.label(self, "What the analyzer detects", f.title, p.text).pack(fill="x")
        self.label(self, "Errors stop a program from compiling; logical issues are reported as warnings.",
                   f.ui_small, p.text_muted).pack(fill="x", pady=(2, 12))

        text = tk.Text(self, bd=0, highlightthickness=0, bg=p.surface, fg=p.text, font=f.ui,
                       wrap="word", spacing1=3, spacing3=3, cursor="arrow")
        text.pack(fill="both", expand=True)
        text.tag_configure("example", font=f.code_small, foreground=p.text_muted)
        for cat in config.CATEGORIES:
            tag = f"h_{cat.key}"
            text.tag_configure(tag, font=f.ui_bold, foreground=p.cat_fg(cat.key), spacing1=12)
            text.insert("end", f"{cat.label.upper()}  ·  {cat.severity}s\n", (tag,))
            for name, example in CHECKS[cat.key]:
                text.insert("end", f"   •  {name}\n")
                text.insert("end", f"        {example}\n", ("example",))
        text.configure(state="disabled")
        RoundedButton(self, theme, "Close", self.destroy, variant="primary").pack(anchor="e", pady=(12, 0))


class AboutDialog(_Dialog):
    def __init__(self, master, theme: Theme):
        super().__init__(master, theme, f"About {config.APP_SHORT}", 460, 330)
        p, f = theme.palette, theme.fonts
        self._icon = app_icon(self, size=56, accent=p.accent)
        tk.Label(self, image=self._icon, bg=p.surface).pack(pady=(4, 10))
        self.label(self, config.APP_NAME, f.title, p.text).pack()
        self.label(self, f"Version {config.VERSION}", f.ui_small, p.text_muted).pack(pady=(0, 10))
        self.label(self, "A multi-level error detection tool for a subset of C.\n"
                         "Lexical and syntax analysis with Flex & Bison, semantic\n"
                         "and logical analysis on the syntax tree, Tkinter GUI.",
                   f.ui, p.text_muted, ).pack()
        self.label(self, "CSE 324 · Compiler Design Lab · BUBT", f.ui_small, p.text_faint).pack(pady=(12, 0))
        RoundedButton(self, theme, "Close", self.destroy, variant="primary").pack(pady=(16, 0))

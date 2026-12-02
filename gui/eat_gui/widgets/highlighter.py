"""Regex-based syntax highlighting for C source in a tk.Text widget."""
from __future__ import annotations

import re
import tkinter as tk

KEYWORDS = {
    "if", "else", "while", "for", "return", "break", "continue", "switch", "case",
    "default", "do", "goto", "sizeof", "struct", "union", "enum", "typedef",
}
TYPES = {
    "int", "float", "char", "void", "double", "long", "short", "signed", "unsigned",
    "const", "static", "volatile", "extern", "register", "auto",
}
BUILTINS = {"printf", "main"}

TOKEN_RE = re.compile(r"""
      (?P<comment> //[^\n]* | /\*.*?(?:\*/|\Z) )
    | (?P<preproc> ^[ \t]*\#[^\n]* )
    | (?P<string>  "(?:\\.|[^"\\\n])*"? )
    | (?P<char>    '(?:\\.|[^'\\\n])*'? )
    | (?P<number>  \b0[xX][0-9a-fA-F]+\b | \b\d+(?:\.\d+)*(?:[eE][+-]?\d+)?[fF]?\b | \.\d+\b )
    | (?P<word>    \b[A-Za-z_]\w*\b )
""", re.VERBOSE | re.DOTALL | re.MULTILINE)

TAGS = ("keyword", "type", "builtin", "number", "string", "char", "comment", "preproc")


class Highlighter:
    def __init__(self, text: tk.Text):
        self.text = text

    def configure(self, colors: dict[str, str]) -> None:
        for tag in TAGS:
            self.text.tag_configure(f"syn_{tag}", foreground=colors.get(tag, ""))
        # syntax colors sit below the issue / selection tags
        for tag in TAGS:
            self.text.tag_lower(f"syn_{tag}")

    def highlight(self) -> None:
        source = self.text.get("1.0", "end-1c")
        ranges: dict[str, list[str]] = {tag: [] for tag in TAGS}

        for match in TOKEN_RE.finditer(source):
            kind = match.lastgroup
            if kind == "word":
                word = match.group()
                kind = ("keyword" if word in KEYWORDS else
                        "type" if word in TYPES else
                        "builtin" if word in BUILTINS else None)
                if kind is None:
                    continue
            ranges[kind].extend((f"1.0+{match.start()}c", f"1.0+{match.end()}c"))

        for tag in TAGS:
            name = f"syn_{tag}"
            self.text.tag_remove(name, "1.0", "end")
            if ranges[tag]:
                self.text.tag_add(name, *ranges[tag])

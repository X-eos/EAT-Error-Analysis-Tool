#!/usr/bin/env python3
"""Start the Error Analysis Tool GUI.

    python3 gui/main.py [file.c]
"""
import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from eat_gui.app import EATApp  # noqa: E402


def main() -> None:
    root = tk.Tk()
    if sys.platform == "win32":
        try:  # crisp text on high-DPI Windows displays
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except (ImportError, AttributeError, OSError):
            pass
    initial = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    EATApp(root, initial_file=initial)
    root.mainloop()


if __name__ == "__main__":
    main()

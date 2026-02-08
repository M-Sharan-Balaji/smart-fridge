from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog


def ask_text(parent: tk.Tk, title: str, prompt: str) -> str | None:
    return simpledialog.askstring(title, prompt, parent=parent)


def ask_password(parent: tk.Tk, title: str, prompt: str) -> str | None:
    return simpledialog.askstring(title, prompt, parent=parent, show="*")


def info(parent: tk.Tk, title: str, msg: str) -> None:
    messagebox.showinfo(title, msg, parent=parent)


def error(parent: tk.Tk, title: str, msg: str) -> None:
    messagebox.showerror(title, msg, parent=parent)


def confirm(parent: tk.Tk, title: str, msg: str) -> bool:
    return messagebox.askyesno(title, msg, parent=parent)

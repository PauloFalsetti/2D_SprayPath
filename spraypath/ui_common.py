"""Peças comuns da interface: tema, dicas, quadro rolável e execução em segundo plano."""
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk

BG = "#f3f4f6"
PANEL = "#ffffff"
ACCENT = "#1d4ed8"
GREEN = "#15803d"
TEXT = "#111827"
MUTED = "#6b7280"
ERROR = "#b91c1c"
WARN = "#b45309"
FONT = ("DejaVu Sans", 9) if sys.platform.startswith("linux") else ("Segoe UI", 9)
FONT_B = FONT + ("bold",)


def apply_theme(root):
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    root.configure(bg=BG)
    st.configure(".", font=FONT, background=BG, foreground=TEXT)
    st.configure("TFrame", background=BG)
    st.configure("TLabel", background=BG, foreground=TEXT)
    st.configure("Muted.TLabel", foreground=MUTED)
    st.configure("TLabelframe", background=BG, bordercolor="#cbd5e1", relief="solid")
    st.configure("TLabelframe.Label", background=BG, foreground=ACCENT, font=FONT_B)
    st.configure("TCheckbutton", background=BG)
    st.configure("TRadiobutton", background=BG)
    st.configure("TEntry", fieldbackground=PANEL, padding=2)
    st.configure("TCombobox", fieldbackground=PANEL, padding=2)
    st.map("TEntry", fieldbackground=[("disabled", "#e5e7eb")], foreground=[("disabled", MUTED)])
    st.map("TCombobox", fieldbackground=[("readonly", PANEL), ("disabled", "#e5e7eb")])
    st.configure("TButton", padding=(8, 4))
    st.configure("Accent.TButton", background=ACCENT, foreground="white", font=FONT_B, padding=(8, 6))
    st.map("Accent.TButton", background=[("active", "#1e40af")])
    st.configure("Go.TButton", background=GREEN, foreground="white", font=FONT_B, padding=(8, 6))
    st.map("Go.TButton", background=[("active", "#166534")])
    st.configure("Status.TLabel", background="#e5e7eb", padding=(8, 4))
    st.configure("Treeview", rowheight=22, fieldbackground=PANEL)


class ToolTip:
    def __init__(self, widget, text):
        self.widget, self.text, self.tip = widget, text, None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")

    def show(self, _=None):
        if self.tip:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=self.text, justify="left", background="#fffbe6", relief="solid", borderwidth=1,
                 font=FONT, wraplength=330, padx=6, pady=4).pack()

    def hide(self, _=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


class ScrollFrame(ttk.Frame):
    """Quadro com rolagem vertical (roda do mouse incluída)."""

    def __init__(self, parent, width=360):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, width=width, highlightthickness=0, bg=BG)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        for w in (self.canvas, self.inner):
            w.bind("<Enter>", self._bind_wheel)
            w.bind("<Leave>", self._unbind_wheel)

    def _bind_wheel(self, _):
        self.canvas.bind_all("<MouseWheel>", self._wheel)
        self.canvas.bind_all("<Button-4>", self._wheel)
        self.canvas.bind_all("<Button-5>", self._wheel)

    def _unbind_wheel(self, _):
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.unbind_all(ev)

    def _wheel(self, e):
        step = -1 if (e.num == 4 or getattr(e, "delta", 0) > 0) else 1
        self.canvas.yview_scroll(step, "units")


class Job:
    """Executa `fn(report)` numa thread; `done(result)` / `fail(exc)` / `progress(i, n)` rodam na thread da interface."""

    def __init__(self, root, fn, done, fail=None, progress=None):
        self.root, self.done, self.fail, self.progress = root, done, fail, progress
        self.q = queue.Queue()
        self.cancelled = False
        self.thread = threading.Thread(target=self._run, args=(fn,), daemon=True)
        self.thread.start()
        self.root.after(40, self._poll)

    def _run(self, fn):
        try:
            self.q.put(("ok", fn(lambda i, n: self.q.put(("p", (i, n))))))
        except BaseException as exc:      # noqa: BLE001 - devolvido à interface
            self.q.put(("err", exc))

    def _poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "p":
                    if self.progress and not self.cancelled:
                        self.progress(*val)
                    continue
                if not self.cancelled:
                    if kind == "ok":
                        self.done(val)
                    elif self.fail:
                        self.fail(val)
                return
        except queue.Empty:
            pass
        try:
            self.root.after(40, self._poll)
        except tk.TclError:
            pass

    def cancel(self):
        self.cancelled = True

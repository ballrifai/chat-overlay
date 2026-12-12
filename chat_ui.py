"""Tema jendela setting: grafit netral, aksen mint. Cuma widget bawaan Tkinter.

Aturan warna: mint hanya untuk Simpan, pilihan yang aktif, dan fokus keyboard. Warna lain cuma di preview.
"""
import ctypes
import tkinter as tk
from tkinter import ttk

BG, CARD, FIELD, FIELD_HOVER, LINE = "#141415", "#19191b", "#232325", "#2e2e31", "#2a2a2d"
FG, DIM, MUTED = "#ededed", "#a1a1a6", "#85858b"
ACCENT, ACCENT_HOVER, ON_ACCENT = "#5fd9ac", "#7ce3bd", "#0b1f17"

FONT = ("Segoe UI", 10)
SMALL_FONT = ("Segoe UI", 9)
HEADING_FONT = ("Segoe UI Semibold", 11)
TITLE_FONT = ("Segoe UI Semibold", 16)
NUMBER_FONT = ("Consolas", 11)  # angka selebar, tidak goyang saat slider ditarik


def setup(win):
    """Warna dasar, gaya combobox, dan ikon jendela."""
    win.configure(bg=BG)
    style = ttk.Style(win)
    style.theme_use("clam")  # tema bawaan Windows tidak bisa diwarnai
    style.configure("Dark.TCombobox", fieldbackground=FIELD, background=FIELD, foreground=FG, arrowcolor=DIM,
                    bordercolor=FIELD, lightcolor=FIELD, darkcolor=FIELD, insertcolor=FG, padding=4)
    style.map("Dark.TCombobox", bordercolor=[("focus", ACCENT)],
              fieldbackground=[("readonly", FIELD)], foreground=[("readonly", FG)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", FG)])
    for option, value in (("background", FIELD), ("foreground", FG), ("selectBackground", ACCENT),
                          ("selectForeground", ON_ACCENT)):
        win.option_add(f"*TCombobox*Listbox.{option}", value)

    icon = tk.PhotoImage(master=win, width=32, height=32)
    for color, box in ((ACCENT, (2, 4, 30, 24)), (ACCENT, (6, 24, 12, 28)),
                       (ON_ACCENT, (8, 9, 24, 12)), (ON_ACCENT, (8, 16, 20, 19))):
        icon.put(color, to=box)
    win.iconphoto(False, icon)
    win.icon = icon  # tanpa referensi ini gambarnya dibuang


def dark_titlebar(win):
    """Title bar ikut gelap (Windows 11; di versi lama panggilannya diabaikan)."""
    win.update_idletasks()
    hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
    for attribute, value in ((20, 1), (35, 0x151414)):  # mode gelap, warna caption = BG dalam format BGR
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(ctypes.c_int(value)), 4)


def card(parent, title, fill=False):
    frame = tk.Frame(parent, bg=CARD, padx=16, pady=12, highlightthickness=1, highlightbackground=LINE,
                     highlightcolor=LINE)
    frame.pack(fill="both", expand=fill, pady=0 if fill else (0, 12))
    tk.Label(frame, text=title, font=HEADING_FONT, bg=CARD, fg=FG).pack(anchor="w", pady=(0, 8))
    return frame


def label(parent, text, color=DIM, font=FONT):
    return tk.Label(parent, text=text, font=font, bg=parent["bg"], fg=color)


def entry(parent, variable, caption, helper):
    label(parent, caption).pack(anchor="w")
    box = tk.Entry(parent, textvariable=variable, width=32, font=("Segoe UI", 11), bg=FIELD, fg=FG,
                   insertbackground=FG, relief="flat", highlightthickness=1, highlightbackground=FIELD,
                   highlightcolor=ACCENT, selectbackground=ACCENT, selectforeground=ON_ACCENT)
    box.pack(fill="x", ipady=4, pady=(4, 0))
    label(parent, helper, MUTED, SMALL_FONT).pack(anchor="w", pady=(0, 8))
    return box


def slider(parent, caption, variable, low, high):
    """Slider tipis buatan sendiri (slider bawaan Tk tidak bisa dirapikan). Bisa diklik, ditarik, panah kiri/kanan."""
    row = tk.Frame(parent, bg=CARD)
    row.pack(fill="x")
    label(row, caption).pack(side="left")
    tk.Label(row, textvariable=variable, font=NUMBER_FONT, bg=CARD, fg=FG).pack(side="right")
    bar = tk.Canvas(parent, width=260, height=20, bg=CARD, highlightthickness=0, takefocus=1, cursor="hand2")
    bar.pack(fill="x", pady=(0, 8))

    def put(value):
        variable.set(max(low, min(high, round(value))))

    def draw(*_):
        width = max(bar.winfo_width(), 40)
        x = 4 + (width - 8) * (variable.get() - low) / (high - low)
        focused = str(bar.tk.call("focus")) == str(bar)
        bar.delete("all")
        bar.create_rectangle(4, 9, width - 4, 12, fill=FIELD_HOVER, outline="")
        bar.create_rectangle(4, 9, x, 12, fill=DIM, outline="")
        bar.create_rectangle(x - 4, 2, x + 4, 19, fill=ACCENT if focused else FG, outline="")

    def seek(event):
        bar.focus_set()
        put(low + (event.x - 4) / (bar.winfo_width() - 8) * (high - low))

    bar.bind("<Button-1>", seek)
    bar.bind("<B1-Motion>", seek)
    bar.bind("<Left>", lambda _: put(variable.get() - 1))
    bar.bind("<Right>", lambda _: put(variable.get() + 1))
    for event in ("<Configure>", "<FocusIn>", "<FocusOut>"):
        bar.bind(event, draw)
    variable.trace_add("write", draw)
    bar.put = put
    return bar


def toggle(parent, text, variable):
    """Tombol nyala/mati; variable berisi "1" atau "0"."""
    box = tk.Checkbutton(parent, text=text, variable=variable, onvalue="1", offvalue="0", indicatoron=False,
                         font=FONT, bg=FIELD, selectcolor=ACCENT, activebackground=FIELD_HOVER, relief="flat",
                         offrelief="flat", bd=0, padx=12, pady=4, highlightthickness=1, highlightbackground=CARD,
                         highlightcolor=FG, cursor="hand2")

    def recolor(*_):  # teks harus gelap di atas mint, terang di atas abu
        on = variable.get() == "1"
        box.configure(fg=ON_ACCENT if on else FG, activeforeground=FG,
                      activebackground=ACCENT_HOVER if on else FIELD_HOVER)
        if on:
            box.configure(activeforeground=ON_ACCENT)

    variable.trace_add("write", recolor)
    recolor()
    return box


def swatch(parent, caption, color, command):
    """Kotak warna dengan nama di bawahnya."""
    frame = tk.Frame(parent, bg=CARD)
    frame.pack(side="left", expand=True)
    box = tk.Button(frame, width=5, height=1, bg=color, activebackground=color, relief="flat", bd=0,
                    command=command, cursor="hand2", highlightthickness=1, highlightbackground=MUTED,
                    highlightcolor=ACCENT)
    box.pack(pady=(0, 4))
    label(frame, caption, MUTED, SMALL_FONT).pack()
    return box


def keycap(parent, key, meaning):
    tk.Label(parent, text=key, font=("Consolas", 9), bg=FIELD, fg=FG, padx=6, highlightthickness=1,
             highlightbackground=FIELD_HOVER).pack(side="left")
    label(parent, meaning, MUTED, SMALL_FONT).pack(side="left", padx=(4, 16))


def button(parent, text, command, primary=False):
    normal, hover, fg = (ACCENT, ACCENT_HOVER, ON_ACCENT) if primary else (FIELD, FIELD_HOVER, FG)
    widget = tk.Button(parent, text=text, command=command, font=("Segoe UI Semibold", 10), bg=normal, fg=fg,
                       activebackground=hover, activeforeground=fg, relief="flat", bd=0, padx=20, pady=4,
                       cursor="hand2", highlightthickness=1, highlightbackground=BG, highlightcolor=FG)
    widget.bind("<Enter>", lambda _: widget.configure(bg=hover))
    widget.bind("<Leave>", lambda _: widget.configure(bg=normal))
    return widget


def game_scene(parent, width, height):
    """Adegan game malam buat latar preview: ada bagian gelap dan terang, jadi keterbacaan teks kelihatan."""
    c = tk.Canvas(parent, width=width, height=height, bg="#1b2431", highlightthickness=0)
    horizon = height * 2 // 3
    for i in range(12):  # langit: gelap di atas, lebih hangat di cakrawala
        top, bottom = (27, 36, 49), (98, 92, 104)
        color = "#%02x%02x%02x" % tuple(a + (b - a) * i // 11 for a, b in zip(top, bottom))
        c.create_rectangle(0, i * horizon / 12, width, (i + 1) * horizon / 12, fill=color, outline="")
    c.create_rectangle(0, horizon, width, height, fill="#2b2a2c", outline="")
    for x, w, h in ((40, 70, 66), (120, 44, 40), (width - 250, 60, 84)):  # gedung jauh
        c.create_rectangle(x, horizon - h, x + w, horizon, fill="#242b37", outline="")
    c.create_rectangle(width - 172, 24, width, horizon + 24, fill="#cdb894", outline="")  # tembok kena lampu
    c.create_rectangle(width - 172, 24, width - 160, horizon + 24, fill="#a8946f", outline="")
    c.create_rectangle(width - 236, horizon - 24, width - 196, horizon + 16, fill="#6d5236", outline="#4a3623")
    c.create_line(width - 236, horizon - 24, width - 196, horizon + 16, fill="#4a3623", width=3)
    mx, my = width // 2 + 40, height // 2  # crosshair
    for x1, y1, x2, y2 in ((-12, 0, -5, 0), (5, 0, 12, 0), (0, -12, 0, -5), (0, 5, 0, 12)):
        c.create_line(mx + x1, my + y1, mx + x2, my + y2, fill="#e8fff6", width=2)
    for x, text in ((mx - 64, "100"), (mx + 64, "25 / 75")):
        c.create_text(x, height - 16, text=text, font=("Consolas", 13, "bold"), fill="#e8e6e3")
    return c

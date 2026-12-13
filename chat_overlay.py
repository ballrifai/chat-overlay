"""Overlay chat live TikTok + YouTube, transparan dan selalu paling atas.

python chat_overlay.py         chat asli
python chat_overlay.py --test  chat palsu berlabel TEST
Klik ikon di tray: pindah, taruh di pojok, setting, keluar. Atau pakai hotkey:
F7   setting (terbuka sendiri kalau belum diisi)
F9   mode pindah (tarik di mana saja; segitiga kanan bawah buat resize)
F8   keluar
Overlay nyasar di luar layar: hapus %LOCALAPPDATA%\\ChatOverlay\\pos.txt
"""
import configparser
import ctypes
import itertools
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from collections import deque
from ctypes import wintypes
from pathlib import Path

from chat_input import clean_tiktok
from chat_tray import Tray
from chat_language import LANGUAGES, translate, status_text, connection_label

POSITIONS = ("atas-kiri", "atas-tengah", "atas-kanan", "tengah-kiri", "tengah-kanan",
             "bawah-kiri", "bawah-tengah", "bawah-kanan")
SIZES = {"Kecil": (300, 260), "Sedang": (380, 420), "Besar": (480, 600), "Tinggi": (320, 760), "Lebar": (640, 300)}
FONT_SIZES = {"Kecil": 10, "Sedang": 13, "Besar": 17, "Jumbo": 22}
KEY = "#010101"  # warna yang jadi transparan; gelap supaya tepi teks tidak bergaris terang
# nama setting warna: (label, bawaan)
COLOR_SETTINGS = {"text_color": ("Warna chat", "#ffffff"), "name_color": ("Warna nama", "#ffffff"),
                  "tt_color": ("Warna label TT", "#ff4f7b"), "yt_color": ("Warna label YT", "#ff5c5c"),
                  "outline_color": ("Warna outline", "#000000")}
STYLE = {"font_family": "Segoe UI", "bold": "1", "italic": "0", "show_label": "1",
         **{key: default for key, (_, default) in COLOR_SETTINGS.items()}}
# F-key karena Ctrl/Q/E itu crouch dan skill di Valorant. Bukan F10: di laptop ini Windows
# melaporkan F10 selalu tertekan.
EDIT_KEY, QUIT_KEY, SETTINGS_KEY = 0x78, 0x77, 0x76  # F9, F8, F7
RETRY = 20  # detik sebelum nyambung ulang setelah putus dari live
RETRY_OFFLINE = 60  # kalau belum live: jarang-jarang, tiap percobaan makan CPU dan bisa kena blokir
POS_FILE = Path(os.environ.get("LOCALAPPDATA", ".")) / "ChatOverlay" / "pos.txt"
WELCOME_FILE = POS_FILE.with_name("welcome.txt")  # ada = panduan pertama kali sudah pernah tampil
CONNECTED_SHOW = 5  # detik tulisan "Terhubung" tampil, lalu hilang supaya tidak ganggu game
WELCOME_SHOW = 20  # detik panduan hotkey tampil di overlay saat pertama kali dibuka
YELLOW, GREEN, WHITE = "#ffd24a", "#5fd9ac", "#ffffff"
SAMPLES = [("TT", "budi", "halo bang"), ("YT", "Sari", "gg wp, clutch parah barusan"),
           ("TT", "rz_99", "rank apa nih sekarang?"), ("YT", "Dimas", "nice shot")]
# di .exe, __file__ ada di folder sementara; config harus di samping exe-nya
CONFIG = Path(sys.executable if getattr(sys, "frozen", False) else __file__).with_name("chat_overlay.ini")
CONFIG_TEMPLATE = """[chat]
language = {language}
; username TikTok, tanpa @. Kosongkan kalau tidak dipakai.
tiktok = {tiktok}
; handle channel YouTube (contoh: @namachannel), live dicari otomatis.
; Bisa juga video ID atau link live.
youtube = {youtube}
max_lines = {max_lines}
fade_seconds = {fade_seconds}
font_size = {font_size}
; tampilan teks, paling gampang diatur dari jendela setting (F7)
font_family = {font_family}
bold = {bold}
italic = {italic}
show_label = {show_label}
outline_width = {outline_width}
text_color = {text_color}
name_color = {name_color}
tt_color = {tt_color}
yt_color = {yt_color}
outline_color = {outline_color}
"""
# nama setting angka: (label, bawaan, minimum, maksimum)
NUMBERS = {"max_lines": ("Jumlah chat di layar", 12, 1, 50),
           "fade_seconds": ("Chat hilang setelah (detik)", 20, 3, 600),
           "font_size": ("Ukuran huruf", 13, 8, 40),
           "outline_width": ("Tebal outline (0 = tanpa)", 1, 0, 4)}


def format_config(values):
    numbers = {k: default for k, (_, default, _, _) in NUMBERS.items()}
    return CONFIG_TEMPLATE.format(**{"language": "id", "tiktok": "", "youtube": "", **numbers, **STYLE, **values})


def clean_color(text, key):
    color = text.strip().lower()
    if not re.fullmatch(r"#[0-9a-f]{6}", color):
        return COLOR_SETTINGS[key][1]
    return "#000000" if color == KEY else color  # warna KEY bakal jadi tembus pandang


def clean_youtube(text):
    """Terima @handle, nama tanpa @, video ID, atau link channel/live."""
    text = text.strip()
    channel = re.search(r"youtube\.com/(@[^/?\s]+)", text)
    if channel:
        return channel.group(1)
    # 11 karakter = video ID; selain itu (bukan link) anggap handle yang lupa @
    if not text or text.startswith("@") or "/" in text or re.fullmatch(r"[\w-]{11}", text):
        return text
    return "@" + text


def clean_number(text, key):
    _, default, low, high = NUMBERS[key]
    try:
        return max(low, min(high, int(text)))
    except ValueError:
        return default


def load_config():
    def parse(text):
        parser = configparser.ConfigParser(inline_comment_prefixes=(";",), interpolation=None)
        parser.read_string(text)
        return parser["chat"]

    defaults = format_config({})
    try:
        try:
            return parse(CONFIG.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            pass
        except (configparser.Error, UnicodeError, KeyError):
            # Keep the original bytes, even when the encoding is invalid.
            CONFIG.rename(CONFIG.with_name(f"chat_overlay.broken-{time.time_ns()}.ini"))
        with CONFIG.open("x", encoding="utf-8") as stream:
            stream.write(defaults)
    except OSError:
        pass  # A read-only folder must not prevent startup.
    return parse(defaults)


def trim(messages, now, ttl, max_lines):
    """messages = [(waktu, platform, nama, teks)], terlama di depan."""
    return [m for m in messages if now - m[0] < ttl][-max_lines:]


def restore_position(root):
    """Use the default if the saved Tk geometry is missing, incomplete or unreadable."""
    try:
        saved = POS_FILE.read_text(encoding="ascii").strip()
        if re.fullmatch(r"[1-9][0-9]{0,4}x[1-9][0-9]{0,4}(?:[+-]-?[0-9]{1,6}){2}", saved):
            root.geometry(saved)
            return
    except (OSError, UnicodeError, tk.TclError):
        pass
    root.geometry("380x420+30+200")


def preset_position(name, area, width, height, gap=10):
    """name = 'atas-kiri' dst; area = (kiri, atas, kanan, bawah) layar yang boleh dipakai."""
    left, top, right, bottom = area
    vertical, horizontal = name.split("-")
    x = {"kiri": left + gap, "tengah": (left + right - width) // 2, "kanan": right - width - gap}[horizontal]
    y = {"atas": top + gap, "tengah": (top + bottom - height) // 2, "bawah": bottom - height - gap}[vertical]
    return x, y


def resized(rect, size, area):
    """rect = (x, y, w, h) sekarang. Sisi yang nempel tepi layar tetap di tempat, hasilnya tidak keluar layar."""
    x, y, width, height = rect
    left, top, right, bottom = area
    new_w, new_h = min(size[0], right - left), min(size[1], bottom - top)

    def axis(pos, old, new, low, high):
        third = (pos + old / 2 - low) / (high - low)
        if third > 2 / 3:
            pos += old - new
        elif third >= 1 / 3:
            pos += (old - new) // 2
        return max(low, min(pos, high - new))

    return axis(x, width, new_w, left, right), axis(y, height, new_h, top, bottom), new_w, new_h


def self_check():
    if getattr(sys, "frozen", False):
        import certifi
        import chat_tiktok
        import pytchat
        from websockets.sync.client import connect

        assert callable(chat_tiktok.listen) and callable(pytchat.create) and callable(connect)
        assert Path(certifi.where()).is_file()
    screen = (0, 0, 1920, 1032)
    assert preset_position("atas-kiri", screen, 380, 420) == (10, 10)
    assert preset_position("bawah-kanan", screen, 380, 420) == (1530, 602)
    assert preset_position("tengah-kanan", screen, 380, 420) == (1530, 306)
    # di pojok kanan bawah: diperbesar tetap nempel kanan bawah, tidak keluar layar
    assert resized((1530, 602, 380, 420), (480, 600), screen) == (1430, 422, 480, 600)
    assert resized((10, 10, 380, 420), (300, 260), screen) == (10, 10, 300, 260)
    assert resized((10, 10, 380, 420), (300, 2000), screen) == (10, 0, 300, 1032)
    msgs = [(t, "YT", "a", str(t)) for t in range(30)]
    out = trim(msgs, 30, 20, 12)
    assert len(out) == 12 and out[-1][3] == "29"
    assert trim(msgs, 49, 20, 12) == []
    assert clean_tiktok(" https://www.tiktok.com/@budi.gaming/live ") == "budi.gaming"
    assert clean_tiktok("@budi") == "budi"
    assert clean_youtube("https://youtube.com/@Budi/live") == "@Budi"
    assert clean_youtube("Budi") == "@Budi" and clean_youtube("4t4AQ15yj1M") == "4t4AQ15yj1M"
    assert clean_youtube("") == "" and clean_youtube("https://youtu.be/4t4AQ15yj1M").startswith("https")
    assert clean_number("999", "font_size") == 40 and clean_number("abc", "max_lines") == 12
    parser = configparser.ConfigParser(inline_comment_prefixes=(";",), interpolation=None)
    parser.read_string(format_config({"tiktok": "budi", "youtube": "@b"}))
    assert parser["chat"]["tiktok"] == "budi" and parser["chat"]["youtube"] == "@b"
    assert parser["chat"]["name_color"] == "#ffffff"  # warna berawalan # tidak dianggap komentar
    assert clean_color("#AABBCC", "text_color") == "#aabbcc" and clean_color("merah", "tt_color") == "#ff4f7b"
    assert clean_color(KEY, "outline_color") == "#000000"
    print("self-check OK")


def connection_summary(status, language):
    return " | ".join(f"{p}: {connection_label(language, state)}"
                      for p, state in tuple(status.items()) if p in ("TT", "YT"))


def status_lines(status, connected_at, now, language):
    """[(teks, warna)]: masalah kuning terus, tersambung hijau sebentar lalu hilang."""
    lines = []
    for platform, state in status:
        if state:
            lines.append((f"{platform}: {status_text(language, state)}", YELLOW))
        elif now - connected_at.get(platform, now) < CONNECTED_SHOW:
            lines.append((f"{platform}: {translate(language, 'Terhubung')}", GREEN))
    return lines


def make_look(cfg):
    """(font, tebal outline, warna, tampilkan label TT/YT) dari setting; nilai yang ngawur diganti bawaan."""
    family = cfg.get("font_family", "").strip() or STYLE["font_family"]
    styles = [key for key in ("bold", "italic") if cfg.get(key, STYLE[key]) == "1"]
    font = (family, clean_number(cfg.get("font_size", ""), "font_size"), " ".join(styles) or "normal")
    colors = {key: clean_color(cfg.get(key, ""), key) for key in COLOR_SETTINGS}
    labels = cfg.get("show_label", STYLE["show_label"]) == "1"
    return font, clean_number(cfg.get("outline_width", ""), "outline_width"), colors, labels


def outlined(canvas, look, x, y, color, **opts):
    n, outline_color = look[1], look[2]["outline_color"]
    if n:
        for dx, dy in ((-n, -n), (0, -n), (n, -n), (-n, 0), (n, 0), (-n, n), (0, n), (n, n)):
            canvas.create_text(x + dx, y + dy, fill=outline_color, **opts)
    return canvas.create_text(x, y, fill=color, **opts)


def chat_line(canvas, look, y, width, platform, name, text, **extra):
    """Gambar satu chat dengan alas di y, kembalikan posisi atasnya. Dipakai overlay dan preview."""
    colors, labels = look[2], look[3]
    wrap = dict(font=look[0], width=width - 16, **extra)
    prefix = f"{platform}  " if labels else ""
    box = canvas.bbox(outlined(canvas, look, 8, y, colors["text_color"], text=f"{prefix}{name}: {text}",
                               anchor="sw", **wrap))
    # awalan baris terlipat di tempat yang sama dengan baris penuh, jadi bisa ditimpa warna lain
    if colors["name_color"] != colors["text_color"]:
        canvas.create_text(8, box[1], text=f"{prefix}{name}:", anchor="nw", fill=colors["name_color"], **wrap)
    if labels:
        canvas.create_text(8, box[1], text=platform, anchor="nw", fill=colors[f"{platform.lower()}_color"], **wrap)
    return box[1]


# --- sumber chat: tiap fungsi jalan di thread sendiri dan blocking sampai putus ---

def limit_resident_memory():
    """Limit only this process's resident pages. Keep the existing Windows minimum."""
    kernel = ctypes.windll.kernel32
    process = wintypes.HANDLE(-1)  # GetCurrentProcess pseudo-handle
    minimum, maximum = ctypes.c_size_t(), ctypes.c_size_t()
    if not kernel.GetProcessWorkingSetSize(process, ctypes.byref(minimum), ctypes.byref(maximum)):
        return False
    hard_max = 0x04  # QUOTA_LIMITS_HARDWS_MAX_ENABLE
    return bool(kernel.SetProcessWorkingSetSizeEx(process, minimum, ctypes.c_size_t(50 * 1024**2), hard_max))


def tiktok(user, push, status):
    from chat_tiktok import listen

    listen(user, push, status)


def live_video(handle):
    """@channel -> video ID live yang sedang jalan."""
    import httpx  # sudah ikut terpasang bersama pytchat

    # shortcut: baca HTML halaman /live, bisa rusak kalau YouTube ganti halaman; upgrade ke YouTube Data API kalau itu terjadi
    html = httpx.get(f"https://www.youtube.com/{handle}/live", follow_redirects=True, timeout=15).text
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([\w-]{11})"', html)
    if not (m and '"isLiveNow":true' in html):
        raise RuntimeError("channel belum live")
    return m.group(1)


def youtube(video, push, status):
    import pytchat

    if video.startswith("@"):
        video = live_video(video)
    chat = pytchat.create(video_id=video, interruptable=False)

    def reject_replay():
        if chat.is_replay():
            chat.terminate()
            raise RuntimeError("video tidak sedang live")

    reject_replay()
    while chat.is_alive():
        batch = chat.get()
        # pytchat can switch to archived chat during its first fetch.
        reject_replay()
        chat.raise_for_status()
        status["YT"] = ""
        for c in batch.sync_items():
            push("YT", c.author.name, c.message)
    chat.raise_for_status()


def fake(_, push, status):
    status["TEST"] = ""
    for platform, name, text in itertools.cycle(SAMPLES):
        push(platform, name, f"[TEST] {text}")
        time.sleep(2.5)


def keep_running(platform, source, arg, push, status):
    while True:
        status[platform] = "nyambung..."
        try:
            source(arg, push, status)
            reason = "live selesai"
        except Exception as e:
            reason = str(e)[:60] or type(e).__name__
        wait = RETRY if status[platform] == "" else RETRY_OFFLINE  # "" = tadi sempat tersambung
        status[platform] = (reason, wait)
        time.sleep(wait)


def restart():
    """Jalankan ulang diri sendiri, supaya setting baru terpakai tanpa mematikan thread satu-satu."""
    args = [sys.executable] + sys.argv[1:] if getattr(sys, "frozen", False) else [sys.executable] + sys.argv
    # tanpa ini exe --onefile yang baru memakai folder sementara milik proses lama yang akan dihapus
    subprocess.Popen(args, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})


class Overlay:
    def __init__(self, cfg):
        self.cfg = cfg
        self.settings_window = None
        self.apply_settings(cfg)

        self.user32 = ctypes.windll.user32
        self.user32.SetProcessDPIAware()
        self.user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]

        self.root = root = tk.Tk()
        root.title("ChatOverlay")
        root.overrideredirect(True)
        restore_position(root)
        root.attributes("-topmost", True)
        root.attributes("-transparentcolor", KEY)
        self.canvas = tk.Canvas(root, bg=KEY, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<Motion>", self.hover)
        self.canvas.tag_bind("done", "<Button-1>", lambda _: self.toggle_edit())

        root.update_idletasks()
        self.hwnd = self.user32.GetParent(root.winfo_id())
        self.editing = False
        self.messages = []
        self.preview = ()
        self.drawn = None  # apa yang terakhir digambar, buat skip gambar ulang yang tidak perlu
        # tombol yang sudah tertekan saat start diabaikan sampai dilepas dulu
        self.held = {vk for vk in (EDIT_KEY, QUIT_KEY, SETTINGS_KEY) if self.user32.GetAsyncKeyState(vk) & 0x8000}
        self.inbox = deque(maxlen=NUMBERS["max_lines"][3])
        self.status = {}  # platform -> teks status; kosong berarti tersambung
        self.connected_at = {}  # platform -> kapan tersambung, buat tulisan "Terhubung" sementara
        self.welcome_until = 0
        self.set_click_through(True)
        self.commands = queue.Queue()  # perintah dari menu tray, dijalankan di pump()
        self.tray = Tray("ChatOverlay", self.menu, self.commands.put)
        self.keys()
        self.pump()
        self.keep_top()

    def push(self, platform, name, text):
        """Dipanggil dari thread chat; UI mengambilnya di pump()."""
        self.inbox.append((time.monotonic(), platform, name, text))

    def start(self, platform, source, arg):
        threading.Thread(target=keep_running, args=(platform, source, arg, self.push, self.status),
                         daemon=True).start()

    def set_click_through(self, on):
        style = self.user32.GetWindowLongW(self.hwnd, -20)
        style |= 0x80000 | 0x80 | 0x08000000  # LAYERED, TOOLWINDOW, NOACTIVATE
        style = style | 0x20 if on else style & ~0x20  # TRANSPARENT = klik tembus
        self.user32.SetWindowLongW(self.hwnd, -20, style)

    def keep_top(self):
        # game bisa menurunkan status topmost saat ambil fokus, jadi diulang
        self.user32.SetWindowPos(self.hwnd, -1, 0, 0, 0, 0, 0x1 | 0x2 | 0x10)
        self.draw()  # biar chat lama tetap hilang dan status tetap baru walau tidak ada pesan
        if self.settings_window:
            self.settings_window.refresh_status()
        self.root.after(1000, self.keep_top)

    def welcome(self):
        """Pertama kali dibuka: panduan hotkey di overlay dan balon notifikasi di tray, sekali saja."""
        if WELCOME_FILE.exists():
            return
        def tr(text):
            return translate(self.language, text)

        self.welcome_until = time.monotonic() + WELCOME_SHOW
        self.tray.notify(tr("ChatOverlay sudah jalan"),
                         f"{tr('F7 setting · F9 geser · F8 keluar')}\n{tr('Menu juga ada di ikon tray dekat jam')}")
        try:
            WELCOME_FILE.parent.mkdir(parents=True, exist_ok=True)
            WELCOME_FILE.write_text("1")
        except OSError:
            pass  # gagal simpan cuma berarti panduannya muncul lagi besok

    def menu(self):
        """Dipanggil dari thread tray: cuma baca variabel biasa."""
        def tr(text):
            return translate(self.language, text)

        return [(tr("Posisi"), [(tr(p.replace("-", " ").capitalize()), ("pos", p)) for p in POSITIONS]),
                (tr("Ukuran kotak"), [(f"{tr(n)} ({w} x {h})", ("size", (w, h))) for n, (w, h) in SIZES.items()]),
                (tr("Ukuran huruf"), [(tr(n), ("font", size)) for n, size in FONT_SIZES.items()]),
                (tr("Selesai geser (F9)" if self.editing else "Geser manual (F9)"), "edit"),
                (tr("Setting (F7)"), "settings"),
                None,
                (tr("Keluar (F8)"), "quit")]

    def toggle_edit(self):
        self.editing = not self.editing
        self.set_click_through(not self.editing)
        self.canvas.configure(bg="#303040" if self.editing else KEY, cursor="fleur" if self.editing else "")
        self.draw()
        if not self.editing:
            self.save_pos()

    def work_area(self):
        area = wintypes.RECT()
        self.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)  # layar utama tanpa taskbar
        return area.left, area.top, area.right, area.bottom

    def move(self, geometry):
        self.root.geometry(geometry)
        self.root.update_idletasks()
        self.save_pos()
        self.draw()

    def place(self, name):
        x, y = preset_position(name, self.work_area(), self.root.winfo_width(), self.root.winfo_height())
        self.move(f"+{x}+{y}")

    def set_size(self, size):
        r = self.root
        x, y, w, h = resized((r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height()), size, self.work_area())
        self.move(f"{w}x{h}+{x}+{y}")

    def apply_settings(self, cfg):
        """Semua setting selain username/channel."""
        self.language = cfg.get("language", "id")
        self.ttl = clean_number(cfg.get("fade_seconds", ""), "fade_seconds")
        self.max_lines = clean_number(cfg.get("max_lines", ""), "max_lines")
        self.font, self.outline, self.colors, self.labels = make_look(cfg)
        self.set_font(self.font[1])

    def set_font(self, size):
        family, _, weight = self.font
        self.font = (family, size, weight)
        self.small = (family, max(8, size - 3), "bold")
        self.drawn = None  # paksa gambar ulang

    @property
    def look(self):
        return self.font, self.outline, self.colors, self.labels

    def choose_font(self, size):
        self.set_font(size)
        self.draw()
        self.cfg["font_size"] = str(size)
        try:
            CONFIG.write_text(format_config(dict(self.cfg)), encoding="utf-8")
        except OSError as e:
            self.status["!"] = translate(self.language, "ukuran huruf tidak tersimpan") + f": {e}"

    def quit(self):
        self.save_pos()
        self.tray.close()  # tanpa ini ikonnya tertinggal di tray
        self.root.destroy()

    def pump(self):
        while not self.commands.empty():
            command = self.commands.get()
            if command == "quit":
                self.quit()
                return
            if command == "edit":
                self.toggle_edit()
            elif command == "settings":
                self.open_settings()
            else:
                kind, value = command
                {"pos": self.place, "size": self.set_size, "font": self.choose_font}[kind](value)
        # Hanya UI yang mengambil pesan. Batasi satu putaran walau chat terus masuk.
        pending = len(self.inbox)
        if pending:
            for _ in range(pending):
                self.messages.append(self.inbox.popleft())
            self.draw()
        self.root.after(200, self.pump)

    def pressed(self, vk):
        now = bool(self.user32.GetAsyncKeyState(vk) & 0x8000)
        fresh = now and vk not in self.held
        self.held.add(vk) if now else self.held.discard(vk)
        return fresh

    def save_pos(self):
        try:
            POS_FILE.parent.mkdir(parents=True, exist_ok=True)
            POS_FILE.write_text(self.root.geometry())
        except OSError:
            pass  # Position is optional. Keep hotkeys and shutdown working.

    def keys(self):
        if self.pressed(QUIT_KEY):
            self.quit()
            return
        if self.pressed(EDIT_KEY):
            self.toggle_edit()
        if self.pressed(SETTINGS_KEY):
            self.open_settings()
        self.root.after(100, self.keys)

    def open_settings(self, draft=None):
        if self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.restore_settings()
            self.settings_window.lift()
            self.settings_window.focus_force()
            return
        # dimuat di sini, bukan di atas: hemat sekitar 2 MB selama jendela setting tidak pernah dibuka
        from tkinter import colorchooser, font as tkfont, messagebox, ttk
        import chat_ui as ui

        current = self.cfg if draft is None else draft
        code = current.get("language", "id")
        if code not in LANGUAGES:
            code = "id"

        def tr(text):
            return translate(code, text)

        self.settings_window = win = tk.Toplevel(self.root)
        win.withdraw()  # disusun dulu baru ditampilkan, biar tidak kedip
        win.title(tr("Setting ChatOverlay"))
        win.resizable(False, False)
        win.attributes("-topmost", True)
        ui.setup(win)

        font, outline, colors, labels = make_look(current)
        text = {key: current.get(key, "").strip() for key in ("tiktok", "youtube")}
        text.update({"font_family": font[0], "bold": "1" if "bold" in font[2] else "0",
                     "italic": "1" if "italic" in font[2] else "0",
                     "show_label": "1" if labels else "0", **colors})
        form = {key: tk.StringVar(win, value) for key, value in text.items()}
        for key in NUMBERS:
            form[key] = tk.IntVar(win, clean_number(current.get(key, ""), key))
        win.form = form

        def number(parent, key, caption=None):
            _, _, low, high = NUMBERS[key]
            ui.slider(parent, tr(caption or NUMBERS[key][0]), form[key], low, high)

        top = tk.Frame(win, bg=ui.BG)
        top.grid(row=0, column=0, columnspan=2, sticky="we", padx=24, pady=(16, 12))
        ui.label(top, "ChatOverlay", ui.FG, ui.TITLE_FONT).pack(side="left")
        summary = ui.label(top, "")
        summary.pack(side="left", padx=12, pady=(4, 0))

        def refresh_status():
            text = connection_summary(getattr(self, "status", {}), code)
            if not text and time.monotonic() < getattr(self, "welcome_until", 0):
                text = tr("F7 setting · F9 geser · F8 keluar")
            summary.configure(text=text or tr("Chat TikTok dan YouTube di atas game"))

        win.refresh_status = refresh_status
        refresh_status()

        def switch_language(_):
            selected = tuple(LANGUAGES)[win.language.current()]
            if selected == code:
                return
            # Rebuild only the dialog. Keep unsaved values separate until Save.
            pending = {key: str(var.get()) for key, var in form.items()}
            pending["language"] = selected
            win.destroy()
            self.open_settings(pending)

        win.language = ttk.Combobox(top, values=tuple(LANGUAGES.values()), state="readonly",
                                    width=16, style="Dark.TCombobox", font=ui.FONT)
        win.language.set(LANGUAGES[code])
        win.language.pack(side="right")
        ui.label(top, tr("Bahasa"), ui.DIM, ui.SMALL_FONT).pack(side="right", padx=6)
        win.language.bind("<<ComboboxSelected>>", switch_language)

        stage = ui.game_scene(win, 656, 168)  # satu-satunya bagian yang berwarna: hasil setting di dalam game
        stage.grid(row=1, column=0, columnspan=2, padx=24)

        left, right = tk.Frame(win, bg=ui.BG), tk.Frame(win, bg=ui.BG)
        left.grid(row=2, column=0, sticky="nsew", padx=(24, 6), pady=(12, 0))
        right.grid(row=2, column=1, sticky="nsew", padx=(6, 24), pady=(12, 0))

        accounts = ui.card(left, tr("Akun"))
        first = ui.entry(accounts, form["tiktok"], tr("Username TikTok"), tr("Boleh tempel link profil"))
        ui.entry(accounts, form["youtube"], tr("Channel YouTube"), tr("@namachannel, live dicari otomatis"))
        behaviour = ui.card(left, "Chat", fill=True)
        number(behaviour, "max_lines")
        number(behaviour, "fade_seconds")

        look_card = ui.card(right, tr("Tampilan"), fill=True)
        row = tk.Frame(look_card, bg=ui.CARD)
        row.pack(fill="x", pady=(0, 12))
        family = ttk.Combobox(row, textvariable=form["font_family"], width=20, style="Dark.TCombobox",
                              font=ui.FONT,  # "@..." = font vertikal, tidak berguna di sini
                              values=sorted(f for f in tkfont.families(win) if not f.startswith("@")))
        family.pack(side="left")
        ui.toggle(row, tr("Miring"), form["italic"]).pack(side="right")
        ui.toggle(row, tr("Tebal"), form["bold"]).pack(side="right", padx=4)
        number(look_card, "font_size")
        number(look_card, "outline_width", "Tebal outline")
        row = tk.Frame(look_card, bg=ui.CARD)
        row.pack(fill="x", pady=(4, 8))
        ui.label(row, tr("Warna")).pack(side="left")
        ui.toggle(row, tr("Label TT / YT"), form["show_label"]).pack(side="right")
        swatches = tk.Frame(look_card, bg=ui.CARD)
        swatches.pack(fill="x")

        def color_swatch(key, caption, title):
            def pick():
                chosen = colorchooser.askcolor(form[key].get(), parent=win, title=title)[1]
                if chosen:  # None kalau dibatalkan
                    form[key].set(clean_color(chosen, key))
                    swatch.configure(bg=form[key].get(), activebackground=form[key].get())

            swatch = ui.swatch(swatches, caption, form[key].get(), pick)

        for (key, (title, _)), caption in zip(COLOR_SETTINGS.items(), ("Chat", "Nama", "TT", "YT", "Outline")):
            color_swatch(key, tr(caption), tr(title))

        def preview(*_):
            look = make_look({key: str(var.get()) for key, var in form.items()})
            stage.delete("line")
            y = 156
            for sample in (("YT", "Sari", "gg wp, clutch parah!"), ("TT", "budi", "halo bang"),
                           ("YT", "Dimas", "nice shot")):
                y = chat_line(stage, look, y, 380, *sample, tags="line") - 4

        restore_timer = None

        def restore_settings():
            nonlocal restore_timer
            if restore_timer is not None:
                win.after_cancel(restore_timer)
                restore_timer = None
                self.preview = ()
                self.draw()
            win.deiconify()

        win.restore_settings = restore_settings

        def try_overlay():
            nonlocal restore_timer
            # Keep draining real chat while the samples temporarily cover it.
            self.preview = tuple((0, p, name, f"[TEST] {text}") for p, name, text in SAMPLES)
            self.draw()
            if restore_timer is not None:
                win.after_cancel(restore_timer)
            win.withdraw()
            restore_timer = win.after(4000, restore_settings)

        def release_form(event):
            if event.widget is not win:
                return
            if restore_timer is not None:
                win.after_cancel(restore_timer)
                self.preview = ()
            # Tk menyimpan callback preview, slider, dan toggle setelah jendela ditutup.
            for variable in form.values():
                for modes, token in variable.trace_info():
                    variable.trace_remove(modes, token)
            self.settings_window = None

        win.bind("<Destroy>", release_form)
        for variable in form.values():
            variable.trace_add("write", preview)
        preview()

        def save(_=None):
            values = {key: var.get() for key, var in form.items()}
            values["language"] = code
            try:
                values["tiktok"] = clean_tiktok(values["tiktok"])
            except ValueError as e:
                messagebox.showerror("ChatOverlay", tr(str(e)), parent=win)
                first.focus_set()
                return
            values["youtube"] = clean_youtube(values["youtube"])
            values["font_family"] = values["font_family"].strip() or STYLE["font_family"]
            try:
                CONFIG.write_text(format_config(values), encoding="utf-8")
            except OSError as e:
                messagebox.showerror("ChatOverlay", tr("Gagal menyimpan setting") + f":\n{e}", parent=win)
                return
            # restart cuma kalau akunnya ganti; tampilan diterapkan langsung biar tidak nyambung ulang terus
            if any(values[k] != self.cfg.get(k, "").strip() for k in ("tiktok", "youtube")):
                restart()
                self.quit()
                return
            self.cfg.update({key: str(value) for key, value in values.items()})
            self.apply_settings(self.cfg)
            win.destroy()
            self.draw()

        footer = tk.Frame(win, bg=ui.BG)
        footer.grid(row=3, column=0, columnspan=2, sticky="we", padx=24, pady=16)
        for key, meaning in (("F7", "setting"), ("F9", "geser"), ("F8", "keluar")):
            ui.keycap(footer, key, tr(meaning))
        ui.button(footer, tr("Simpan"), save, primary=True).pack(side="right")
        ui.button(footer, tr("Keluar overlay"), self.quit).pack(side="right", padx=8)
        ui.button(footer, tr("Tes overlay"), try_overlay).pack(side="right")
        win.bind("<Return>", save)
        win.bind("<Escape>", lambda _: win.destroy())

        win.update_idletasks()
        x = (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
        y = max(0, (win.winfo_screenheight() - win.winfo_reqheight()) // 2 - 40)
        win.geometry(f"+{x}+{y}")
        ui.dark_titlebar(win)
        win.deiconify()
        win.focus_force()
        first.focus_set()

    def press(self, event):
        r = self.root
        self.start_drag = (event.x_root, event.y_root, r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height())
        self.resizing = self.on_grip(event)

    def on_grip(self, event):
        return event.x > self.root.winfo_width() - 30 and event.y > self.root.winfo_height() - 30

    def hover(self, event):
        if self.editing:
            self.canvas.configure(cursor="size_nw_se" if self.on_grip(event) else "fleur")

    def draw_edit_frame(self, width, height):
        c, yellow = self.canvas, "#ffd24a"
        font = ("Segoe UI", 10, "bold")
        c.create_rectangle(1, 1, width - 2, height - 2, outline=yellow, width=2)
        c.create_rectangle(0, 0, width, 34, fill=yellow, outline="")
        c.create_text(8, 17, text=translate(self.language, "Tarik untuk pindah"), font=font, anchor="w", fill="#1f1f2b")
        c.create_rectangle(width - 84, 5, width - 6, 29, fill="#1f1f2b", outline="", tags="done")
        c.create_text(width - 45, 17, text=translate(self.language, "SELESAI"), font=font, fill="#ffffff", tags="done")
        c.create_polygon(width, height - 30, width, height, width - 30, height, fill=yellow)

    def drag(self, event):
        if not self.editing:
            return
        px, py, x, y, w, h = self.start_drag
        dx, dy = event.x_root - px, event.y_root - py
        if self.resizing:
            self.root.geometry(f"{max(200, w + dx)}x{max(150, h + dy)}")
            self.draw()
        else:
            self.root.geometry(f"+{x + dx}+{y + dy}")

    def draw(self):
        now = time.monotonic()
        self.messages = trim(self.messages, now, self.ttl, self.max_lines)
        width, height = self.root.winfo_width(), self.root.winfo_height()
        status = tuple(self.status.items())  # salinan: thread chat bisa mengubah dict-nya
        for platform, state in status:
            if state:
                self.connected_at.pop(platform, None)
            else:
                self.connected_at.setdefault(platform, now)
        lines = status_lines(status, self.connected_at, now, self.language)
        if now < self.welcome_until:
            lines += [(translate(self.language, text), WHITE) for text in
                      ("F7 setting · F9 geser · F8 keluar", "Menu juga ada di ikon tray dekat jam")]
        # tuple, bukan list: pump() menambah ke list yang sama, jadi salinan list akan ikut berubah
        messages = self.preview or tuple(self.messages)
        state = (messages, tuple(lines), width, height, self.editing)
        if state == self.drawn:  # tidak ada yang berubah, jangan gambar ulang
            return
        self.drawn = state
        c = self.canvas
        c.delete("all")
        y = 40 if self.editing else 6
        for text, color in lines:
            item = outlined(c, self.look, 8, y, color, text=text, font=self.small, anchor="nw", width=width - 16)
            y = c.bbox(item)[3] + 2
        top = y if lines or self.editing else 0
        y = height - 8
        for _, platform, name, text in reversed(messages):
            if y <= top:
                break
            line_top = chat_line(c, self.look, y, width, platform, name, text, tags="latest")
            if top and line_top < top:
                c.delete("latest")
                continue
            c.dtag("latest")
            y = line_top - 4
        if self.editing:
            self.draw_edit_frame(width, height)


if __name__ == "__main__":
    if "--check" in sys.argv:
        self_check()
        sys.exit()
    cfg = load_config()
    overlay = Overlay(cfg)
    sources = [("TEST", fake, None)] if "--test" in sys.argv else [
        (p, fn, cfg.get(key, "").strip()) for p, fn, key in (("TT", tiktok, "tiktok"), ("YT", youtube, "youtube"))
        if cfg.get(key, "").strip()]
    if len(sources) == 1 and sources[0][0] == "TT" and not limit_resident_memory():
        overlay.status["!"] = "Windows tidak menerapkan batas RAM 50 MiB"
    for source in sources:
        overlay.start(*source)
    overlay.welcome()
    if not sources:
        overlay.status["!"] = "belum ada setting, tekan F7"
        overlay.open_settings()
    overlay.root.mainloop()

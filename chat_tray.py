"""Ikon tray Windows pakai ctypes (tanpa pystray/Pillow, biar tetap enteng).

Jalan di thread sendiri dengan window tersembunyi, karena callback ctypes di dalam loop Tkinter bisa crash.
Klik ikon (kiri atau kanan) membuka menu; perintah yang dipilih dikirim lewat on_command.
"""
import ctypes
import sys
import threading
from ctypes import wintypes as w

WM_DESTROY, WM_CLOSE, WM_TRAY = 0x2, 0x10, 0x8001
NIM_ADD, NIM_DELETE = 0, 2
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

# instance sendiri, supaya argtypes di sini tidak mengubah ctypes.windll milik modul lain
user32 = ctypes.WinDLL("user32")
shell32 = ctypes.WinDLL("shell32")
kernel32 = ctypes.WinDLL("kernel32")


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", w.HINSTANCE), ("hIcon", w.HICON),
                ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH), ("lpszMenuName", w.LPCWSTR),
                ("lpszClassName", w.LPCWSTR)]


class NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT),
                ("uCallbackMessage", w.UINT), ("hIcon", w.HICON), ("szTip", w.WCHAR * 128),
                ("dwState", w.DWORD), ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256),
                ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", w.HICON)]


def _declare(function, restype, *argtypes):
    function.restype, function.argtypes = restype, argtypes


_declare(user32.DefWindowProcW, LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_declare(user32.RegisterClassW, w.ATOM, ctypes.POINTER(WNDCLASS))
_declare(user32.RegisterWindowMessageW, w.UINT, w.LPCWSTR)
_declare(user32.CreateWindowExW, w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int,
         ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID)
_declare(user32.DestroyWindow, w.BOOL, w.HWND)
_declare(user32.PostMessageW, w.BOOL, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_declare(user32.GetMessageW, w.BOOL, ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT)
_declare(user32.DispatchMessageW, LRESULT, ctypes.POINTER(w.MSG))
_declare(user32.CreatePopupMenu, w.HMENU)
_declare(user32.AppendMenuW, w.BOOL, w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR)
_declare(user32.TrackPopupMenu, ctypes.c_int, w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
         w.HWND, w.LPVOID)
_declare(user32.DestroyMenu, w.BOOL, w.HMENU)
_declare(user32.SetForegroundWindow, w.BOOL, w.HWND)
_declare(user32.GetCursorPos, w.BOOL, ctypes.POINTER(w.POINT))
_declare(user32.LoadIconW, w.HICON, w.HINSTANCE, w.LPVOID)
_declare(shell32.ExtractIconW, w.HICON, w.HINSTANCE, w.LPCWSTR, w.UINT)
_declare(shell32.Shell_NotifyIconW, w.BOOL, w.DWORD, ctypes.POINTER(NOTIFYICONDATA))
_declare(kernel32.GetModuleHandleW, w.HMODULE, w.LPCWSTR)


def build_menu(items, commands):
    """items: (label, perintah), (label, [submenu]) atau None untuk garis. ID menu = posisi di commands + 1."""
    menu = user32.CreatePopupMenu()
    for item in items:
        if item is None:
            user32.AppendMenuW(menu, 0x800, 0, None)  # MF_SEPARATOR
        elif isinstance(item[1], list):
            user32.AppendMenuW(menu, 0x10, build_menu(item[1], commands), item[0])  # MF_POPUP
        else:
            commands.append(item[1])
            user32.AppendMenuW(menu, 0, len(commands), item[0])
    return menu


class Tray(threading.Thread):
    def __init__(self, tooltip, menu, on_command):
        """menu() dan on_command(perintah) dipanggil dari thread tray: jangan sentuh Tkinter di dalamnya."""
        super().__init__(daemon=True)
        self.tooltip, self.menu, self.on_command = tooltip, menu, on_command
        self.hwnd = None
        self.added = False
        self.ready = threading.Event()
        self.start()
        self.ready.wait(5)

    def run(self):
        instance = kernel32.GetModuleHandleW(None)
        self.proc = WNDPROC(self.window_proc)  # disimpan di self supaya tidak dibuang garbage collector
        cls = WNDCLASS(lpfnWndProc=self.proc, hInstance=instance, lpszClassName="ChatOverlayTray")
        user32.RegisterClassW(ctypes.byref(cls))
        self.taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        self.hwnd = user32.CreateWindowExW(0, cls.lpszClassName, self.tooltip, 0, 0, 0, 0, 0, None, None,
                                           instance, None)
        icon = shell32.ExtractIconW(None, sys.executable, 0) or user32.LoadIconW(None, 32512)
        self.data = NOTIFYICONDATA(cbSize=ctypes.sizeof(NOTIFYICONDATA), hWnd=self.hwnd, uID=1,
                                   uFlags=0x1 | 0x2 | 0x4,  # NIF_MESSAGE, NIF_ICON, NIF_TIP
                                   uCallbackMessage=WM_TRAY, hIcon=icon, szTip=self.tooltip)
        self.added = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self.data)))
        self.ready.set()
        msg = w.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.DispatchMessageW(ctypes.byref(msg))

    def window_proc(self, hwnd, message, wparam, lparam):
        if message == WM_TRAY and lparam in (0x202, 0x205):  # klik kiri / kanan dilepas
            self.show_menu()
        elif message == self.taskbar_created:  # explorer restart: ikon harus dipasang lagi
            shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self.data))
        elif message == WM_DESTROY:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self.data))
            user32.PostQuitMessage(0)
        else:
            return user32.DefWindowProcW(hwnd, message, wparam, lparam)
        return 0

    def show_menu(self):
        commands = []
        menu = build_menu(self.menu(), commands)
        point = w.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        user32.SetForegroundWindow(self.hwnd)  # tanpa ini menu tidak menutup saat klik di luar
        choice = user32.TrackPopupMenu(menu, 0x2 | 0x80 | 0x100, point.x, point.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, 0, 0, 0)
        user32.DestroyMenu(menu)
        if choice:
            self.on_command(commands[choice - 1])

    def notify(self, title, text):
        """Balon notifikasi Windows di ikon tray (NIF_INFO)."""
        if not self.added:
            return
        self.data.uFlags |= 0x10
        self.data.szInfoTitle, self.data.szInfo = title[:63], text[:255]
        shell32.Shell_NotifyIconW(1, ctypes.byref(self.data))  # NIM_MODIFY
        self.data.uFlags &= ~0x10  # jangan muncul lagi saat ikon dipasang ulang setelah explorer restart

    def close(self):
        user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
        self.join(2)

"""Measure a disposable Windows build without recording message text."""
import argparse
import re
import ctypes as c
import os
import shutil
import statistics
import subprocess
import tempfile
import time
from ctypes import wintypes as w
from pathlib import Path

root = Path(__file__).resolve().parents[1]
user = c.windll.user32
gdi = c.windll.gdi32
user.SetProcessDPIAware()
handle = c.c_void_p
for fn, res, args in [
    (user.GetDC,handle,[handle]),
    (user.ReleaseDC,c.c_int,[handle,handle]),
    (user.PrintWindow,w.BOOL,[handle,handle,w.UINT]),
    (gdi.CreateCompatibleDC,handle,[handle]),
    (gdi.CreateCompatibleBitmap,handle,[handle,c.c_int,c.c_int]),
    (gdi.SelectObject,handle,[handle,handle]),
    (gdi.DeleteObject,w.BOOL,[handle]),
    (gdi.DeleteDC,w.BOOL,[handle]),
    (gdi.GetBitmapBits,c.c_long,[handle,c.c_long,handle]),
]:
    fn.argtypes = args
    fn.restype = res


class Mem(c.Structure):
    _fields_=[('cb',w.DWORD),('fault',w.DWORD)]+[(k,c.c_size_t) for k in 'peak ws a b d e f g pm pws shared'.split()]


def memory(p):
    m=Mem()
    if not c.windll.psapi.GetProcessMemoryInfo(handle(int(p._handle)), c.byref(m), c.sizeof(m)):
        raise c.WinError()
    return [getattr(m,k)/1048576 for k in ['pws','pm','ws']]


def stats(p):
    hwnds = []
    @c.WINFUNCTYPE(w.BOOL,handle,w.LPARAM)
    def callback(h, _):
        pid = w.DWORD()
        user.GetWindowThreadProcessId(handle(h), c.byref(pid))
        if pid.value == p.pid and user.IsWindowVisible(handle(h)):
            name=c.create_unicode_buffer(96)
            user.GetClassNameW(handle(h),name,96)
            if name.value=='TkTopLevel':
                hwnds.append(h)
        return True
    user.EnumWindows(callback,0)
    if not hwnds:
        return (0,0,0,0)
    h=hwnds[0]
    dc=user.GetDC(h)
    dest=gdi.CreateCompatibleDC(dc)
    bmp=gdi.CreateCompatibleBitmap(dc,380,420)
    old=gdi.SelectObject(dest,bmp)
    try:
        if not user.PrintWindow(h, dest, 3):
            raise OSError("PrintWindow failed")
        pixels=c.create_string_buffer(380*420*4)
        if gdi.GetBitmapBits(bmp, len(pixels), pixels) != len(pixels):
            raise OSError("Incomplete bitmap from GetBitmapBits")
        # Count status yellow, label pink, message white and background. No image saved.
        return tuple(pixels.raw.count(color) for color in (b'\x4a\xd2\xff', b'\x7b\x4f\xff', b'\xff\xff\xff',b'\x01\x01\x01'))
    finally:
        gdi.SelectObject(dest,old)
        gdi.DeleteObject(bmp)
        gdi.DeleteDC(dest)
        user.ReleaseDC(h,dc)


def cpu(p):
    vals=[c.c_ulonglong() for i in range(4)]
    if not c.windll.kernel32.GetProcessTimes(handle(int(p._handle)), *[c.byref(v) for v in vals]):
        raise c.WinError()
    return (vals[2].value+vals[3].value)/1e7


def trial(mode,seconds,folder):
    package = root / "dist" / "ChatOverlay"
    exe = folder / "ChatOverlay.exe"
    shutil.copy2(package / exe.name, exe)
    shutil.copytree(package / "_internal", folder / "_internal")
    cfg = folder / "chat_overlay.ini"
    pos = folder / "ChatOverlay" / "pos.txt"
    pos.parent.mkdir()
    pos.write_text("380x420+10000+10000")
    pos.with_name("welcome.txt").write_text("1")  # Keep the tutorial out of pixel counts.
    env = dict(os.environ, LOCALAPPDATA=str(folder))
    account = '' if mode=='test' else mode
    settings = '[chat]\ntiktok = '+account+'\nyoutube = \nmax_lines = 12\nfade_seconds = 20\nfont_size = 11\noutline_width = 0\nbold = 1\nshow_label = 1\n'
    with cfg.open('x') as f:
        f.write(settings)
    p=None
    try:
        p=subprocess.Popen([str(exe)]+(['--test'] if mode=='test' else []),env=env,cwd=exe.parent)
        t=time.monotonic()
        values=[]
        colors=[]
        for i in range(1,seconds+1):
            time.sleep(max(0,t+i-time.monotonic()))
            if p.poll() is not None:
                raise RuntimeError(f'unexpected exit {p.returncode}')
            values.append(memory(p))
            if i in (1,2,3,seconds) or not i%5:
                colors.append(stats(p))
                print(i,'pws,pm,ws',*[round(v,2) for v in values[-1]],'yellow pink white bg',colors[-1],flush=True)
            if i==5:
                init=cpu(p)
                init_time=time.monotonic()
        if seconds>5: print('CPU % one core after 5s',round(100*(cpu(p)-init)/(time.monotonic()-init_time),3))
        for name,vals in zip(('pws','pm','ws'),zip(*values)):
            print(name,'median,max',round(statistics.median(vals),2),round(max(vals),2))
        print('has TikTok label',any(col[1] and col[2] for col in colors))
    finally:
        if p is not None and p.poll() is None:
            p.terminate()
            p.wait(5)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Measure a disposable copy of the Windows build.")
    parser.add_argument("mode", help="test for simulated chat, or a public TikTok username")
    parser.add_argument("seconds", type=int, nargs="?", default=60)
    args = parser.parse_args()
    if args.seconds < 6 or not re.fullmatch(r"[A-Za-z0-9._]{1,24}", args.mode):
        parser.error("Use a username without @ and a duration of at least 6 seconds.")
    with tempfile.TemporaryDirectory(prefix="chat-overlay-") as directory:
        trial(args.mode, args.seconds, Path(directory))

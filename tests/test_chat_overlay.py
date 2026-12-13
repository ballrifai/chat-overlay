"""Regression checks. No live connections, global hotkeys, tray or config writes."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import chat_overlay as app


class OverlayTests(unittest.TestCase):

    def test_bad_config_preserved_and_accounts_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            cfg = Path(directory) / "chat_overlay.ini"
            with patch.object(app, "CONFIG", cfg):
                for data in (b"", b"[other]\na=1", b"[chat]\nfoo", b"[chat]\nyoutube=x\nyoutube=y", b"\xff"):
                    with self.subTest(data=data):
                        cfg.write_bytes(data)
                        before = set(cfg.parent.iterdir())
                        values = app.load_config()
                        self.assertEqual((values["tiktok"], values["youtube"]), ("", ""))
                        backup, = set(cfg.parent.iterdir()) - before
                        self.assertEqual(backup.read_bytes(), data)
                        self.assertEqual(app.load_config()["font_size"], "13")
                        self.assertEqual(set(cfg.parent.iterdir()), before | {backup})
                cfg.write_bytes(b"\xef\xbb\xbf[chat]\ntiktok=demo")
                self.assertEqual(app.load_config()["tiktok"], "demo")

    def test_unreadable_config_still_opens_settings(self):
        with patch.object(app, "CONFIG") as cfg:
            cfg.read_text.side_effect = PermissionError()
            values = app.load_config()
            self.assertFalse(values["tiktok"] or values["youtube"])
            cfg.rename.assert_not_called()
            cfg.open.assert_not_called()

    def test_quit_even_if_position_is_read_only(self):
        overlay = app.Overlay.__new__(app.Overlay)
        overlay.root = unittest.mock.Mock()
        overlay.tray = unittest.mock.Mock()
        with patch.object(app, "POS_FILE") as pos:
            pos.write_text.side_effect = PermissionError()
            overlay.quit()
        overlay.tray.close.assert_called_once()
        overlay.root.destroy.assert_called_once()

    def test_restore_position(self):
        with patch.object(app, "POS_FILE") as pos:
            root = unittest.mock.Mock()
            for value in ("", "broken", "0x420+1+2", "380x420", "123x45+1+2xyz"):
                with self.subTest(value=value):
                    pos.read_text.return_value = value
                    app.restore_position(root)
                    root.geometry.assert_called_with("380x420+30+200")
            pos.read_text.return_value = "480x320+20+40"
            app.restore_position(root)
            root.geometry.assert_called_with("480x320+20+40")
            root.geometry.side_effect = [app.tk.TclError(), None]
            app.restore_position(root)
            root.geometry.assert_called_with("380x420+30+200")
            root.geometry.side_effect = None
            for error in (PermissionError(), FileNotFoundError(), UnicodeError()):
                pos.read_text.side_effect = error
                app.restore_position(root)
                root.geometry.assert_called_with("380x420+30+200")
            pos.write_text.assert_not_called()

    def test_tiktok_memory_budget(self):
        with patch.object(app.ctypes.windll.kernel32, "SetProcessWorkingSetSizeEx") as limit:
            limit.return_value = 0
            self.assertFalse(app.limit_resident_memory())
            self.assertEqual(limit.call_args.args[2].value, 50 * 1024 * 1024)
            self.assertEqual(limit.call_args.args[3], 4)

    def test_tiktok_input(self):
        self.assertEqual(app.clean_tiktok("  "), "")
        for text in ("a.b_2", "@a.b_2", "www.tiktok.com/@a.b_2/",
                     "https://www.tiktok.com/@a.b_2/live?ref=demo#chat"):
            self.assertEqual(app.clean_tiktok(text), "a.b_2")
        for text in ("https://example.com/@foo", "https://tiktok.com.example.org/@foo", "@a/b", "a"*25):
            with self.assertRaises(ValueError):
                app.clean_tiktok(text)

    def test_chat_burst_keeps_newest(self):
        with (patch.object(app, "restore_position"),
              patch.object(app, "tk"), patch.object(app, "Tray"),
              patch.object(app, "ctypes"), patch.object(app.Overlay, "keys"),
              patch.object(app.Overlay, "keep_top")):
            overlay = app.Overlay({})
            overlay.root.winfo_height.return_value = 420
            overlay.root.winfo_width.return_value = 380
            overlay.canvas.bbox.return_value = (0, 22, 100, 40)
            for i in range(10000):
                overlay.push("TT", "name", str(i))
            self.assertEqual(len(overlay.inbox), 50)
            overlay.pump()
            self.assertEqual([m[-1] for m in overlay.messages], list(map(str, range(9988, 10000))))

    def test_settings_destroy_releases_all_traces(self):
        overlay = app.Overlay.__new__(app.Overlay)
        overlay.cfg = {}
        overlay.settings_window = None
        overlay.root = app.tk.Tk()
        overlay.root.withdraw()
        self.addCleanup(overlay.root.destroy)
        with patch.object(app.tk.Toplevel, "deiconify"), patch.object(app.tk.Toplevel, "focus_force"):
            for _ in range(3):
                overlay.open_settings()
                win = overlay.settings_window
                variables = list(win.form.values())
                self.assertTrue(all(var.trace_info() for var in variables))
                win.destroy()
                self.assertFalse(any(var.trace_info() for var in variables))
                self.assertIsNone(overlay.settings_window)

    def test_tiktok_uses_light_connector(self):
        with patch.dict(sys.modules, {"chat_tiktok": unittest.mock.Mock(), "TikTokLive": None}):
            app.tiktok("test", None, {})
            sys.modules["chat_tiktok"].listen.assert_called_once_with("test", None, {})

    def test_connection_summary(self):
        states = {"TT": "", "YT": ("channel belum live", 60)}
        self.assertEqual(app.connection_summary(states, "en"), "TT: Connected | YT: Offline")
        self.assertIn("Offline", app.status_lines(tuple(states.items()), {"TT": 0}, 30, "en")[0][0])
        self.assertEqual(app.connection_summary({"TT": "nyambung..."}, "en"), "TT: Connecting...")
        self.assertEqual(app.connection_summary({"TT": ("timeout", 60)}, "en"), "TT: Disconnected")
        self.assertEqual(app.connection_summary({"TT": ""}, "id"), "TT: Terhubung")

    def test_status_lines(self):
        status = (("TT", ""), ("YT", ("live selesai", 20)), ("!", "belum ada setting, tekan F7"))
        lines = app.status_lines(status, {"TT": 100}, 103, "en")
        self.assertEqual(lines, [("TT: Connected", app.GREEN),
                                 ("YT: Disconnected (stream ended), retrying in 20 s", app.YELLOW),
                                 ("!: No accounts configured. Press F7", app.YELLOW)])
        # "Terhubung" hilang sendiri setelah beberapa detik
        self.assertEqual(app.status_lines((("TT", ""),), {"TT": 100}, 100 + app.CONNECTED_SHOW, "id"), [])

    def make_overlay(self):
        o = app.Overlay.__new__(app.Overlay)
        o.root = app.tk.Tk()
        self.addCleanup(o.root.destroy)
        o.root.withdraw()
        o.root.geometry("300x260")
        o.root.update_idletasks()
        o.canvas = app.tk.Canvas(o.root)
        o.apply_settings({"font_size": "17", "outline_width": "0"})
        o.editing = False
        o.status = {}
        o.connected_at = {}
        o.welcome_until = 0
        o.preview = ()
        o.settings_window = None
        o.messages = []
        o.cfg = {}
        o.inbox = app.deque(maxlen=50)
        o.commands = app.queue.Queue()
        return o

    def test_preview_expires_without_displacing_live_messages(self):
        o = self.make_overlay()
        o.ttl, o.max_lines = 600, 4
        o.push("TT", "Bob", "before")
        with (patch.object(app.tk.Toplevel, "deiconify"),
              patch.object(app.tk.Toplevel, "focus_force"), patch.object(o.root, "after")):
            o.pump()
            o.open_settings()
            win = o.settings_window
            footer = win.grid_slaves(row=3)[0]
            button = next(b for b in footer.winfo_children()
                          if isinstance(b, app.tk.Button) and b["text"] == "Tes overlay")
            with patch.object(win, "after", return_value="preview") as timer, patch.object(win, "after_cancel"):
                button.invoke()
                delay, restore = timer.call_args.args
                self.assertEqual(delay, 4000)
                o.push("YT", "Ann", "during")
                o.pump()
                self.assertTrue(any("[TEST]" in o.canvas.itemcget(i, "text") for i in o.canvas.find_all()))
                restore()
            texts = [o.canvas.itemcget(i, "text") for i in o.canvas.find_all()]
            self.assertIn("TT  Bob: before", texts)
            self.assertIn("YT  Ann: during", texts)
            self.assertFalse(any("[TEST]" in t for t in texts))
            win.destroy()

    def test_long_message_does_not_hide_shorter_chat(self):
        o = self.make_overlay()
        o.status = {"TT": ""}
        now = app.time.monotonic()
        o.messages = [(now, "TT", "Bob", "hello"), (now, "TT", "Ann", "word " * 100)]
        o.draw()
        texts = [o.canvas.itemcget(i, "text") for i in o.canvas.find_all()]
        self.assertIn("TT: Terhubung", texts)
        self.assertIn("TT  Bob: hello", texts)
        self.assertFalse(any("Ann" in text for text in texts))

    def test_first_run(self):
        overlay = app.Overlay.__new__(app.Overlay)
        overlay.language = "id"
        overlay.tray = unittest.mock.Mock()
        overlay.welcome_until = 0
        with patch.object(app, "WELCOME_FILE") as seen:
            seen.exists.return_value = False
            overlay.welcome()
            overlay.tray.notify.assert_called_once()
            seen.write_text.assert_called_once()
            self.assertGreater(overlay.welcome_until, app.time.monotonic())
            seen.exists.return_value = True
            overlay.welcome()
            overlay.tray.notify.assert_called_once()  # cuma sekali seumur pemakaian


if __name__ == "__main__":
    unittest.main()

"""Regression checks. No live connections, global hotkeys, tray or config writes."""
import sys
import unittest
from unittest.mock import patch

import chat_overlay as app


class OverlayTests(unittest.TestCase):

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


if __name__ == "__main__":
    unittest.main()

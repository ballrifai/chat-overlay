import configparser
import unittest
from unittest.mock import Mock, patch

import chat_overlay as app


class LanguageTests(unittest.TestCase):
    def test_default_and_status(self):
        for code in ("id", "unknown", ""):
            self.assertEqual(app.translate(code, "Simpan"), "Simpan")
        self.assertEqual(app.status_text("en", ("live selesai", 20)),
                         "Disconnected (stream ended), retrying in 20 s")

    def test_switch_preserves_draft_and_saves_without_reconnect(self):
        o = app.Overlay.__new__(app.Overlay)
        o.root = app.tk.Tk()
        o.root.withdraw()
        self.addCleanup(o.root.destroy)
        o.settings_window = None
        o.cfg = {"tiktok": "demo"}
        o.editing = False
        o.draw = Mock()
        o.apply_settings(o.cfg)
        with (patch.object(app.tk.Toplevel, "deiconify"),
              patch.object(app.tk.Toplevel, "focus_force"),
              patch.object(app, "CONFIG") as cfg, patch.object(app, "restart") as restart):
            o.open_settings()
            win = o.settings_window
            win.form["font_size"].set(17)
            win.form["tiktok"].set("draft")
            win.language.current(1)
            win.language.event_generate("<<ComboboxSelected>>")
            o.root.update()
            win = o.settings_window
            self.assertEqual(win.title(), "ChatOverlay Settings")
            self.assertEqual(win.form["font_size"].get(), 17)
            self.assertEqual(win.form["tiktok"].get(), "draft")
            cfg.write_text.assert_not_called()
            self.assertEqual(o.menu()[0][0], "Posisi")
            win.form["tiktok"].set("demo")
            footer = win.grid_slaves(row=3)[0]
            o.inbox = app.deque(maxlen=50)
            next(b for b in footer.winfo_children()
                 if isinstance(b, app.tk.Button) and b["text"] == "Test Overlay").invoke()
            self.assertFalse(o.inbox)
            self.assertEqual([m[3] for m in o.preview], [f"[TEST] {t}" for _, _, t in app.SAMPLES])
            self.assertEqual(win.state(), "withdrawn")
            cfg.write_text.assert_not_called()
            restart.assert_not_called()
            o.open_settings()
            self.assertIs(o.settings_window, win)
            self.assertFalse(o.preview)
            next(b for b in footer.winfo_children()
                 if isinstance(b, app.tk.Button) and b["text"] == "Save").invoke()
            restart.assert_not_called()
            parser = configparser.ConfigParser(interpolation=None)
            parser.read_string(cfg.write_text.call_args.args[0])
            self.assertEqual(parser["chat"]["language"], "en")
            self.assertEqual(o.menu()[0][0], "Position")
            self.assertEqual(o.menu()[0][1][0][1], ("pos", "atas-kiri"))
            o.cfg = parser["chat"]
            o.open_settings()
            self.assertEqual(o.settings_window.language.get(), "English")
            o.settings_window.language.current(0)
            o.settings_window.language.event_generate("<<ComboboxSelected>>")
            o.root.update()
            self.assertEqual(o.settings_window.title(), "Setting ChatOverlay")
            o.settings_window.destroy()
            cfg.write_text.assert_called_once()
            self.assertEqual(o.menu()[0][0], "Position")

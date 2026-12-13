"""Offline checks for live discovery and replay prevention."""
import unittest
from unittest.mock import Mock, patch

import chat_overlay as app


class YouTubeTests(unittest.TestCase):
    @patch("httpx.get")
    def test_only_live_channel_resolves(self, get):
        page = '<link rel="canonical" href="https://www.youtube.com/watch?v=abcdefghijk">'
        get.return_value.text = page + '"isLiveNow":false'
        with self.assertRaises(RuntimeError):
            app.live_video("@demo")
        get.return_value.text = page + '"isLiveNow":true'
        self.assertEqual(app.live_video("@demo"), "abcdefghijk")

    @patch("pytchat.create")
    def test_first_fetch_decides_live_or_replay(self, create):
        for replay in (True, False):
            with self.subTest(replay=replay):
                chat = create.return_value = Mock()
                chat.is_alive.side_effect = [True, False]
                chat.is_replay.return_value = False
                status = {"YT": "nyambung..."}
                push = Mock()
                item = Mock(message="hello")
                item.author.name = "user"
                batch = Mock()
                batch.sync_items.return_value = [item]

                def fetch():
                    self.assertEqual(status["YT"], "nyambung...")
                    chat.is_replay.return_value = replay
                    return batch

                chat.get.side_effect = fetch
                if replay:
                    with self.assertRaisesRegex(RuntimeError, "video tidak sedang live"):
                        app.youtube("abcdefghijk", push, status)
                    chat.terminate.assert_called_once_with()
                    batch.sync_items.assert_not_called()
                    push.assert_not_called()
                    self.assertEqual(status["YT"], "nyambung...")
                else:
                    app.youtube("abcdefghijk", push, status)
                    self.assertEqual(status["YT"], "")
                    push.assert_called_once_with("YT", "user", "hello")

    @patch("pytchat.create")
    def test_replay_is_closed_without_displaying_comments(self, create):
        chat = create.return_value
        chat.is_replay.return_value = True
        push = Mock()
        with self.assertRaises(RuntimeError):
            app.youtube("abcdefghijk", push, {})
        chat.terminate.assert_called_once_with()
        push.assert_not_called()

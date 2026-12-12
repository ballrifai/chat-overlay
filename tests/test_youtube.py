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
    def test_replay_is_closed_without_displaying_comments(self, create):
        chat = create.return_value
        chat.is_replay.return_value = True
        push = Mock()
        with self.assertRaises(RuntimeError):
            app.youtube("abcdefghijk", push, {})
        chat.terminate.assert_called_once_with()
        push.assert_not_called()

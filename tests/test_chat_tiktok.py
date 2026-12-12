import gzip
import unittest
from unittest.mock import Mock, patch

import chat_tiktok as tt


class ChatTests(unittest.TestCase):

    def test_invalid_input_never_reaches_network(self):
        with patch.object(tt, "urlopen") as request:
            for value in ("", "https://example.org/live?ref=dummy", "https://eviltiktok.com/@foo",
                          "foo?token=dummy", "a b", "@@foo", "a.", "tiktok.com/@foo/video/1"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    tt.find_room(value)
            request.assert_not_called()

    def test_malformed_items_do_not_hide_later_comments(self):
        bad = b"\x0a\x07x"
        good = tt.Item(method="WebcastChatMessage", payload=tt.Chat(content="OK").SerializeToString())
        items = [good, tt.Item(method="WebcastChatMessage", payload=bad),
                 tt.Item(method="WebcastChatMessage", payload=tt.Chat(user=bad).SerializeToString()),
                 tt.Item(method="WebcastControlMessage", payload=bad), good]
        push = Mock()
        self.assertTrue(tt.comments(tt.Result(messages=items), push))
        self.assertEqual(push.call_count, 2)
        push.assert_called_with("TT", "?", "OK")

    def test_text_capped_before_push(self):
        user = tt.User(nickname="n" * 100).SerializeToString()
        chat = tt.Chat(user=user, content="x" * 2000)
        item = tt.Item(method="WebcastChatMessage", payload=chat.SerializeToString())
        push = Mock()
        tt.comments(tt.Result(messages=[item]), push)
        push.assert_called_once_with("TT", "n" * 64, "x" * 500)

    def test_replay(self):
        # Serialized by TikTokLiveProto 0.2.2, independent of the compact schema.
        payload = bytes.fromhex("0a250a1257656263617374436861744d657373616765120f12061a04427564691a0548616c6f212a03666f6f4801")
        for data in payload, gzip.compress(payload):
            ws, push = Mock(), Mock()
            wire = tt.Frame(log_id=5, kind="msg", payload=data).SerializeToString()
            self.assertTrue(tt.receive(ws, wire, push, 123))
            push.assert_called_once_with("TT", "Budi", "Halo!")
            ws.send.assert_called_once_with(bytes.fromhex("1005320270623a0361636b4203666f6f"))

    def test_url_uses_percent_encoding(self):
        result = tt.Result(server="wss://webcast-ws.tiktok.com/ws", cursor="a",
                           params=[tt.Pair(key="k", value="x y+")])
        self.assertIn("k=x%20y%2B", tt.socket_url(result, 123))

    def test_enter_room_on_first_packet(self):
        ws = Mock()
        frame = tt.Frame(kind="msg", payload=tt.Result(first=True).SerializeToString())
        tt.receive(ws, frame.SerializeToString(), Mock(), 123)
        sent = tt.Frame.FromString(ws.send.call_args.args[0])
        self.assertEqual(sent.kind, "im_enter_room")
        self.assertEqual(tt.Enter.FromString(sent.payload).room, 123)

    def test_end(self):
        result = tt.Result(messages=[tt.Item(method="WebcastControlMessage", payload=b"\x10\x03")])
        frame = tt.Frame(kind="msg", payload=result.SerializeToString())
        self.assertFalse(tt.receive(Mock(), frame.SerializeToString(), Mock(), 123))

    def test_invalid_payloads(self):
        with patch.object(tt, "LIMIT", 100):
            with self.assertRaises(ValueError):
                tt.decode(gzip.compress(b"x" * 200))
        with self.assertRaises(tt.DecodeError):
            tt.decode(b"\x0a\x07x")

    def test_reject_untrusted_server(self):
        for url in ("ws://a.tiktok.com", "wss://evil.tiktok.com.example", "wss://example.org"):
            initial = tt.Result(server=url, cursor="a", params=[tt.Pair(key="k", value="v")])
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "^Alamat server TikTok tidak valid$"):
                tt.socket_url(initial, 123)


if __name__ == "__main__":
    unittest.main()

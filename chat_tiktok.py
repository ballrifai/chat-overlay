"""Read-only public TikTok chat. Wire fields from TikTokLiveProto v3 (0.2.2)."""
import gzip
import io
import json
import time
from http.cookies import SimpleCookie
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
from google.protobuf.message import DecodeError
from websockets.sync.client import connect

from chat_input import clean_tiktok

LIMIT = 2 * 1024 * 1024
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


# Load only the fields used here. Protobuf skips gifts and other unrelated data.
def schema():
    file = descriptor_pb2.FileDescriptorProto(name="chat.proto", syntax="proto3")
    f = descriptor_pb2.FieldDescriptorProto
    def message(name, *fields):
        desc = file.message_type.add(name=name)
        for number, key, kind in fields:
            if isinstance(kind, str):
                desc.field.add(number=number, name=key, type=f.TYPE_MESSAGE,
                               type_name=kind, label=f.LABEL_REPEATED)
            else:
                desc.field.add(number=number, name=key, type=kind)
    integer, string, raw = f.TYPE_INT64, f.TYPE_STRING, f.TYPE_BYTES
    message("Item", (1, "method", string), (2, "payload", raw))
    message("Pair", (1, "key", string), (2, "value", string))
    message("Result", (1, "messages", "Item"), (2, "cursor", string), (5, "ext", raw),
            (7, "params", "Pair"), (9, "ack", f.TYPE_BOOL), (10, "server", string), (11, "first", f.TYPE_BOOL))
    message("Frame", (2, "log_id", integer), (6, "encoding", string), (7, "kind", string), (8, "payload", raw))
    message("Enter", (1, "room", integer), (4, "live", integer), (5, "identity", string), (9, "filter", string))
    message("Heartbeat", (1, "room", integer), (2, "seq", integer))
    message("Chat", (2, "user", raw), (3, "content", string))
    message("User", (3, "nickname", string))
    message("Control", (2, "action", integer))
    types = descriptor_pool.DescriptorPool().Add(file).message_types_by_name
    return [message_factory.GetMessageClass(types[m.name]) for m in file.message_type]


Item, Pair, Result, Frame, Enter, Heartbeat, Chat, User, Control = schema()


def decode(data):
    if data.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Paket TikTok terlalu besar")
    return Result.FromString(data)


def find_room(user):
    user = clean_tiktok(user)
    if not user:
        raise ValueError("Username TikTok kosong")
    query = urlencode(dict(uniqueId=user, sourceType=54, aid=1988,
                           app_name="tiktok_web", device_platform="web_pc"))
    req = Request("https://www.tiktok.com/api-live/user/room/?" + query,
                  headers={"User-Agent": UA, "Referer": "https://www.tiktok.com/"})
    with urlopen(req, timeout=12) as response:
        info = json.loads(response.read(LIMIT))
    data = info.get("data") or {}
    room = (data.get("user") or {}).get("roomId")
    if not room or room == "0" or (data.get("liveRoom") or {}).get("status") == 4:
        raise RuntimeError("Akun tidak ditemukan atau belum live")
    return int(room)


def fetch(room):
    query = urlencode(dict(client="ttlive-python", room_id=room, user_agent=UA, platform="web", client_enter="true"))
    req = Request("https://api.eulerstream.com/webcast/fetch?" + query, headers={"User-Agent": "ChatOverlay/1"})
    with urlopen(req, timeout=15) as response:
        jar = SimpleCookie(response.headers.get("X-Set-TT-Cookie", ""))
        cookies = "; ".join(f"{k}={m.value}" for k, m in jar.items())
        return decode(response.read(LIMIT + 1)), cookies

def socket_url(initial, room):
    url = urlsplit(initial.server)
    if (url.scheme != "wss" or not (url.hostname or "").endswith((".tiktok.com", ".eulerstream.com"))
            or url.username or url.port not in (443, None) or url.query or url.fragment):
        raise ValueError("Alamat server TikTok tidak valid")
    if not initial.cursor or not initial.params:
        raise ValueError("Data koneksi TikTok tidak lengkap")
    params = {p.key: p.value for p in initial.params if p.value}
    params.update(aid=1988, app_language="id", app_name="tiktok_web", browser_platform="Win32",
                  browser_language="id-ID", browser_name="Mozilla", browser_version=UA.split("/", 1)[1],
                  browser_online="true", cookie_enabled="true", tz_name="Asia/Jakarta", device_platform="web",
                  identity="audience", live_id=12, sup_ws_ds_opt=1, update_version_code="2.0.0",
                  version_code=180800, client_enter=1, ws_direct=1, did_rule=3, webcast_language="id",
                  screen_width=1920, screen_height=1080, heartbeat_duration=10000, resp_content_type="protobuf",
                  history_comment_count=6, last_rtt=150, room_id=room, compress="gzip")
    return initial.server + "?" + urlencode(params, quote_via=quote) + "&version_code=270000"


def send(ws, kind, payload, log_id=0):
    ws.send(Frame(kind=kind, encoding="pb", payload=payload, log_id=log_id).SerializeToString())


def comments(result, push):
    for item in result.messages:
        try:
            if item.method == "WebcastControlMessage":
                if Control.FromString(item.payload).action in (3, 4):
                    return False
                continue
            if item.method != "WebcastChatMessage":
                continue
            chat = Chat.FromString(item.payload)
            name = User.FromString(chat.user).nickname or "?"
        except DecodeError:
            continue
        push("TT", name[:64], chat.content[:500])
    return True


def enter_room(ws, room):
    enter = Enter(room=room, live=12, identity="audience", filter="0")
    send(ws, "im_enter_room", enter.SerializeToString())


def receive(ws, wire, push, room):
    frame = Frame.FromString(wire)
    if frame.kind != "msg":
        return True
    result = decode(frame.payload)
    if result.first:
        enter_room(ws, room)
    if result.ack:
        send(ws, "ack", result.ext or b"-", frame.log_id)
    return comments(result, push)


def listen(user, push, status):
    room = find_room(user)
    initial, cookies = fetch(room)
    with connect(socket_url(initial, room), subprotocols=["echo-protocol"], user_agent_header=UA,
                 additional_headers={"Cookie": cookies}, max_size=LIMIT, max_queue=8,
                 ping_interval=None, close_timeout=3) as ws:
        if initial.first:
            enter_room(ws, room)
        status["TT"] = ""
        if not comments(initial, push):
            return
        del initial
        sequence = 0
        next_ping = last_packet = time.monotonic()
        while True:
            now = time.monotonic()
            if now - last_packet > 60:
                raise TimeoutError("TikTok tidak merespons")
            if now >= next_ping:
                sequence += 1
                send(ws, "hb", Heartbeat(room=room, seq=sequence).SerializeToString())
                next_ping = now + 5
            try:
                wire = ws.recv(timeout=next_ping - now, decode=False)
            except TimeoutError:
                continue
            last_packet = time.monotonic()
            if not receive(ws, wire, push, room):
                return

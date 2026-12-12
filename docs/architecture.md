# How a comment reaches the screen

```mermaid
flowchart LR
    TT[TikTok public room] --> T[WebSocket and Protobuf]
    E[Euler Stream] -->|connection setup| T
    Y[YouTube Live] --> P[pytchat]
    T --> Q[Newest 50 messages]
    P --> Q
    Q --> UI[Tkinter canvas]
    W[Win32 tray and hotkeys] --> UI
```

Each enabled platform has a worker thread. Only the UI thread draws on the canvas. It drains up to 50 messages per pass every 200 ms. During a burst, the oldest pending messages drop first. This keeps the conversation current at the cost of losing older messages.

| Module | Responsibility |
| --- | --- |
| `chat_overlay.py` | Launch, UI loop, YouTube, retries and settings |
| `chat_language.py` | Indonesian and English interface labels and status messages |
| `chat_input.py` | TikTok validation for the form and configuration file |
| `chat_tiktok.py` | Room lookup, handshake, heartbeat, acknowledgments and event decoding |
| `chat_tray.py` | Windows tray icon and menu |
| `chat_ui.py` | Settings widgets and preview scene |

The decoder limits decompressed TikTok payloads to 2 MiB. It skips a malformed comment, caps displayed names at 64 characters and text at 500 characters. A broken outer packet triggers reconnection. Workers wait 20 seconds after a connected stream ends or 60 seconds after a failed initial connection.

YouTube handle discovery checks the public live page. A direct live video ID avoids that lookup. Replays are rejected.

# ChatOverlay

Follow public TikTok LIVE and YouTube chat without leaving your game. Messages appear on a transparent, click-through window and fade after a configurable delay. Choose Bahasa Indonesia or English in **F7**.

![ChatOverlay with fictional messages on its built-in preview scene](assets/preview.png)

**Windows x64 · Python 3.12 · Tkinter · Win32 · WebSockets · Protobuf**

## Start on Windows

Run the Windows installer and launch **ChatOverlay** from the Start menu. On first launch a short overlay guide and a Windows tray notification show the hotkeys. Windows notification settings may hide the balloon. Enter a TikTok username or YouTube handle, then click **Simpan / Save**.

- **F7 → Tes overlay / Test Overlay** shows four sample messages without a live account. Settings hide for four seconds, then return with your edits intact.
- **Connection status** appears beside the title in F7. The green connected message fades from the overlay after five seconds. Offline and connection errors show the retry delay.
- **F9** moves or resizes the overlay. **F8** exits. You can also use the tray icon near the clock.

## Run a demo from source

With Python 3.12 and Tcl/Tk installed, open PowerShell in the project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python chat_overlay.py --test
```

Press **F8** to exit. For live chat, repeat the last command without `--test`. Enter a public TikTok username or profile link, a YouTube handle or live video ID, or both. Click **Simpan** or **Save**. Leave a platform blank to disable it.

**Portable version** — If you have the Windows ZIP, extract the entire folder to a writable location and run `ChatOverlay.exe`. Keep `_internal` beside it. No Python installation is needed. The executable is unsigned.

| Control | Action |
| --- | --- |
| F7 | Change accounts, fonts, colors, labels, line count and fade time |
| F9 | Toggle move mode. Drag the panel or resize from its bottom-right corner |
| F8 | Close the overlay |
| Tray icon | Choose a preset position, panel size or font size |

Use windowed or borderless fullscreen mode. Exclusive fullscreen may hide the overlay. The app draws a separate topmost window without injecting code into games.

![Illustrated move and resize sequence using the built-in renderer](assets/demo.gif)

<details>
<summary>Settings screenshot</summary>

![English settings](assets/settings-en.png)

![Pengaturan Bahasa Indonesia](assets/settings.png)

</details>

## Language

Open **F7**, select **Bahasa Indonesia** or **English** at the top right and click **Simpan / Save**. The dialog previews the language immediately. Saving applies it to the tray, move controls and status messages without reconnecting when accounts stay the same. Viewer messages stay in their original language.

Existing settings default to Indonesian. You can also set `language = en` or `language = id` under `[chat]` in `chat_overlay.ini` while the app is closed.

## Engineering notes

The first implementation loaded models for events the overlay never displayed. The current TikTok connector decodes just the fields needed for comments and connection control. The UI keeps the latest 50 pending messages and skips redraws when nothing changes.

In a TikTok-only LIVE test on Windows x64, the build from this branch used a median **49.87 MiB** of resident memory with the 50 MiB working-set limit enabled. After a 10-second warm-up, all 60 one-second samples fell within the 40–50 MiB target. The highest sample was **49.98 MiB**. See [test conditions and measurements](docs/benchmarks.md) and [how the connector works](docs/architecture.md).

## Test and build

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python chat_overlay.py --check
.\.venv\Scripts\python -m PyInstaller ChatOverlay.spec
```

To build the per-user installer, run the following after PyInstaller with Inno Setup 6.3 or later on PATH.

```powershell
.\.venv\Scripts\python tools\installer_licenses.py
ISCC.exe tools\ChatOverlay.iss
```

The installer in `release/onboarding/` includes the runtime and license notices. It installs under the current user's LocalAppData and leaves personal settings intact on upgrade. Both the installer and app are unsigned unless built with a trusted code-signing certificate. For signed builds, sign the app first, then compile with `/DSignBuild` and an Inno Setup sign tool named `ChatOverlaySign`.

The portable output is `dist/ChatOverlay/`. Keep personal settings outside this directory because rebuilding replaces its contents. Tests use local fixtures and mocks. Tk tests require a Windows desktop session.

## Privacy and limitations

- No browser login is required. TikTok receives the username. Euler Stream receives the room ID and a browser identifier to start the connection. The connector uses service-issued cookies. Services can see the connecting IP.
- These integrations are unofficial and may break when platforms change. The initial WebSocket address is checked. Redirect destinations are not independently checked against that same domain list.
- Account names and display preferences are saved in `chat_overlay.ini` beside the script or executable. The file is created on first launch. The app keeps chat text in memory. To reset the shared window position, close the app and remove `%LOCALAPPDATA%\ChatOverlay\pos.txt`.
- ChatOverlay is independent of TikTok, YouTube and Euler Stream.

## License

[MIT](LICENSE) for original code. See [third-party notices](THIRD-PARTY-NOTICES.md).

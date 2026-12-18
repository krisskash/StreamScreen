# StreamScreen

Livestream vitals and Twitch chat on a Turing Smart Screen 3.5" (rev A, 480x320).

- Status, bitrate, FPS, dropped frames %, uptime and scene, read from OBS
- Chat stats (unique chatters, message count)
- Live chat with name colours, @mention highlight, first-time-chatter highlight,
  and sub / gift / raid / bits alerts

**No Twitch login, no API keys, no accounts.** Chat is read anonymously; everything
else comes from your local OBS. Viewer and follower counts are not shown because
Twitch only provides them through its authenticated API.

## Screenshots
Rendered with sample data (names and numbers are made up); the layout is exactly what the 480x320 screen shows.

| Live | Offline / waiting for OBS |
|------|---------------------------|
| ![Live](docs/screenshot-live.png) | ![Offline](docs/screenshot-offline.png) |

## Requirements
Windows, Python 3.12, a Turing 3.5" rev A screen, and OBS with WebSocket enabled
(Tools > WebSocket Server Settings, default port 4455).

## Run
1. `py -3.12 -m pip install -r requirements.txt`
2. `run-twitch-screen.bat`
3. Type your Twitch channel name (Enter reuses the last one; you can also pass it as an
   argument). If OBS has a WebSocket password you are asked for it; it is never saved.

Without OBS the screen still shows chat, with status OFFLINE.

## Build an exe
`build_exe.bat` -> `dist\TwitchStreamScreen.exe`. It contains no credentials.

Network use: `irc.chat.twitch.tv:6697` (TLS, anonymous) and OBS on `localhost:4455`. Nothing else.

Errors are logged to `twitch-screen-error.log`; the last channel is stored in
`streamscreen-channel.txt` next to the exe.

## Credits and license
StreamScreen is built on the work of **[turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python)**
by Matthieu Houdebine and contributors (see AUTHORS). The display protocol and the
screen's behaviour come from that project; thank you.

Licensed under GPL-3.0-or-later like the original; see LICENSE and COPYRIGHT.
Roboto Mono keeps its own license in `res/fonts/`.

Icon: *Monitor icon* by [Anu Rocks](https://freeicons.io/profile/730) on
[freeicons.io](https://freeicons.io/regular-life-icons/monitor-icon-17865), licensed under
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) (see `res/icons/monitor-icon-17865/`).

# StreamScreen

Livestream vitals and Twitch chat on a Turing Smart Screen 3.5" (rev A, 480x320).

- Status, bitrate, FPS, dropped frames %, uptime and scene, read from OBS
- Chat stats (unique chatters, message count)
- Live chat with name colours, @mention highlight, first-time-chatter highlight,
  and sub / gift / raid / bits alerts

**Works with no Twitch login and no accounts.** Chat is read anonymously and everything else
comes from your local OBS. Viewers and followers are optional: add your own free Twitch app keys
(see below) to show them; otherwise those rows show chat stats.

## Screenshots
Rendered with sample data (names and numbers are made up); the layout is exactly what the 480x320 screen shows.

| With Twitch keys (viewers, followers) | No keys (chat stats) | Offline / waiting for OBS |
|---|---|---|
| ![Viewers](docs/screenshot-viewers.png) | ![Live](docs/screenshot-live.png) | ![Offline](docs/screenshot-offline.png) |

## Requirements
Windows, a Turing 3.5" rev A screen, and OBS with WebSocket enabled
(OBS: Tools > WebSocket Server Settings, default port 4455). Python 3.12 only if you run from source.

## Quick start (exe)
1. Download `TwitchStreamScreen.exe` from the [Releases](../../releases) page and put it in its own folder.
2. Run it. The first start asks for your Twitch channel and, optionally, your own Twitch app keys
   (it prints how to get them), then saves your answers to `streamscreen.ini` next to the exe.
3. Later starts need no questions. Edit `streamscreen.ini` in Notepad to change anything, or run
   the exe with `--setup` to go through the questions again.

If OBS has a WebSocket password, the app asks for it the first time and saves it in the ini.
Without OBS the screen still shows chat, with status OFFLINE.

## Optional: viewers and followers
Twitch only gives viewer and follower counts to apps with developer keys. They are free and stay on
your computer, in `streamscreen.ini`:
1. Open https://dev.twitch.tv/console/apps and log in (Twitch requires two-factor authentication).
2. **Register Your Application**: any unique name, OAuth Redirect URL `http://localhost`,
   Category *Application Integration*, Client Type *Confidential*.
3. **Manage** your app, copy the **Client ID**, press **New Secret** and copy it.
4. Enter them at the first-run questions, or paste them into `streamscreen.ini`.

With keys you get viewers, followers, new-follower alerts and Twitch's exact stream start time.
Without them those rows show chat stats instead.

**Keep `streamscreen.ini` private.** It holds your secret in plain text (it is gitignored here).

## Verify the download
Release exes are built by GitHub Actions from the tagged source (`.github/workflows/release.yml`), not on a
personal computer. Each release lists the file's SHA-256 (`Get-FileHash TwitchStreamScreen.exe -Algorithm SHA256`)
and has a build attestation (`gh attestation verify TwitchStreamScreen.exe --repo krisskash/StreamScreen`).
Unsigned PyInstaller programs are sometimes flagged by antivirus heuristics; if that worries you, run from source.

## Run from source
1. `py -3.12 -m pip install -r requirements.txt`
2. `run-twitch-screen.bat` (or `py -3.12 twitch_stream_screen.py [channel] [--setup]`)

## Build the exe
`build_exe.bat` -> `dist\TwitchStreamScreen.exe`. The exe contains no credentials; everything personal
is in `streamscreen.ini`.

Network use: `irc.chat.twitch.tv:6697` (TLS, anonymous) and OBS on `localhost:4455`. With your own keys
it also calls `id.twitch.tv` and `api.twitch.tv`. Nothing else.

Errors are logged to `twitch-screen-error.log` next to the exe.

## Credits and license
StreamScreen is built on the work of **[turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python)**
by Matthieu Houdebine and contributors (see AUTHORS). The display protocol and the
screen's behaviour come from that project; thank you.

Licensed under GPL-3.0-or-later like the original; see LICENSE and COPYRIGHT.
Roboto Mono keeps its own license in `res/fonts/`.

Icon: *Monitor icon* by [Anu Rocks](https://freeicons.io/profile/730) on
[freeicons.io](https://freeicons.io/regular-life-icons/monitor-icon-17865), licensed under
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) (see `res/icons/monitor-icon-17865/`).

# StreamScreen {{TAG}}

Livestream vitals and Twitch chat on a Turing Smart Screen 3.5" (rev A, 480x320).

## What it shows
- Live status, bitrate, FPS, dropped frames %, uptime and current scene, read from OBS
- Live Twitch chat with name colours, @mention highlight and first-time-chatter highlight
- Sub, gift, raid and bits alerts
- Optional: viewers, followers and new-follower alerts, using your own free Twitch app keys
  (without keys, those rows show chat stats instead)

## Quick start
1. Download `TwitchStreamScreen.exe` below and put it in its own folder.
2. In OBS, enable the WebSocket server: Tools > WebSocket Server Settings (default port 4455).
3. Plug in the screen and run the exe. The first start asks for your Twitch channel and, if you
   want viewers and followers, your Twitch app keys. It prints how to get them.
4. Your answers are saved in `streamscreen.ini` next to the exe. Edit it in Notepad to change
   anything, or run the exe with `--setup` to redo the questions.

## Verify this download
- This exe was built by GitHub Actions from the tagged source in this repository (no local build).
- SHA-256: `{{SHA256}}`
- Check yours with: `Get-FileHash TwitchStreamScreen.exe -Algorithm SHA256`
- Build attestation: `gh attestation verify TwitchStreamScreen.exe --repo krisskash/StreamScreen`
- Unsigned PyInstaller programs are sometimes flagged by antivirus heuristics (false positives).
  If you prefer, run from source: see the README.

## Privacy and security
- No Twitch login and no account is needed. Chat is read anonymously.
- The exe contains no credentials. Your keys and OBS password are stored only in
  `streamscreen.ini` on your computer, in plain text, so keep that file private.
- It connects only to Twitch chat (`irc.chat.twitch.tv`), OBS on `localhost`, and, if you add
  keys, `id.twitch.tv` and `api.twitch.tv`.

## Requirements
Windows, a Turing 3.5" rev A screen, OBS with WebSocket enabled.

## Credits
Built on [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python)
by Matthieu Houdebine and contributors. Licensed under GPL-3.0-or-later; the source for this
release is in this repository.
Icon: *Monitor icon* by [Anu Rocks](https://freeicons.io/profile/730) on
[freeicons.io](https://freeicons.io/regular-life-icons/monitor-icon-17865), licensed under
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
Font: Roboto Mono, with its license in `res/fonts/`.

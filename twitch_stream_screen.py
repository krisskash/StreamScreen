#!/usr/bin/env python3
"""
Twitch Stream Status Screen for Turing Smart Screen 3.5"
=========================================================
MOSS-inspired minimal black layout with:
  - Live status, bitrate, FPS, dropped frames, uptime and scene from OBS
  - Chat stats: unique chatters and message count this session
  - Bitrate / dropped frames turn yellow or red when the stream struggles
  - Live chat with Twitch name colours, @mention highlight, and
    sub / gift / raid / bits alerts in yellow

SETUP
-----
1. Only needs this file + res/fonts/roboto-mono.
2. py -3.12 -m pip install -r requirements.txt
3. py -3.12 twitch_stream_screen2_1.py   (or run-twitch-screen.bat)
   You type your Twitch channel name; nothing else to set up. No Twitch login,
   no API keys: chat is read anonymously and everything else comes from OBS.

SCREEN LAYOUT  480 x 320  (REVERSE_LANDSCAPE)
----------------------------------------------
 ┌─────────┬──────────────────────────────────────────────┐
 │STATUS   │ username:                                    │
 │[ONLINE] │ message text, wrapped by pixel width         │
 │Chatters │ [SUB] someone subscribed!                    │
 │Messages │ ...newest at the top...                      │
 │Bitrate  │                                              │
 │FPS      │                                              │
 │Dropped  │                                              │
 │Uptime   │                                              │
 │Scene    │                                              │
 └─────────┴──────────────────────────────────────────────┘
"""

import time, sys, os, threading, socket, re
import getpass
import atexit
import signal
import ctypes
from contextlib import contextmanager, redirect_stderr
from collections import deque
from datetime import datetime, timezone
import traceback


SHUTDOWN_EVENT = threading.Event()
WAKE_EVENT = threading.Event()      # wakes the display loop (new chat / shutdown)
APP_STATE = {
    "lcd": None,
    "cleaned": False,
}
_CONSOLE_HANDLER_REF = None
CONSOLE_TITLE = "Twitch Stream Screen"
VERBOSE_CONSOLE_LOGS = False


def _get_log_path():
    try:
        if getattr(sys, "frozen", False):
            base = os.path.dirname(sys.executable)
        else:
            base = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base = os.getcwd()
    return os.path.join(base, "twitch-screen-error.log")


def _log(msg):
    try:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(_get_log_path(), "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass


def _pause_before_exit(seconds_if_no_input=20):
    try:
        input("\nPress Enter to exit...")
    except Exception:
        time.sleep(seconds_if_no_input)


def _console_info(message):
    if VERBOSE_CONSOLE_LOGS:
        print(message)


def _set_console_color_blue():
    """Sets console text color to bright blue on Windows."""
    if os.name != "nt":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        STD_OUTPUT_HANDLE = -11
        handle = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
        BRIGHT_BLUE = 0x09  # Blue foreground
        kernel32.SetConsoleTextAttribute(handle, BRIGHT_BLUE)
    except Exception:
        pass


def _setup_console_ui():
    if os.name != "nt":
        return

    try:
        ctypes.windll.kernel32.SetConsoleTitleW(CONSOLE_TITLE)
    except Exception:
        pass

    try:
        if os.path.exists(APP_ICON):
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            hwnd = kernel32.GetConsoleWindow()
            if hwnd:
                IMAGE_ICON = 1
                LR_LOADFROMFILE = 0x00000010
                WM_SETICON = 0x0080
                ICON_SMALL = 0
                ICON_BIG = 1
                hicon = user32.LoadImageW(None, APP_ICON, IMAGE_ICON, 0, 0, LR_LOADFROMFILE)
                if hicon:
                    user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon)
                    user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon)
    except Exception:
        pass

    try:
        os.system("cls")
    except Exception:
        pass

    _set_console_color_blue()

    # ASCII art banner
    ascii_art = """
███████╗████████╗██████╗ ███████╗ █████╗ ███╗   ███╗
██╔════╝╚══██╔══╝██╔══██╗██╔════╝██╔══██╗████╗ ████║
███████╗   ██║   ██████╔╝█████╗  ███████║██╔████╔██║
╚════██║   ██║   ██╔══██╗██╔══╝  ██╔══██║██║╚██╔╝██║
███████║   ██║   ██║  ██║███████╗██║  ██║██║ ╚═╝ ██║
╚══════╝   ╚═╝   ╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝

███████╗ ██████╗██████╗ ███████╗███████╗███╗   ██╗
██╔════╝██╔════╝██╔══██╗██╔════╝██╔════╝████╗  ██║
███████╗██║     ██████╔╝█████╗  █████╗  ██╔██╗ ██║
╚════██║██║     ██╔══██╗██╔══╝  ██╔══╝  ██║╚██╗██║
███████║╚██████╗██║  ██║███████╗███████╗██║ ╚████║
╚══════╝ ╚═════╝╚═╝  ╚═╝╚══════╝╚══════╝╚═╝  ╚═══╝
"""
    try:   # the banner uses box-drawing characters: make sure the console can show them
        if os.name == "nt":
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(ascii_art)
    print("Close window or press Ctrl+C for graceful shutdown.")
    print()


@contextmanager
def _mute_dependency_stderr():
    old_stderr = sys.stderr
    try:
        with open(os.devnull, "w") as devnull:
            with redirect_stderr(devnull):
                yield
    finally:
        sys.stderr = old_stderr


def request_shutdown(reason="unknown"):
    SHUTDOWN_EVENT.set()
    WAKE_EVENT.set()


def cleanup_display():
    if APP_STATE.get("cleanup_started"):
        return
    APP_STATE["cleanup_started"] = True  # guard against re-entry

    lcd = APP_STATE.get("lcd")
    if not lcd:
        APP_STATE["cleaned"] = True
        return

    try:
        from PIL import Image
        blank = Image.new("RGB", (480, 320), BLACK)
        lcd.show(blank, 0, 0)
        lcd.brightness(0)
    except Exception as e:
        _log(f"cleanup display error: {e}")

    try:
        lcd.close()
    except Exception as e:
        _log(f"cleanup close error: {e}")

    APP_STATE["cleaned"] = True  # signal AFTER all serial commands done


def _install_shutdown_handlers():
    def _signal_handler(signum, _frame):
        request_shutdown(f"signal:{signum}")

    try:
        signal.signal(signal.SIGINT, _signal_handler)
    except Exception:
        pass
    try:
        signal.signal(signal.SIGTERM, _signal_handler)
    except Exception:
        pass

    if os.name == "nt":
        global _CONSOLE_HANDLER_REF
        CTRL_CLOSE_EVENT = 2
        CTRL_LOGOFF_EVENT = 5
        CTRL_SHUTDOWN_EVENT = 6

        HANDLER = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_uint)

        @HANDLER
        def _console_handler(ctrl_type):
            if ctrl_type in (CTRL_CLOSE_EVENT, CTRL_LOGOFF_EVENT, CTRL_SHUTDOWN_EVENT):
                request_shutdown(f"console_event:{ctrl_type}")
                # Wait up to 10 seconds for cleanup to complete
                try:
                    for _ in range(100):
                        if APP_STATE.get("cleaned"):
                            break
                        time.sleep(0.1)
                except Exception:
                    pass
                return True
            return False

        _CONSOLE_HANDLER_REF = _console_handler
        try:
            ctypes.windll.kernel32.SetConsoleCtrlHandler(_CONSOLE_HANDLER_REF, True)
        except Exception as e:
            _log(f"SetConsoleCtrlHandler failed: {e}")


# ---------------------------------------------------------------------------
# CONFIG  - nothing to set up. The channel name is typed at start-up; the OBS
# WebSocket password (only if you set one) is asked for when OBS requires it,
# or read from the OBS_PASSWORD environment variable. Nothing is stored except
# the last channel name (streamscreen-channel.txt next to the exe).
# ---------------------------------------------------------------------------
OBS_PASSWORD         = os.environ.get("OBS_PASSWORD", "")
OBS_HOST             = "localhost"
OBS_PORT             = 4455
TARGET_BITRATE_KBPS  = 0     # 0 = auto (highest bitrate seen this stream)
COM_PORT             = "AUTO"
BRIGHTNESS           = 60    # 0-100


def _app_dir():
    try:
        if getattr(sys, "frozen", False):
            return os.path.dirname(sys.executable)
        return os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return os.getcwd()


def _clean_channel(text):
    return re.sub(r"[^a-z0-9_]", "", text.strip().lstrip("#").lower())


def _resolve_channel():
    """Channel from the command line, else typed (Enter reuses the last one)."""
    path = os.path.join(_app_dir(), "streamscreen-channel.txt")
    if len(sys.argv) > 1 and _clean_channel(sys.argv[1]):
        return _clean_channel(sys.argv[1])
    last = ""
    try:
        with open(path, encoding="utf-8") as f:
            last = _clean_channel(f.read())
    except OSError:
        pass
    prompt = f"Twitch channel to watch [{last}]: " if last else "Twitch channel to watch: "
    while True:
        try:
            ch = _clean_channel(input(prompt)) or last
        except EOFError:
            print("ERROR: no channel given")
            _pause_before_exit()
            sys.exit(1)
        if ch:
            break
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(ch + "\n")
    except OSError:
        pass
    return ch


# Colours
BLACK     = (0,   0,   0)
WHITE     = (255, 255, 255)
GRAY      = (120, 120, 120)
GRAY_DIM  = (30,  30,  30)
GRAY_LT   = (150, 150, 150)
RIGHT_BG  = (18,  18,  18)   # right panel background
GREEN     = (50,  220,  80)
RED       = (220,  50,  50)
YELLOW    = (220, 200,  50)
ORANGE    = (255, 150,  40)  # messages that mention you
MENTION_BG = (60,  40,  10)
FIRST_BG  = (10,  50,  60)   # first message ever in your chat

# Screen (landscape)
W, H = 480, 320


def _runtime_base_dir():
    try:
        if getattr(sys, "frozen", False):
            if hasattr(sys, "_MEIPASS"):
                return sys._MEIPASS
            return os.path.dirname(sys.executable)
        return os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return os.getcwd()


APP_BASE_DIR = _runtime_base_dir()


def _res_path(*parts):
    return os.path.join(APP_BASE_DIR, *parts)

# Fonts
FONT_MONO     = _res_path("res", "fonts", "roboto-mono", "RobotoMono-Bold.ttf")
FONT_MONO_REG = _res_path("res", "fonts", "roboto-mono", "RobotoMono-Regular.ttf")
APP_ICON      = _res_path("res", "icons", "monitor-icon-17865", "icon.ico")

# Chat
CHAT_BACKLOG   = 20   # number of chat messages kept in memory

# Layout
LEFT_W         = 90             # width of left (stats) panel
CHAT_X         = LEFT_W + 3     # right panel starts here
LEFT_LABEL_Y   = 6
LEFT_CONTENT_Y = 22
CHAT_CONTENT_Y = 8
STAT_STEP      = 34             # vertical distance between stats
FONT_SIZE_L    = 11             # "STATUS" label
FONT_SIZE_LBL  = 12             # stat labels
FONT_SIZE_VAL  = 15             # stat values
FONT_SIZE_C    = 13             # chat
CHAT_LINE_H    = 19


# ============================================================================
#  Text helpers
# ============================================================================
_FONT_CACHE = {}


def _font(path, size):
    key = (path, size)
    f = _FONT_CACHE.get(key)
    if f is None:
        from PIL import ImageFont
        f = ImageFont.truetype(path, size)
        _FONT_CACHE[key] = f
    return f


_GLYPHS = None


def _supported_chars():
    """Code points RobotoMono can draw: Latin, Greek, Cyrillic, punctuation."""
    global _GLYPHS
    if _GLYPHS is None:
        ranges = [(0x20, 0x7E), (0xA0, 0x17F), (0x384, 0x3CE),
                  (0x400, 0x513), (0x2013, 0x2026)]
        _GLYPHS = {c for a, b in ranges for c in range(a, b + 1)}
    return _GLYPHS


def clean_text(text):
    """Drop characters the font can't draw (emoji etc.) and squeeze spaces."""
    ok = _supported_chars()
    out = "".join(ch if ord(ch) in ok else " " for ch in text)
    return re.sub(r"\s+", " ", out).strip()


def _fit(text, path, size, max_w):
    """Cut text so it fits in max_w pixels."""
    f = _font(path, size)
    if f.getlength(text) <= max_w:
        return text
    while text and f.getlength(text + "~") > max_w:
        text = text[:-1]
    return text + "~"


def _wrap(text, path, size, max_w):
    """Word-wrap by real pixel width; long words are broken."""
    f = _font(path, size)
    lines, cur = [], ""
    for word in text.split(" "):
        cand = word if not cur else cur + " " + word
        if f.getlength(cand) <= max_w:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = ""
        while f.getlength(word) > max_w:      # break very long words
            cut = len(word)
            while cut > 1 and f.getlength(word[:cut]) > max_w:
                cut -= 1
            lines.append(word[:cut])
            word = word[cut:]
        cur = word
    if cur:
        lines.append(cur)
    return lines or ["-"]


def _rel_lum(c):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = c
    return 0.2126 * ch(r) + 0.0722 * ch(b) + 0.7152 * ch(g)


def _readable(color, min_contrast=3.0):
    """Keep the user's Twitch colour as-is unless it's too dark to read on the
    chat background; then raise only its lightness (same hue), so red stays red."""
    import colorsys
    bg = _rel_lum(RIGHT_BG)

    def contrast(c):
        return (_rel_lum(c) + 0.05) / (bg + 0.05)

    if contrast(color) >= min_contrast:
        return color
    h, l, s = colorsys.rgb_to_hls(*(v / 255.0 for v in color))
    c = color
    while l < 1.0 and contrast(c) < min_contrast:
        l = min(1.0, l + 0.02)
        c = tuple(int(round(v * 255)) for v in colorsys.hls_to_rgb(h, l, s))
    return c


def _hex_color(s, default=GREEN):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", s or "")
    if not m:
        return default
    v = m.group(1)
    return _readable((int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)))


# ============================================================================
#  Chat listener  (anonymous IRC over TLS, with tags for names/colours/alerts)
# ============================================================================
def _unescape_tag(v):
    return (v.replace("\\s", " ").replace("\\:", ";").replace("\\\\", "\\")
             .replace("\\r", "").replace("\\n", ""))


def _mark_emotes(msg, emotes_tag):
    """Wrap Twitch emotes in colons (PogChamp -> :PogChamp:) using the
    positions Twitch sends in the 'emotes' tag, e.g. '25:0-4,12-16/1902:6-10'."""
    spans = []
    for part in (emotes_tag or "").split("/"):
        _, _, positions = part.partition(":")
        for pos in positions.split(","):
            a, _, b = pos.partition("-")
            if a.isdigit() and b.isdigit():
                spans.append((int(a), int(b)))
    for a, b in sorted(spans, reverse=True):   # from the end so positions stay valid
        if 0 <= a <= b < len(msg):
            msg = msg[:a] + ":" + msg[a:b + 1] + ":" + msg[b + 1:]
    return msg


def parse_irc_line(line, channel):
    """Turn one IRC line into a chat entry dict, 'RECONNECT', or None."""
    tags = {}
    if line.startswith("@"):
        raw_tags, _, line = line[1:].partition(" ")
        for kv in raw_tags.split(";"):
            k, _, v = kv.partition("=")
            tags[k] = _unescape_tag(v)

    if line.startswith(":tmi.twitch.tv RECONNECT") or line == "RECONNECT":
        return "RECONNECT"

    m = re.match(r":(\w+)!\S+ PRIVMSG #\S+ :(.*)", line)
    if m:
        login, msg = m.group(1), m.group(2)
        action = msg.startswith("\x01ACTION ") and msg.endswith("\x01")
        if action:
            msg = msg[8:-1]
        msg = clean_text(_mark_emotes(msg, tags.get("emotes")))
        display = tags.get("display-name", "").strip()
        # Use the display name unless the font can't draw it (e.g. CJK names)
        name = display if display and clean_text(display) == display else login
        bits = tags.get("bits")
        if bits:
            return {"kind": "alert", "label": "BITS",
                    "text": f"{name} cheered {bits} bits" + (f": {msg}" if msg else "")}
        if not msg:
            return None
        low = msg.lower()
        mention = bool(channel) and (f"@{channel}" in low or
                                     re.search(rf"\b{re.escape(channel)}\b", low) is not None)
        return {"kind": "chat", "user": name, "color": _hex_color(tags.get("color")),
                "text": msg, "action": action, "mention": mention,
                "first": tags.get("first-msg") == "1"}

    m = re.match(r":tmi\.twitch\.tv USERNOTICE #\S+(?: :(.*))?", line)
    if m:
        msg_id = tags.get("msg-id", "")
        label = {"sub": "SUB", "resub": "SUB", "subgift": "GIFT",
                 "submysterygift": "GIFT", "giftpaidupgrade": "SUB",
                 "primepaidupgrade": "SUB", "raid": "RAID"}.get(msg_id)
        if not label:
            return None
        text = clean_text(tags.get("system-msg", "")) or msg_id
        extra = clean_text(m.group(1) or "")
        if extra:
            text += f" - {extra}"
        return {"kind": "alert", "label": label, "text": text}
    return None


class ChatListener(threading.Thread):
    def __init__(self, channel):
        super().__init__(daemon=True)
        self.channel  = channel.lower()
        self._msgs    = deque(maxlen=CHAT_BACKLOG)
        self._lock    = threading.Lock()
        self.version  = 0          # bumps on every new entry
        self._chatters = set()     # unique chatters this session
        self.messages = 0

    def get(self):
        with self._lock:
            return list(self._msgs)

    def stats(self):
        with self._lock:
            return len(self._chatters), self.messages

    def add(self, entry):
        with self._lock:
            self._msgs.append(entry)
            self.version += 1
            if entry.get("kind") != "alert" and entry.get("user"):
                self._chatters.add(str(entry["user"]).lower())
                self.messages += 1
        WAKE_EVENT.set()

    def run(self):
        while not SHUTDOWN_EVENT.is_set():
            try:
                self._listen()
            except Exception as e:
                _console_info(f"[chat] Dropped ({e}), retrying in 5s...")
                _log(f"chat dropped: {type(e).__name__}: {e}")
            SHUTDOWN_EVENT.wait(5)

    def _listen(self):
        import ssl
        raw = socket.create_connection(("irc.chat.twitch.tv", 6697), timeout=15)
        s = ssl.create_default_context().wrap_socket(raw, server_hostname="irc.chat.twitch.tv")
        try:
            s.settimeout(360)   # Twitch PINGs about every 5 min
            s.sendall(b"CAP REQ :twitch.tv/tags twitch.tv/commands\r\n")
            s.sendall(b"NICK justinfan12345\r\n")
            s.sendall(f"JOIN #{self.channel}\r\n".encode())
            _console_info(f"[chat] Joined #{self.channel}")
            buf = ""
            while not SHUTDOWN_EVENT.is_set():
                data = s.recv(4096)
                if not data:                      # server closed the connection
                    raise ConnectionError("connection closed by Twitch")
                buf += data.decode("utf-8", errors="ignore")
                while "\r\n" in buf:
                    line, buf = buf.split("\r\n", 1)
                    if line.startswith("PING"):
                        s.sendall(b"PONG :tmi.twitch.tv\r\n")
                        continue
                    entry = parse_irc_line(line, self.channel)
                    if entry == "RECONNECT":
                        raise ConnectionError("Twitch asked to reconnect")
                    if entry:
                        self.add(entry)
        finally:
            try:
                s.close()
            except Exception:
                pass


# ============================================================================
#  OBS
# ============================================================================
class OBSMonitor:
    def __init__(self, host, port, password):
        self._cfg  = (host, port, password)
        self._cli  = None
        self.ok    = False
        self.needs_password = False
        self._last_reconnect_attempt = 0
        self._reset_stream()

    def _reset_stream(self):
        self._prev_bytes = None     # bytes at previous poll
        self._prev_t = None         # wall-clock time of previous poll
        self._last_kbps = 0
        self._peak_kbps = 0
        self._live_since = None     # when this app first saw OBS streaming

    def connect(self):
        try:
            import obsws_python as obs
            # Only pass password kwarg if one is actually set: an empty string
            # still triggers auth and causes an SDK error
            kwargs = dict(host=self._cfg[0], port=self._cfg[1], timeout=3)
            if self._cfg[2]:
                kwargs["password"] = self._cfg[2]
            with _mute_dependency_stderr():
                self._cli = obs.ReqClient(**kwargs)
            self.ok = True
            print("[obs] Connected")
        except Exception as e:
            self.ok = False
            msg = str(e).lower()
            self.needs_password = ("auth" in msg or "password" in msg)
            _console_info(f"[obs] Could not connect: {e}  (will show '--')")

    def set_password(self, password):
        self._cfg = (self._cfg[0], self._cfg[1], password)

    def _try_reconnect(self):
        """Attempt to reconnect to OBS every 10 seconds"""
        now = time.time()
        if now - self._last_reconnect_attempt > 10:
            self._last_reconnect_attempt = now
            self.connect()

    def stats(self):
        out = {"connected": False, "streaming": False, "reconnecting": False,
               "bitrate": 0, "bitrate_ref": 0, "fps": 0.0,
               "dropped": 0, "total_frames": 0, "scene": "--", "live_since": None}
        if not self.ok:
            self._try_reconnect()
            return out

        try:
            with _mute_dependency_stderr():
                st = self._cli.get_stream_status()
            out["connected"] = True
            out["streaming"] = bool(st.output_active)
            out["reconnecting"] = bool(getattr(st, "output_reconnecting", False))

            if out["streaming"]:
                if self._live_since is None:
                    self._live_since = datetime.now(timezone.utc)
                out["live_since"] = self._live_since
                # Bitrate = bytes sent since the previous poll / real seconds since
                # then - the same way OBS's status bar works. (OBS's own
                # "output duration" counts frames of every video track, so with
                # Enhanced Broadcasting it runs ~3x fast and the rate read ~1/3.)
                bytes_sent = getattr(st, "output_bytes", 0) or 0
                t = time.monotonic()
                if self._prev_bytes is not None and bytes_sent >= self._prev_bytes:
                    dt = t - self._prev_t
                    if dt >= 0.5:
                        self._last_kbps = int(((bytes_sent - self._prev_bytes) * 8 / dt) / 1000)
                        self._peak_kbps = max(self._peak_kbps, self._last_kbps)
                self._prev_bytes, self._prev_t = bytes_sent, t
                out["bitrate"] = self._last_kbps
                out["bitrate_ref"] = TARGET_BITRATE_KBPS or self._peak_kbps
                # Dropped (network) frames since the stream started, same as OBS shows
                out["dropped"] = getattr(st, "output_skipped_frames", 0) or 0
                out["total_frames"] = getattr(st, "output_total_frames", 0) or 0
            else:
                self._reset_stream()
        except Exception:
            self.ok = False
            self._try_reconnect()
            return out

        try:
            with _mute_dependency_stderr():
                out["fps"] = float(self._cli.get_stats().active_fps or 0)
                out["scene"] = self._cli.get_current_program_scene().current_program_scene_name
        except Exception:
            self.ok = False
            self._try_reconnect()

        return out


def _uptime(started_at):
    if not started_at:
        return "--"
    try:
        s = started_at if not isinstance(started_at, str) else \
            datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        if s.tzinfo is None:
            s = s.replace(tzinfo=timezone.utc)
        sec   = max(0, int((datetime.now(timezone.utc) - s).total_seconds()))
        h, r  = divmod(sec, 3600)
        return f"{h}h{r//60:02d}m"
    except Exception:
        return "--"


def _fc(n):
    if n >= 1_000_000: return f"{n/1e6:.1f}M"
    if n >= 1_000:     return f"{n/1e3:.1f}K"
    return str(n)


# ============================================================================
#  Renderer - the whole screen is drawn as one image, then only the changed
#  parts are sent to the display (no flicker, no leftover characters).
# ============================================================================
def create_background():
    from PIL import Image, ImageDraw
    img  = Image.new("RGB", (W, H), BLACK)
    draw = ImageDraw.Draw(img)
    draw.rectangle([LEFT_W + 1, 1, W - 2, H - 2], fill=RIGHT_BG, outline=GRAY, width=1)
    draw.rectangle([0, 0, W - 1, H - 1], outline=GRAY_DIM, width=1)
    draw.rectangle([LEFT_W, 0, LEFT_W + 1, H], fill=GRAY, width=1)
    return img


def _chat_rows(entries, max_w, max_rows=99):
    """(kind, text, colour, background) rows, newest message at the top.
    Stops once the panel is full, so old messages aren't wrapped for nothing."""
    rows = []
    for e in reversed(entries):
        if len(rows) >= max_rows:
            break
        if e["kind"] == "alert":
            for line in _wrap(f"[{e['label']}] {e['text']}", FONT_MONO, FONT_SIZE_C, max_w):
                rows.append(("alert", line, YELLOW, None))
            continue
        bg = MENTION_BG if e.get("mention") else FIRST_BG if e.get("first") else None
        txt_col = ORANGE if e.get("mention") else WHITE
        if e.get("action"):        # /me message: whole line in the user's colour
            rows.append(("user", _fit(f"* {e['user']}", FONT_MONO, FONT_SIZE_C, max_w), e["color"], bg))
            for line in _wrap(e["text"], FONT_MONO_REG, FONT_SIZE_C, max_w):
                rows.append(("msg", line, e["color"], bg))
            continue
        rows.append(("user", _fit(f"{e['user']}:", FONT_MONO, FONT_SIZE_C, max_w), e["color"], bg))
        for line in _wrap(e["text"], FONT_MONO_REG, FONT_SIZE_C, max_w):
            rows.append(("msg", line, txt_col, bg))
    return rows


def compose_frame(bg, tw, obs, chat, shift=(0, 0)):
    from PIL import ImageDraw
    img = bg.copy()
    d = ImageDraw.Draw(img)
    dx, dy = shift
    val_w = LEFT_W - 6 - 4 - dx

    def text(x, y, s, col, size, path=FONT_MONO):
        d.text((x + dx, y + dy), s, font=_font(path, size), fill=col)

    is_live = bool(obs.get("connected") and obs.get("streaming"))

    # ── Left panel ────────────────────────────────────────────────────────
    text(6, LEFT_LABEL_Y, "STATUS", GRAY_LT, FONT_SIZE_L)
    if is_live and obs.get("reconnecting"):
        status, scol = "[RECONN]", YELLOW
    elif is_live:
        status, scol = "[ONLINE]", GREEN
    else:
        status, scol = "[OFFLINE]", RED
    # status may run up to 1 px before the divider ("[OFFLINE]" is 81 px)
    text(6, LEFT_CONTENT_Y, _fit(status, FONT_MONO, FONT_SIZE_VAL, LEFT_W - 7 - dx), scol, FONT_SIZE_VAL)

    # Bitrate colour: yellow below 75 % of target, red below 50 %
    br, ref = obs.get("bitrate", 0), obs.get("bitrate_ref", 0)
    br_col = WHITE
    if is_live and br and ref:
        br_col = RED if br < ref * 0.5 else YELLOW if br < ref * 0.75 else WHITE
    if is_live and obs.get("reconnecting"):
        br_col = RED

    # Dropped frames %, same number OBS shows; yellow from 1 %, red from 5 %
    total, dropped = obs.get("total_frames", 0), obs.get("dropped", 0)
    if is_live and total:
        pct = dropped * 100.0 / total
        drop_txt = f"{pct:.1f}%"
        drop_col = RED if pct >= 5 else YELLOW if pct >= 1 else WHITE
    else:
        drop_txt, drop_col = "--", WHITE

    fps = obs.get("fps", 0)
    stats = [
        ("Chatters",  _fc(tw.get("chatters", 0)), WHITE),
        ("Messages",  _fc(tw.get("messages", 0)), WHITE),
        ("Bitrate",   f"{br/1000:.1f}Mbs" if is_live and br else "--", br_col),
        ("FPS",       f"{fps:.0f}" if obs.get("connected") and fps else "--", WHITE),
        ("Dropped",   drop_txt, drop_col),
        # Counted from when this app first saw OBS streaming.
        ("Uptime",    _uptime(obs.get("live_since")) if is_live else "--", WHITE),
        ("Scene",     obs.get("scene") or "--", WHITE),
    ]
    y = LEFT_CONTENT_Y + 22
    for label, value, col in stats:
        text(6, y, label, GRAY, FONT_SIZE_LBL)
        text(6, y + 13, _fit(str(value), FONT_MONO, FONT_SIZE_VAL, val_w), col, FONT_SIZE_VAL)
        y += STAT_STEP

    # ── Right panel: chat ─────────────────────────────────────────────────
    cx = CHAT_X + 2
    max_w = W - cx - 3 - dx   # text may run to 1 px before the panel border
    y_end = H - 6
    y = CHAT_CONTENT_Y
    max_rows = (y_end - CHAT_CONTENT_Y) // CHAT_LINE_H
    for kind, line, col, row_bg in _chat_rows(chat, max_w, max_rows):
        if y + CHAT_LINE_H > y_end:
            break
        if row_bg:
            d.rectangle([CHAT_X, y + dy - 1, W - 3, y + dy + CHAT_LINE_H - 2], fill=row_bg)
        path = FONT_MONO_REG if kind == "msg" else FONT_MONO
        text(cx, y, line, col, FONT_SIZE_C, path)
        y += CHAT_LINE_H

    return img, is_live


class FramePusher:
    """Sends only the changed rectangle of each panel to the display."""
    REGIONS = ((0, 0, LEFT_W, H), (LEFT_W, 0, W, H))

    def __init__(self, lcd):
        self.lcd = lcd
        self.prev = None

    def push(self, img):
        from PIL import ImageChops
        if self.prev is None:
            self.lcd.show(img, 0, 0)
            self.prev = img
            return
        for (x0, y0, x1, y1) in self.REGIONS:
            box = (x0, y0, x1, y1)
            bbox = ImageChops.difference(self.prev.crop(box), img.crop(box)).getbbox()
            if not bbox:
                continue
            l, t, r, b = x0 + bbox[0], y0 + bbox[1], x0 + bbox[2], y0 + bbox[3]
            self.lcd.show(img.crop((l, t, r, b)), l, t)
        self.prev = img


# ============================================================================
#  Built-in driver for the Turing Smart Screen 3.5" (rev A), landscape.
#  Same serial protocol as library/lcd/lcd_comm_rev_a.py, without numpy,
#  the update queue, or debug logging.
# ============================================================================
_LUT_R  = [v & 0xF8 for v in range(256)]
_LUT_G1 = [v >> 5 for v in range(256)]
_LUT_G2 = [(v << 3) & 0xE0 for v in range(256)]
_LUT_B  = [v >> 3 for v in range(256)]


def _rgb565_le(img):
    """RGB image -> RGB565 little-endian bytes, done inside Pillow (C)."""
    from PIL import Image, ImageChops
    r, g, b = img.convert("RGB").split()
    hi = ImageChops.add(r.point(_LUT_R), g.point(_LUT_G1))
    lo = ImageChops.add(g.point(_LUT_G2), b.point(_LUT_B))
    return Image.merge("LA", (lo, hi)).tobytes()


class TuringScreen:
    RESET, SET_BRIGHTNESS, SET_ORIENTATION, DISPLAY_BITMAP, HELLO = 101, 110, 121, 197, 69
    REVERSE_LANDSCAPE = 3

    def __init__(self, port="AUTO"):
        import serial
        self._serial = serial
        self.port = self._find() if port == "AUTO" else port
        if not self.port:
            raise RuntimeError("Turing screen not found on any COM port")
        self.ser = None
        self._open()

    @staticmethod
    def _find():
        from serial.tools.list_ports import comports
        for p in comports():
            if p.serial_number == "USB35INCHIPSV2" or (p.vid == 0x1A86 and p.pid == 0x5722):
                return p.device
        return None

    def _open(self):
        self.ser = self._serial.Serial(self.port, 230400, timeout=1, rtscts=True)

    def close(self):
        try:
            if self.ser:
                self.ser.close()
        except Exception:
            pass

    def _write(self, data):
        try:
            self.ser.write(data)
        except self._serial.SerialException:
            # reopen once and retry (USB hiccup)
            self.close()
            time.sleep(1)
            self._open()
            self.ser.write(data)

    def _cmd(self, cmd, x=0, y=0, ex=0, ey=0):
        self._write(bytes([x >> 2, ((x & 3) << 6) + (y >> 4), ((y & 15) << 4) + (ex >> 6),
                           ((ex & 63) << 2) + (ey >> 8), ey & 255, cmd]))

    def start(self, brightness):
        # Reset (the screen re-enumerates, so wait and reopen)
        self._cmd(self.RESET)
        self.close()
        time.sleep(5)
        self._open()
        # HELLO: the official 3.5" doesn't answer; read and discard
        self._write(bytes([self.HELLO] * 6))
        self.ser.read(6)
        self.ser.reset_input_buffer()
        self.brightness(brightness)
        # Orientation: reverse landscape, 480 x 320
        buf = bytearray(16)
        buf[5] = self.SET_ORIENTATION
        buf[6] = self.REVERSE_LANDSCAPE + 100
        buf[7], buf[8] = W >> 8, W & 255
        buf[9], buf[10] = H >> 8, H & 255
        self._write(bytes(buf))

    def brightness(self, level):
        level = min(100, max(0, int(level)))
        self._cmd(self.SET_BRIGHTNESS, int(255 - level / 100 * 255))

    def show(self, img, x=0, y=0):
        w, h = img.size
        w, h = min(w, W - x), min(h, H - y)
        if w <= 0 or h <= 0:
            return
        if (w, h) != img.size:
            img = img.crop((0, 0, w, h))
        data = _rgb565_le(img)
        self._cmd(self.DISPLAY_BITMAP, x, y, x + w - 1, y + h - 1)
        step = W * 8
        for i in range(0, len(data), step):
            self._write(data[i:i + step])


# ============================================================================
#  Main
# ============================================================================
def main():
    _setup_console_ui()
    _install_shutdown_handlers()
    atexit.register(cleanup_display)

    bg = create_background()

    obs = OBSMonitor(OBS_HOST, OBS_PORT, OBS_PASSWORD)
    obs.connect()
    if not obs.ok and obs.needs_password:
        try:
            obs.set_password(getpass.getpass("OBS WebSocket password (Enter to skip): "))
            obs.connect()
        except (EOFError, KeyboardInterrupt):
            pass

    channel = _resolve_channel()
    print(f"Watching #{channel}")

    chat = ChatListener(channel)
    chat.start()

    try:
        lcd = TuringScreen(COM_PORT)
        lcd.start(BRIGHTNESS)
        APP_STATE["lcd"] = lcd
    except Exception as e:
        print(f"\nERROR: Failed to initialize LCD display: {e}")
        _log(f"ERROR: Failed to initialize LCD display: {e}\n{traceback.format_exc()}")
        print("\nTroubleshooting:")
        print("1. Ensure Turing Smart Screen is connected via USB")
        print("2. Check if another program is using the display")
        print("3. Try unplugging and replugging the USB cable")
        _pause_before_exit()
        sys.exit(1)

    pusher = FramePusher(lcd)
    obs_data = {}
    last_obs = 0.0
    last_inputs = None
    print("Running.")

    try:
        while not SHUTDOWN_EVENT.is_set():
            now = time.monotonic()
            if now - last_obs >= 2:
                try:
                    obs_data = obs.stats()
                except Exception:
                    obs_data = {}
                last_obs = now

            try:
                chatters, messages = chat.stats()
                tw_data = {"chatters": chatters, "messages": messages}
                # Only redraw when something shown could have changed
                # (new data, new chat, or the uptime minute ticking over).
                inputs = (repr(sorted(tw_data.items())), repr(sorted(obs_data.items())),
                          chat.version, int(time.time() // 60))
                if inputs != last_inputs:
                    frame, _ = compose_frame(bg, tw_data, obs_data, chat.get())
                    pusher.push(frame)
                    last_inputs = inputs
            except Exception as e:
                print(f"[render] Error: {e}")
                _log(f"render error: {e}\n{traceback.format_exc()}")

            # Sleep until the next OBS poll, or wake at once for new chat.
            wait = max(0.05, 2 - (time.monotonic() - last_obs))
            WAKE_EVENT.wait(wait)
            WAKE_EVENT.clear()

    except KeyboardInterrupt:
        request_shutdown("keyboard_interrupt")
    finally:
        print("\nShutting down...")
        cleanup_display()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n{'='*60}")
        print("FATAL ERROR:")
        print(f"{'='*60}")
        print(f"{e}")
        traceback.print_exc()
        _log(f"FATAL ERROR: {e} ({type(e).__name__})\n{traceback.format_exc()}")
        print(f"{'='*60}")
        _pause_before_exit()
        sys.exit(1)

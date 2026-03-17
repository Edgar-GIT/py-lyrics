import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from bisect import bisect_right
from dataclasses import dataclass

try:
    from gi.repository import Gio, GLib
except Exception:
    Gio = None
    GLib = None


LRCLIB_ENDPOINT = "https://lrclib.net/api/get"
USER_AGENT = "py-lyrics/1.0"
PLAYER_PATH = "/org/mpris/MediaPlayer2"
PLAYER_INTERFACE = "org.mpris.MediaPlayer2.Player"
PROPERTIES_INTERFACE = "org.freedesktop.DBus.Properties"
TIMESTAMP_RE = re.compile(r"\[(\d+):(\d{2})(?:\.(\d{1,3}))?\]")
OFFSET_RE = re.compile(r"\[offset:([+-]?\d+)\]")
META_TAG_RE = re.compile(r"\[(ti|ar|al|by|length|re|ve):.*\]", re.IGNORECASE)
COLORS = [
    "\033[96m",
    "\033[95m",
    "\033[92m",
    "\033[93m",
    "\033[91m",
]
RESET = "\033[0m"
BLOCK_LETTERS = {
    "A": ["  ███  ", " ██ ██ ", "███████", "██   ██", "██   ██"],
    "B": ["██████ ", "██   ██", "██████ ", "██   ██", "██████ "],
    "C": [" █████ ", "██   ██", "██     ", "██   ██", " █████ "],
    "D": ["██████ ", "██   ██", "██   ██", "██   ██", "██████ "],
    "E": ["███████", "██     ", "█████  ", "██     ", "███████"],
    "F": ["███████", "██     ", "█████  ", "██     ", "██     "],
    "G": [" █████ ", "██     ", "██  ███", "██   ██", " █████ "],
    "H": ["██   ██", "██   ██", "███████", "██   ██", "██   ██"],
    "I": ["███", " ██", " ██", " ██", "███"],
    "J": ["     ██", "     ██", "     ██", "██   ██", " █████ "],
    "K": ["██   ██", "██  ██ ", "█████  ", "██  ██ ", "██   ██"],
    "L": ["██     ", "██     ", "██     ", "██     ", "███████"],
    "M": ["██   ██", "███ ███", "███████", "██ █ ██", "██   ██"],
    "N": ["██   ██", "███  ██", "████ ██", "██ ████", "██   ██"],
    "O": [" █████ ", "██   ██", "██   ██", "██   ██", " █████ "],
    "P": ["██████ ", "██   ██", "██████ ", "██     ", "██     "],
    "Q": [" █████ ", "██   ██", "██   ██", "██  ███", " ██████"],
    "R": ["██████ ", "██   ██", "██████ ", "██  ██ ", "██   ██"],
    "S": [" █████ ", "██     ", " █████ ", "     ██", " █████ "],
    "T": ["███████", "  ██   ", "  ██   ", "  ██   ", "  ██   "],
    "U": ["██   ██", "██   ██", "██   ██", "██   ██", " █████ "],
    "V": ["██   ██", "██   ██", "██   ██", " ██ ██ ", "  ███  "],
    "W": ["██   ██", "██   ██", "██ █ ██", "███████", "███ ███"],
    "X": ["██   ██", " ██ ██ ", "  ███  ", " ██ ██ ", "██   ██"],
    "Y": ["██   ██", " ██ ██ ", "  ███  ", "  ██   ", "  ██   "],
    "Z": ["███████", "    ██ ", "  ███  ", " ██    ", "███████"],
    " ": ["    ", "    ", "    ", "    ", "    "],
    "0": [" █████ ", "██   ██", "██   ██", "██   ██", " █████ "],
    "1": ["  ██   ", " ███   ", "  ██   ", "  ██   ", "███████"],
    "2": [" █████ ", "██   ██", "   ███ ", " ██    ", "███████"],
    "3": [" █████ ", "██   ██", "  ████ ", "██   ██", " █████ "],
    "4": ["██   ██", "██   ██", "███████", "     ██", "     ██"],
    "5": ["███████", "██     ", "██████ ", "     ██", "██████ "],
    "6": [" █████ ", "██     ", "██████ ", "██   ██", " █████ "],
    "7": ["███████", "     ██", "    ██ ", "   ██  ", "  ██   "],
    "8": [" █████ ", "██   ██", " █████ ", "██   ██", " █████ "],
    "9": [" █████ ", "██   ██", " ██████", "     ██", " █████ "],
    "[": ["███", "██ ", "██ ", "██ ", "███"],
    "]": ["███", " ██", " ██", " ██", "███"],
    "'": ["██", "██", "  ", "  ", "  "],
    ",": ["  ", "  ", "  ", "██", "█ "],
    ".": ["  ", "  ", "  ", "  ", "██"],
    "!": ["██", "██", "██", "  ", "██"],
    "?": [" ███ ", "█   █", "   █ ", "     ", "  █  "],
    "-": ["      ", "      ", "██████", "      ", "      "],
    "(": [" ██", "██ ", "██ ", "██ ", " ██"],
    ")": ["██ ", " ██", " ██", " ██", "██ "],
    ":": ["  ", "██", "  ", "██", "  "],
    ";": ["  ", "██", "  ", "██", "█ "],
    "/": ["    ██", "   ██ ", "  ██  ", " ██   ", "██    "],
    "\\": ["██    ", " ██   ", "  ██  ", "   ██ ", "    ██"],
    '"': ["██ ██", "██ ██", "     ", "     ", "     "],
    "&": [" ███  ", "█   █ ", " ███  ", "█ █ █ ", " ███ █"],
    "#": [" █ █ ", "█████", " █ █ ", "█████", " █ █ "],
    "*": ["█ █ █", " ███ ", "█████", " ███ ", "█ █ █"],
    "+": ["  ██  ", "  ██  ", "██████", "  ██  ", "  ██  "],
    "=": ["      ", "██████", "      ", "██████", "      "],
    "<": ["   ██ ", "  ██  ", " ██   ", "  ██  ", "   ██ "],
    ">": [" ██   ", "  ██  ", "   ██ ", "  ██  ", " ██   "],
    "@": [" ████ ", "█    █", "█ ██ █", "█ ██ █", " ████ "],
}
CHUNK_GAP_LINES = 1


@dataclass
class LyricsData:
    lines: list
    times: list
    message: str
    instrumental: bool


def safe_str(value):
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return safe_str(value[0]) if value else ""
    return str(value)


def unwrap(value):
    if hasattr(value, "unpack"):
        return unwrap(value.unpack())
    if isinstance(value, dict):
        return {unwrap(key): unwrap(item) for key, item in value.items()}
    if isinstance(value, list):
        return [unwrap(item) for item in value]
    if isinstance(value, tuple):
        return tuple(unwrap(item) for item in value)
    return value


def find_amberol_name(connection):
    try:
        result = connection.call_sync(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "ListNames",
            None,
            GLib.VariantType("(as)"),
            Gio.DBusCallFlags.NONE,
            1000,
            None,
        )
    except Exception:
        return None
    names = list(unwrap(result)[0])
    target = "org.mpris.MediaPlayer2.Amberol".lower()
    for name in names:
        lowered = name.lower()
        if lowered == target:
            return name
    for name in names:
        lowered = name.lower()
        if lowered.startswith("org.mpris.mediaplayer2.") and "amberol" in lowered:
            return name
    return None


def get_player_properties(connection, bus_name):
    result = connection.call_sync(
        bus_name,
        PLAYER_PATH,
        PROPERTIES_INTERFACE,
        "GetAll",
        GLib.Variant("(s)", (PLAYER_INTERFACE,)),
        GLib.VariantType("(a{sv})"),
        Gio.DBusCallFlags.NONE,
        1000,
        None,
    )
    return unwrap(result)[0]


def parse_lrc(synced_lyrics):
    offset_ms = 0
    lines = []
    for raw_line in synced_lyrics.replace("\r", "").split("\n"):
        if not raw_line.strip():
            continue
        offset_match = OFFSET_RE.search(raw_line)
        if offset_match:
            try:
                offset_ms = int(offset_match.group(1))
            except ValueError:
                offset_ms = 0
            continue
        if META_TAG_RE.match(raw_line):
            continue
        timestamps = list(TIMESTAMP_RE.finditer(raw_line))
        if not timestamps:
            continue
        text = TIMESTAMP_RE.sub("", raw_line).strip()
        for match in timestamps:
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            fraction = match.group(3)
            if fraction is None:
                millis = 0
            elif len(fraction) == 1:
                millis = int(fraction) * 100
            elif len(fraction) == 2:
                millis = int(fraction) * 10
            else:
                millis = int(fraction[:3])
            time_ms = (minutes * 60 + seconds) * 1000 + millis + offset_ms
            lines.append((max(0, time_ms), text))
    lines.sort(key=lambda item: item[0])
    return lines, [time_ms for time_ms, _ in lines]


def request_lrclib(params):
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{LRCLIB_ENDPOINT}?{query}",
        headers={"User-Agent": USER_AGENT},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            status_code = response.getcode()
            payload = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        payload = exc.read().decode("utf-8", errors="replace")
    except urllib.error.URLError:
        return None, None, "Could not connect to LRCLIB."
    except TimeoutError:
        return None, None, "Could not connect to LRCLIB."
    try:
        data = json.loads(payload) if payload else {}
    except json.JSONDecodeError:
        data = None
    return status_code, data, None


def fetch_lyrics(artist, title, album, duration_us):
    params = {
        "track_name": title,
        "artist_name": artist,
    }
    if album:
        params["album_name"] = album
    if duration_us and duration_us > 0:
        params["duration"] = max(1, round(duration_us / 1_000_000))
    status_code, data, error_message = request_lrclib(params)
    if error_message:
        return LyricsData([], [], error_message, False)
    if status_code == 404 and "duration" in params:
        params.pop("duration", None)
        status_code, data, error_message = request_lrclib(params)
        if error_message:
            return LyricsData([], [], error_message, False)
    if status_code == 404:
        return LyricsData([], [], "Lyrics were not found.", False)
    if status_code != 200:
        return LyricsData([], [], f"LRCLIB error: HTTP {status_code}.", False)
    if not isinstance(data, dict):
        return LyricsData([], [], "Invalid LRCLIB response.", False)
    if data.get("instrumental"):
        return LyricsData([], [], "Instrumental track.", True)
    synced = safe_str(data.get("syncedLyrics"))
    if not synced:
        return LyricsData([], [], "No synced lyrics available.", False)
    lines, times = parse_lrc(synced)
    if not lines:
        return LyricsData([], [], "No synced lyrics available.", False)
    return LyricsData(lines, times, "", False)


def current_line_index(times, position_ms):
    if not times:
        return None
    index = bisect_right(times, position_ms) - 1
    return index if index >= 0 else None


def clear_screen():
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def render_block_text(text, cols, rows):
    chunks = chunk_text_to_fit(text, cols)
    rendered_lines = []

    for index, chunk in enumerate(chunks):
        block_lines = build_block_lines(chunk)
        if len(rendered_lines) + len(block_lines) > rows:
            break
        for line in block_lines:
            if len(line) > cols:
                line = line[:cols]
            pad_left = max(0, (cols - len(line)) // 2)
            rendered_lines.append((" " * pad_left + line).ljust(cols))
        if index < len(chunks) - 1 and len(rendered_lines) + CHUNK_GAP_LINES < rows:
            for _ in range(CHUNK_GAP_LINES):
                rendered_lines.append(" " * cols)

    if len(rendered_lines) < rows:
        pad_top = (rows - len(rendered_lines)) // 2
        output = ([" " * cols] * pad_top) + rendered_lines
        output += [" " * cols] * (rows - len(output))
    else:
        output = rendered_lines[:rows]

    return "\n".join(output)


def build_block_lines(text):
    text = text.upper()
    height = len(BLOCK_LETTERS.get("A", [""]))
    lines = ["" for _ in range(height)]

    for char in text:
        if char in BLOCK_LETTERS:
            char_lines = BLOCK_LETTERS[char]
            for index in range(height):
                if index < len(char_lines):
                    lines[index] += char_lines[index] + " "
                else:
                    lines[index] += " " * (len(char_lines[0]) + 1)
        else:
            space_width = len(BLOCK_LETTERS.get(" ", ["    "])[0])
            for index in range(height):
                lines[index] += " " * (space_width + 1)

    return lines


def measure_block_width(text):
    lines = build_block_lines(text)
    return max((len(line) for line in lines), default=0)


def chunk_text_to_fit(text, cols):
    if cols <= 0:
        return [text]

    words = text.split()
    if not words:
        return [""]

    chunks = []
    current = ""

    for word in words:
        if measure_block_width(word) > cols:
            if current:
                chunks.append(current)
            chunks.append(word)
            current = ""
            continue
        candidate = word if not current else f"{current} {word}"
        if measure_block_width(candidate) <= cols or not current:
            current = candidate
        else:
            chunks.append(current)
            current = word

    if current:
        chunks.append(current)

    return chunks


def hide_cursor():
    sys.stdout.write("\033[?25l")
    sys.stdout.flush()


def show_cursor():
    sys.stdout.write("\033[?25h")
    sys.stdout.flush()


def render_simple_text(text, cols, rows):
    pad_top = rows // 2
    pad_left = max(0, (cols - len(text)) // 2)

    output = []
    for index in range(rows):
        if index == pad_top:
            output.append(" " * pad_left + text)
        else:
            output.append(" " * cols)

    return "\n".join(output)


def draw_frame(frame):
    clear_screen()
    sys.stdout.write(frame)
    sys.stdout.flush()


def main():
    if Gio is None or GLib is None:
        sys.stdout.write("Missing dependency: PyGObject (gi)\n")
        sys.stdout.write("Install it with: sudo apt install python3-gi gir1.2-glib-2.0\n")
        return 1
    try:
        connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except Exception:
        sys.stdout.write("Could not connect to the session D-Bus.\n")
        return 1
    cache = {}
    current_track_key = None
    lyrics_data = LyricsData([], [], "Waiting for Amberol.", False)
    last_frame = None
    hide_cursor()
    clear_screen()
    try:
        while True:
            cols, rows = shutil.get_terminal_size(fallback=(80, 24))
            bus_name = find_amberol_name(connection)
            if not bus_name:
                frame = render_simple_text("Open Amberol to see synced lyrics.", cols, rows)
            else:
                try:
                    properties = get_player_properties(connection, bus_name)
                except Exception:
                    frame = render_simple_text("Waiting for Amberol.", cols, rows)
                else:
                    metadata = properties.get("Metadata") or {}
                    title = safe_str(metadata.get("xesam:title"))
                    artist = safe_str(metadata.get("xesam:artist"))
                    album = safe_str(metadata.get("xesam:album"))
                    length_us = int(metadata.get("mpris:length") or 0)
                    position_us = int(properties.get("Position") or 0)
                    position_ms = max(0, position_us // 1000)
                    track_id = safe_str(metadata.get("mpris:trackid"))
                    track_key = track_id or f"{artist}|{title}|{album}|{length_us}"
                    if track_key != current_track_key:
                        current_track_key = track_key
                        if artist and title:
                            cache_key = (
                                artist.lower(),
                                title.lower(),
                                album.lower(),
                                length_us,
                            )
                            if cache_key not in cache:
                                cache[cache_key] = fetch_lyrics(artist, title, album, length_us)
                            lyrics_data = cache[cache_key]
                        else:
                            lyrics_data = LyricsData([], [], "Waiting for track metadata.", False)
                    if lyrics_data.lines:
                        line_index = current_line_index(lyrics_data.times, position_ms)
                        text = ""
                        if line_index is not None and 0 <= line_index < len(lyrics_data.lines):
                            text = lyrics_data.lines[line_index][1]
                        if text:
                            frame = render_block_text(text, cols, rows)
                            frame = f"{COLORS[(line_index or 0) % len(COLORS)]}{frame}{RESET}"
                        else:
                            frame = render_simple_text("...", cols, rows)
                    else:
                        message = lyrics_data.message or "Waiting for synced lyrics."
                        frame = render_simple_text(message, cols, rows)
            if frame != last_frame:
                draw_frame(frame)
                last_frame = frame
            time.sleep(0.05)
    except KeyboardInterrupt:
        return 0
    finally:
        show_cursor()
        clear_screen()


if __name__ == "__main__":
    raise SystemExit(main())

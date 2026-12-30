#!/usr/bin/env python3
"""Serve this folder and open it in the browser.

    python serve.py          (Windows)
    python3 serve.py         (macOS)

Opening KaraokePlayer.html straight from the Finder or Explorer still works for the karaoke
player alone. Everything else needs a real http address, so start it this way.
Another port: set KARAOKE_PORT.

Addresses:
  /                    index.html — the karaoke player and Chimera, one at a time
  /karaoke/...         chimera/web/, where Chimera's modules and its wasm engine live
  /api/songs           the prepared songs, as a list
  /api/song/<id>       one prepared song: words, notes and beats, from chimera/songs/<id>.song
  /karaoke/sheet/<id>/ the scrolling words: text.png and places.json, from sheets/<id>/
"""
import functools
import http.server
import json
import mimetypes
import os
import socketserver
import sys
import webbrowser
from pathlib import Path
from urllib.parse import unquote

PORT = int(os.environ.get("KARAOKE_PORT", "8060"))
HERE = Path(__file__).resolve().parent
WEB = HERE / "chimera" / "web"              # served under /karaoke/
SONGS = HERE / "chimera" / "songs"
SHEETS = HERE / "sheets"                    # the scrolling words, made by make-lyrics.py

sys.path.insert(0, str(HERE / "chimera"))
import song as songs                        # noqa: E402  (the .song reader)


def one(song_id):
    """A prepared song as the page wants it. Raises if the id is not a plain file name."""
    if not song_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("bad song id")
    path = SONGS / f"{song_id}.song"
    if not path.is_file():
        raise FileNotFoundError(song_id)
    return songs.load(path)


MUSIC = HERE / "songs"               # one folder per song: info.txt, the sheets, the recording


def recording(song_id, kind="music"):
    """The song's own recording, for playing along to. The player's clock is this file, so without it
    nothing moves. Folders are matched by the title in info.txt, so a folder may be named anything.
    kind "vocals" or "music" uses a separated part if mp3-to-karaoke.py has made one."""
    want = one(song_id)["title"].strip().lower()
    for folder in sorted(MUSIC.iterdir()) if MUSIC.is_dir() else []:
        note = folder / "info.txt"
        if not note.is_file():
            continue
        title = ""
        for line in note.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("title:"):
                title = line.split(":", 1)[1].strip().lower()
        if title != want:
            continue
        parts = {"vocals": "vocals.mp3", "music": "no_vocals.mp3"}.get(kind)
        apart = folder / "parts" / parts if parts else None
        if apart and apart.is_file():
            return apart
        whole = sorted(folder.glob("*.mp3"))
        return whole[0] if whole else None
    return None


def library():
    """Every prepared song: id, title, artist and how big it is. A song that does not add up is
    listed with its error rather than hiding the rest."""
    out = []
    for path in sorted(SONGS.glob("*.song")):
        try:
            s = songs.load(path)
        except Exception as e:
            out.append({"id": path.stem, "title": path.stem, "artist": "", "error": str(e)})
            continue
        try:
            track = recording(s["id"]) is not None
        except Exception:
            track = False
        out.append({"id": s["id"], "title": s["title"], "artist": s["artist"], "bpm": s["bpm"],
                    "beats": s["beats"], "low": s["low"], "high": s["high"],
                    "syllables": sum(len(l["syllables"]) for l in s["lines"]),
                    "sheet": (SHEETS / s["id"] / "places.json").is_file(),   # made by make-lyrics.py
                    "track": track})                                          # a recording in songs/<folder>
    return out


class Handler(http.server.SimpleHTTPRequestHandler):
    def send_json(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/api/songs", "/karaoke/api/songs"):
            return self.send_json(200, library())
        if path.startswith("/karaoke/song/"):        # what the lab-layer player asks for
            path = "/api/song/" + path[len("/karaoke/song/"):]
        if path == "/karaoke/api/singer":                # it has no Pi to ask; it copes with nothing
            return self.send_json(200, {"trackStart": {}})
        if path.startswith("/karaoke/track/"):      # the recording the player keeps time by
            rest = path[len("/karaoke/track/"):].split("/")
            try:
                found = recording(unquote(rest[0]), rest[1] if len(rest) > 1 else "music")
            except (ValueError, FileNotFoundError, IndexError):
                found = None
            if found is None:
                return self.send_json(404, {"error": "no recording in songs/<folder> for this song"})
            return self.send_file(found)
        if path.startswith("/api/song/"):
            try:
                return self.send_json(200, one(path[len("/api/song/"):]))
            except (ValueError, FileNotFoundError):
                return self.send_json(404, {"error": "unknown song"})
            except Exception as e:                              # a song that does not add up: say which line
                return self.send_json(500, {"error": str(e)})
        return super().do_GET()

    def send_file(self, path):
        """Sends a file, and a piece of one when the page asks for a piece: a browser plays sound by
        asking for the bit it needs next, and cannot move through a song without that."""
        size, kind = path.stat().st_size, mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        start, end, code = 0, size - 1, 200
        asked = self.headers.get("Range", "")
        if asked.startswith("bytes="):
            first, _, last = asked[6:].partition("-")
            try:
                if first:
                    start, end, code = int(first), int(last) if last else size - 1, 206
                elif last:
                    start, end, code = max(0, size - int(last)), size - 1, 206
            except ValueError:
                start, end, code = 0, size - 1, 200
        start, end = max(0, start), min(end, size - 1)
        if start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with path.open("rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    piece = f.read(min(64 * 1024, left))
                    if not piece:
                        break
                    self.wfile.write(piece)
                    left -= len(piece)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass            # the browser moved to another part of the song: nothing is wrong

    def translate_path(self, path):
        """/karaoke/sheet/<id>/ is the scrolling words made by make-lyrics.py, the rest of /karaoke/ comes
        from chimera/web/, and everything else from this folder."""
        clean = path.split("?", 1)[0].split("#", 1)[0]
        for head, root in (("/karaoke/sheet", SHEETS), ("/karaoke", WEB)):
            if clean.startswith(head + "/"):
                rest = super().translate_path(clean[len(head):])
                return str(root / Path(rest).relative_to(Path(super().translate_path("/"))))
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")       # always the page as it is on disk
        super().end_headers()

    def log_message(self, fmt, *args):                       # quiet: one line per start is enough
        pass


class Server(socketserver.ThreadingTCPServer):
    """Answers several requests at once. It has to: while a song plays, the browser holds one request
    open for the whole recording, and a server that answered one at a time would have nothing left
    for the words, the notes or anything else."""
    allow_reuse_address = True
    daemon_threads = True


def main():
    handler = functools.partial(Handler, directory=str(HERE))
    with Server(("127.0.0.1", PORT), handler) as httpd:
        url = f"http://localhost:{PORT}/"
        print(f"Karaoke and Chimera on {url}  (Ctrl-C stops it; --open also opens a browser tab)")
        if "--open" in sys.argv:            # only when asked: a new tab every restart is a nuisance
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")


if __name__ == "__main__":
    main()

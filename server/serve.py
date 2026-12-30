#!/usr/bin/env python3
"""Serve the pages and open them in the browser.

    python server/serve.py          (Windows)
    python3 server/serve.py         (macOS)

Opening pages/KaraokePlayer.html straight from the Finder or Explorer still works for the karaoke
player alone. Everything else needs a real http address, so start it this way.
Another port: set KARAOKE_PORT.

Addresses:
  /                    pages/index.html — the karaoke player and Chimera, one at a time
  /<page>              anything else in pages/: the players, the Chimera tab, their scripts
  /karaoke-songs.txt   the songbook the karaoke player reads, from songs/karaoke-songs.txt
  /karaoke/...         chimera/web/, where Chimera's modules and its wasm engine live
  /api/songs           the prepared songs, as a list
  /api/song/<id>       one prepared song: words, notes and beats, from songs/<id>/output/vocals.song
  /karaoke/sheet/<id>/ the scrolling words: text.png and places.json, from songs/<id>/output/
  /karaoke/track/<id>/music   the song's own recording, from songs/<id>/input/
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
HERE = Path(__file__).resolve().parent.parent    # the repo: this script lives in server/
PAGES = HERE / "pages"                      # served at /: the players and the Chimera tab
WEB = HERE / "chimera" / "web"              # served under /karaoke/
SONGBOOK = HERE / "songs" / "karaoke-songs.txt"     # every song's karaoke chart in one file

sys.path.insert(0, str(HERE / "chimera"))
import song as songs                        # noqa: E402  (the .song reader and the song store)


def one(song_id):
    """A prepared song as the page wants it. Raises if the id is not a plain folder name."""
    if not song_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("bad song id")
    path = songs.song_file(song_id)
    if not path.is_file():
        raise FileNotFoundError(song_id)
    return songs.load(path)


recording = songs.recording            # the song's own recording, from songs/<id>/input/


def library():
    """Every prepared song: id, title, artist and how big it is. A song that does not add up is
    listed with its error rather than hiding the rest."""
    out = []
    for song_id in songs.ids():
        try:
            s = songs.load(songs.song_file(song_id))
        except Exception as e:
            out.append({"id": song_id, "title": song_id, "artist": "", "error": str(e)})
            continue
        try:
            track = recording(song_id) is not None
        except Exception:
            track = False
        out.append({"id": s["id"], "title": s["title"], "artist": s["artist"], "bpm": s["bpm"],
                    "beats": s["beats"], "low": s["low"], "high": s["high"],
                    "syllables": sum(len(l["syllables"]) for l in s["lines"]),
                    "sheet": (songs.sheet_folder(song_id) / "places.json").is_file(),  # made by make-lyrics.py
                    "track": track})                        # a recording in songs/<id>/input/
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
        if path == "/karaoke-songs.txt":            # the songbook, which the karaoke player fetches
            if not SONGBOOK.is_file():
                return self.send_json(404, {"error": "no songbook yet: run tools/song-to-songbook.py"})
            return self.send_file(SONGBOOK)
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
        """/karaoke/sheet/<id>/... is the scrolling words made by make-lyrics.py, which live with the rest
        of that song's output; the rest of /karaoke/ comes from chimera/web/, and everything else is a page."""
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/karaoke/sheet/"):
            rest = clean[len("/karaoke/sheet/"):].split("/", 1)
            if len(rest) == 2:
                try:
                    inside = super().translate_path("/" + rest[1])
                    under = Path(inside).relative_to(Path(super().translate_path("/")))
                    return str(songs.sheet_folder(unquote(rest[0])) / under)
                except ValueError:
                    pass
        if clean.startswith("/karaoke/"):
            rest = super().translate_path(clean[len("/karaoke"):])
            return str(WEB / Path(rest).relative_to(Path(super().translate_path("/"))))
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
    handler = functools.partial(Handler, directory=str(PAGES))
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

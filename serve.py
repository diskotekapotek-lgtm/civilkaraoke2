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
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import webbrowser
from pathlib import Path

PORT = int(os.environ.get("KARAOKE_PORT", "8060"))
HERE = Path(__file__).resolve().parent
WEB = HERE / "chimera" / "web"              # served under /karaoke/
SONGS = HERE / "chimera" / "songs"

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
        out.append({"id": s["id"], "title": s["title"], "artist": s["artist"], "bpm": s["bpm"],
                    "beats": s["beats"], "low": s["low"], "high": s["high"],
                    "syllables": sum(len(l["syllables"]) for l in s["lines"])})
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
        if path == "/api/songs":
            return self.send_json(200, library())
        if path.startswith("/api/song/"):
            try:
                return self.send_json(200, one(path[len("/api/song/"):]))
            except (ValueError, FileNotFoundError):
                return self.send_json(404, {"error": "unknown song"})
            except Exception as e:                              # a song that does not add up: say which line
                return self.send_json(500, {"error": str(e)})
        return super().do_GET()

    def translate_path(self, path):
        """/karaoke/... comes from chimera/web/, everything else from this folder."""
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/karaoke/"):
            rest = super().translate_path(clean[len("/karaoke"):])
            return str(WEB / Path(rest).relative_to(Path(super().translate_path("/"))))
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")       # always the page as it is on disk
        super().end_headers()

    def log_message(self, fmt, *args):                       # quiet: one line per start is enough
        pass


def main():
    socketserver.TCPServer.allow_reuse_address = True
    handler = functools.partial(Handler, directory=str(HERE))
    with socketserver.TCPServer(("127.0.0.1", PORT), handler) as httpd:
        url = f"http://localhost:{PORT}/"
        print(f"Karaoke and Chimera on {url}  (Ctrl-C stops it)")
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")


if __name__ == "__main__":
    main()

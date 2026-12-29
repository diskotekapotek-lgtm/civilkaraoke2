#!/usr/bin/env python3
"""Serve this folder and open the karaoke player.

    python serve.py          (Windows)
    python3 serve.py         (macOS)

Opening KaraokePlayer.html straight from the Finder or Explorer also works, but a real
http address keeps the songbook in one place and lets "Get new songs" reach the server.
Another port: set KARAOKE_PORT.
"""
import functools
import http.server
import os
import socketserver
import webbrowser

PORT = int(os.environ.get("KARAOKE_PORT", "8060"))
HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = "KaraokePlayer.html"


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")        # always the page as it is on disk
        super().end_headers()

    def log_message(self, fmt, *args):                        # quiet: one line per start is enough
        pass


def main():
    socketserver.TCPServer.allow_reuse_address = True
    handler = functools.partial(Handler, directory=HERE)
    with socketserver.TCPServer(("127.0.0.1", PORT), handler) as httpd:
        url = f"http://localhost:{PORT}/{PAGE}"
        print(f"Karaoke player on {url}  (Ctrl-C stops it)")
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")


if __name__ == "__main__":
    main()

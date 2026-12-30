#!/usr/bin/env python3
"""Makes one HTML file with the songs inside it, to keep anywhere and open by double-clicking.

    python tools/make-standalone.py
    python tools/make-standalone.py --out "C:/Users/User/Desktop/Karaoke.html"

The file it writes needs no server and no internet: the songs are written into the page itself.
Only the karaoke player travels this way. Chimera cannot: it loads its voice engine and its modules
over http, and a browser refuses to do that from a page opened as a file. For Chimera use
server/start.cmd.

Run it again after song-to-songbook.py to fold new songs in. Songs already saved in the browser
are kept as they are, with their edits, so a rebuilt file never undoes your own changes.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent         # the repo: this script lives in tools/


def main():
    ap = argparse.ArgumentParser(description="One HTML file with the songs inside it.")
    ap.add_argument("--songs", type=Path, default=HERE / "songs" / "karaoke-songs.txt")
    ap.add_argument("--player", type=Path, default=HERE / "pages" / "KaraokePlayer.html")
    ap.add_argument("-o", "--out", type=Path, default=HERE / "Karaoke (standalone).html")
    args = ap.parse_args()

    page = args.player.read_text(encoding="utf-8")
    if 'const BUNDLED="";' not in page:
        raise SystemExit(f"{args.player.name} has no BUNDLED slot in it. It should hold the line "
                         f'const BUNDLED=""; — put it back, or use the player this script was written for.')
    if not args.songs.exists():
        raise SystemExit(f"There is no songbook at {args.songs}. Make one with song-to-songbook.py first.")

    songs = args.songs.read_text(encoding="utf-8").strip()
    if not songs:
        raise SystemExit(f"{args.songs.name} is empty.")
    count = len([s for s in songs.split("{new_song}") if s.strip()])

    out = page.replace('const BUNDLED="";', f"const BUNDLED={json.dumps(songs)};", 1)
    args.out.write_text(out, encoding="utf-8")
    size = args.out.stat().st_size / 1024
    print(f"{args.out.resolve()}\n  {count} song{'' if count == 1 else 's'} inside, {size:.0f} KB, "
          f"no server needed. Double-click it.")
    sys.exit(0)


if __name__ == "__main__":
    main()

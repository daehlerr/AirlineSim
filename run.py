#!/usr/bin/env python3
"""AirlineSim (Python port): start the local web app and open it in the browser.

    python3 run.py                 # http://localhost:8000
    python3 run.py --port 8080     # another port
    python3 run.py --no-browser    # do not open a browser window
    python3 run.py --load MyGame   # load saves/MyGame_*.json first
    python3 run.py --play classic  # open in a way to play: classic, enhanced or analytical (build 72; kept between runs)
    python3 run.py --seed 12345    # every new game of this run takes seed 12345, in every way to play (build 72)

If the port is busy (another copy of AirlineSim, perhaps another build, still running), it says which build runs there
and offers the next free port (build 54).

Stop with Ctrl+C. Save your game first (Game page); the game in memory is lost when the server stops.
"""
import argparse
import json
import os
import socket
import sys
import threading
import urllib.request
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from airlinesim import web, simulation, saveload, util, BUILD  # noqa: E402


def port_busy_q(host, port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1" if host in ("0.0.0.0", "") else host, port)) == 0


def running_copy(port):
    """(build, folder) of the AirlineSim answering on the port (build 54 and later), else (None, None)"""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/whoami" % port, timeout=2) as r:
            d = json.loads(r.read().decode("utf-8"))
        return d.get("Build"), d.get("Folder")
    except Exception:
        return None, None


def main():
    # build 56 (to-do 155): a Windows console that cannot show a character prints a ? instead of stopping the game
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="AirlineSim web app")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--load", metavar="BASE", help="load saves/BASE_*.json at start")
    # build 72 (three ways to play)
    ap.add_argument("--play", choices=("classic", "enhanced", "analytical"),
                    help="the way to play: Classic, Enhanced Game or Analytical Tool (kept between runs)")
    ap.add_argument("--seed", type=int, metavar="N", help="a fixed seed for every new game of this run (for testing)")
    # build 75 (to-do 386, Richard 14 Nov 2026): network play
    ap.add_argument("--network", action="store_true",
                    help="a network game: every browser joins with a code (the host's code is printed here); use with "
                         "--host 0.0.0.0 so other computers can reach it")
    ap.add_argument("--host-code", metavar="CODE", help="the host's join code for --network (default: kept from the last "
                                                         "network game, or a new one)")
    a = ap.parse_args()
    print("AirlineSim build %s, in %s" % (BUILD, os.path.dirname(os.path.abspath(__file__))))
    # build 54 (to-do 131, Richard): another copy of the game (perhaps another build) may already run on this port; say
    # which, and offer the next free port, so two builds can be compared side by side
    if port_busy_q(a.host, a.port):
        build, folder = running_copy(a.port)
        here = os.path.dirname(os.path.abspath(__file__))
        if build:
            print("Port %d is already in use by AirlineSim build %s, from %s." % (a.port, build, folder))
        else:
            print("Port %d is already in use (by another program, or a copy of AirlineSim older than build 54)." % a.port)
        if folder and os.path.realpath(folder) == os.path.realpath(here):
            print("WARNING: that copy runs from this same folder. Both would share the saves, the log and the settings kept "
                  "between runs; saving a game in one can overwrite a save of the other.")
        same = bool(folder) and os.path.realpath(folder) == os.path.realpath(here)
        if same and not a.no_browser and not (sys.stdin and sys.stdin.isatty()):
            # Richard 19 Nov 2026: started from a file manager (no terminal to answer in) while this copy already runs:
            # open the game that runs, rather than quietly doing nothing
            print("Opening the copy already running: http://localhost:%d/" % a.port)
            webbrowser.open("http://localhost:%d/" % a.port)
            sys.exit(0)
        free = a.port + 1
        while port_busy_q(a.host, free) and free < a.port + 50:
            free += 1
        try:
            ans = input("Open this one on port %d instead? (Y/n) " % free).strip().lower() if sys.stdin and sys.stdin.isatty() else ""
        except EOFError:
            ans = "n"
        if ans not in ("", "y", "yes"):
            print("Cancelled. Stop the other copy first (Ctrl+C in its window, after saving), or start this one with "
                  "--port %d." % free)
            sys.exit(1)
        a.port = free
    if a.load:
        print(saveload.load_game(a.load))
    srv = web.make_server(a.host, a.port)       # reads the settings kept between runs
    if a.play:
        web.UI["way"] = a.play
        web.WY.set_way(a.play)
        web.save_settings()
        print("Way to play: %s" % web.WY.label())
    if a.seed:
        web.WY.set_test_seed(a.seed)
        print("Test seed %d: every new game of this run takes it" % web.WY.test_seed())
    # build 56 (to-do 160): the monthly save, on unless the player turned it off; set here, not in make_server, so the
    # tests' web servers never save (or delete) Auto_ games in saves/
    simulation.AUTOSAVE = bool(web.UI.get("autosave", True))
    if not simulation.game_loaded_q():
        web.note_last_game()                    # Richard 19 Nov 2026: offered on the Way to play page (go on with it)
        web.start_default_game()                # with the players last saved in the Players table
    if a.network:
        from airlinesim import netplay
        code = netplay.start(a.host_code)
        print("Network game: every browser joins with a code. The host's code (yours, keep it to yourself): %s" % code)
        for p, c in sorted(netplay.STATE["codes"].items()):
            if p in web.S.players and util.human_q(p):
                print("  %s (%s): %s" % (util.player_name(p), p, c))
        print("The Game page (box Network play) has each airline's code and a link to send. Codes are kept in "
              "saves/netplay.json.")
        if a.host in ("127.0.0.1", "localhost"):
            print("Note: --host is %s, so only this computer can join; use --host 0.0.0.0 for other computers." % a.host)
    url = "http://%s:%d/" % ("localhost" if a.host in ("127.0.0.1", "0.0.0.0") else a.host, srv.server_address[1])
    print("AirlineSim running at %s  (Ctrl+C to stop)" % url)
    if not a.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        util.flush_log()
        srv.server_close()


if __name__ == "__main__":
    main()

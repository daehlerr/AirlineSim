"""claude_export.py -- the Export to Claude button (build 34, to-do 25).

Writes one compact summary of the game in progress, with the player's question at the top, into the exports folder
inside the game folder (never Downloads or anywhere else), then asks the computer's file manager to show it:
on Windows through WSL, Explorer with the file selected; on a Linux desktop, the file manager (FileManager1 over D-Bus,
else the folder with xdg-open). The page script copies the question, so the player drags the file into a message in
the Claude app or claude.ai and pastes the question (build 37: the thread link box is gone; it only opened a tab).
"""
import os
import re
import shutil
import subprocess
import time

from .state import S, ROOT
from .util import (civil_from_days, current_date, date_string, month_from_index, player_ids, player_name, fmt_money,
                   fmt_pct)
from . import BUILD
from . import actions as A
from . import reports as RP

EXPORT_DIR = os.path.join(ROOT, "exports")


def _money(x):
    return fmt_money(x) if isinstance(x, (int, float)) else str(x)


def _table(rows, keys):
    if not rows:
        return "(none)\n"
    out = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    for r in rows:
        cells = []
        for k in keys:
            v = r.get(k, "")
            if isinstance(v, float) and ("LF" in k or k == "LoadFactor"):
                v = fmt_pct(v)
            elif isinstance(v, (int, float)) and k in ("Cash", "NetWorth", "Revenue", "Cost", "Profit", "SaleValue"):
                v = _money(v)
            elif isinstance(v, float):
                v = "%.1f" % v
            cells.append(str(v).replace("|", "/"))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


def summary_text(question, p):
    """the export: question, game facts, every airline's figures, the asking airline's routes, aircraft and messages"""
    out = ["# AirlineSim game summary for Claude", "",
           "## Question", "", question.strip() or "(no question typed)", "",
           "## Game", "",
           "- Date: %s; program build %s; exported by %s" % (date_string(current_date()), BUILD, player_name(p)),
           "- Seats are shared first come, first served until %s, then by seat values." % S.config.get("Connections", {}).get("SeatValuesFromYear", 1978),
           ""]
    out += ["## Airlines (last month)", "", _table(RP.airline_report("LastMonth", viewer=p),
            ["Airline", "Type", "Cash", "NetWorth", "Fleet", "OnOrder", "Routes", "Airports", "Departures", "LoadFactor", "Revenue", "Cost", "Profit"])]
    for x in player_ids():
        pl = S.players[x]
        if pl["Type"] == "Inactive" and not pl.get("Bankrupt"):
            continue
        hist = [h for h in S.history if h["Player"] == x][-12:]
        out += ["## %s (%s%s): last 12 months" % (player_name(x), pl["Type"], ", bankrupt" if pl.get("Bankrupt") else ""), "",
                _table([{"Month": "%d-%02d" % tuple(h["Date"][:2]), **{k: h[k] for k in ("Cash", "NetWorth", "Fleet", "Routes", "Revenue", "Cost", "Profit", "LoadFactor")}}
                        for h in hist], ["Month", "Cash", "NetWorth", "Fleet", "Routes", "Revenue", "Cost", "Profit", "LoadFactor"])]
        # build 55 (to-do 143): every time cash went below zero, even for part of a day
        if pl.get("Dips"):
            out += ["Cash went below zero %d time%s; the latest:" % (len(pl["Dips"]), "" if len(pl["Dips"]) == 1 else "s"), ""]
            out += ["- %s: %s, %s" % (date_string(dp["Date"]), fmt_money(dp["Cash"]), dp["Cause"]) for dp in pl["Dips"][-10:]] + [""]
        # build 58 (to-do 171): an airline that cannot earn anything
        if pl.get("StrandedSince"):
            out += ["Stranded since %s: %s." % (date_string(civil_from_days(pl["StrandedSince"])), pl.get("StrandedWhy", "")), ""]
        # build 55 (to-do 152): hand actions taken while acting as a computer airline
        iv = [d for d in pl.get("DecisionLog", []) if d.get("Order") == "Intervention"]
        if pl.get("Interventions"):
            out += ["Interventions by hand (acting as this airline): %d; the latest:" % pl["Interventions"], ""]
            out += ["- %s: %s (%s)" % (date_string(d["Date"]), d["Action"], d["Result"]) for d in iv[-10:]] + [""]
        if "RedDeadline" in pl:
            out.append("Cash below zero; bankrupt unless above zero by %s.\n" % date_string(civil_from_days(pl["RedDeadline"])))
    out += ["## %s: routes, last month" % player_name(p), "",
            _table(RP.route_summary_report(p, "LastMonth"), ["Route", "Name", "Airports", "Departures", "Passengers", "LF", "Revenue", "Cost", "Profit", "Connecting revenue", "Profit with connecting", "Trim losers"]),
            "## %s: aircraft, last month (sold or seized ones too)" % player_name(p), "",
            _table(RP.aircraft_report(p, "LastMonth", include_gone=True), ["Aircraft", "Type", "Status", "Route", "Departures", "LoadFactor", "Revenue", "Cost", "Profit", "SaleValue"]),
            "## %s: on order" % player_name(p), "",
            _table([{"Order": o["Id"], "Type": o["Type"], "Delivery": date_string(month_from_index(o["Delivery"]))} for o in A.orders_of(p)],
                   ["Order", "Type", "Delivery"]),
            "## Messages (latest 60 for %s and everyone)" % player_name(p), ""]
    msgs = [m for m in S.messages if m["Player"] in ("ALL", p)][-60:]
    out += ["- %s: %s" % (date_string(m["Date"]), m["Text"]) for m in msgs]
    return "\n".join(out) + "\n"


def export_for_claude(question, p):
    """writes exports/AirlineSim_<game date>_<time>.md; returns its path"""
    os.makedirs(EXPORT_DIR, exist_ok=True)
    d = current_date()
    fn = os.path.join(EXPORT_DIR, "AirlineSim_%04d-%02d-%02d_%s.md" % (d[0], d[1], d[2], time.strftime("%H%M%S")))
    with open(fn, "w", encoding="utf-8") as f:
        f.write(summary_text(question, p))
    return fn


def wsl_q():
    try:
        with open("/proc/version", encoding="utf-8") as f:
            return "microsoft" in f.read().lower()
    except OSError:
        return False


def file_uri(path):
    """build 39 (38.6): the address a file manager understands for `path`. A file on a network share the desktop mounted
    (GVFS, /run/user/1000/gvfs/smb-share:server=NAS,share=share/...) is given as smb://NAS/share/...; any other file
    as a file:// address with special characters escaped (a raw path with ":", "=" or "," made the file manager
    answer "Unable to handle this kind of location")"""
    import pathlib
    import urllib.parse
    m = re.match(r"^/run/user/\d+/gvfs/smb-share:server=([^,/]+),share=([^,/]+)(?:,[^/]*)?(/.*)?$", path)
    if m:
        return "smb://%s/%s%s" % (m.group(1), urllib.parse.quote(m.group(2)), urllib.parse.quote(m.group(3) or "/"))
    return pathlib.Path(os.path.abspath(path)).as_uri()


def show_in_file_manager(path):
    """asks the desktop to show the file (never waits for it); returns a short note on what was tried"""
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", path])
            return "Explorer"
        if wsl_q() and shutil.which("explorer.exe") and shutil.which("wslpath"):
            win = subprocess.run(["wslpath", "-w", path], capture_output=True, text=True, timeout=5).stdout.strip()
            subprocess.Popen(["explorer.exe", "/select," + win])
            return "Windows Explorer"
        if shutil.which("dbus-send"):
            r = subprocess.run(["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.FileManager1", "--type=method_call",
                                "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1.ShowItems",
                                "array:string:" + file_uri(path), "string:"], capture_output=True, timeout=5)
            if r.returncode == 0:
                return "the file manager"
        if shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
            return "the file manager (folder)"
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


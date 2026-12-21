"""to-do 239: writes the reference part of docs/UI_API.md (every action with its fields, and every page's facts with
their types and an example from a short game), between the markers <!-- api-reference --> and <!-- /api-reference -->.

    python3 tools/api_reference.py            # says whether docs/UI_API.md is up to date
    python3 tools/api_reference.py --write    # writes it
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import airlinesim as G                                   # noqa: E402
from airlinesim import util as U, web as W, api as API   # noqa: E402
from airlinesim import simulation as SIM                 # noqa: E402
from airlinesim import pages as PG                       # noqa: E402

DOC = os.path.join(ROOT, "docs", "UI_API.md")
START, END = "<!-- api-reference -->", "<!-- /api-reference -->"


def kind(v):
    if isinstance(v, bool):
        return "true/false"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "text"
    if v is None:
        return "null"
    if isinstance(v, list):
        return "list" + (" of " + kind(v[0]) if v else "")
    if isinstance(v, dict):
        return "reference" if "ref" in v and "id" in v else "object"
    return type(v).__name__


def example(v, width=90):
    s = json.dumps(v, ensure_ascii=False, default=str).replace(ROOT, "<game folder>").replace(os.path.dirname(U.LOG_FILE), "<log folder>")
    s = s if len(s) <= width else s[:width - 3] + "..."
    return s.replace("|", "\\|")


def sample_game():
    """a short game by hand, so that most facts have something in them"""
    U.LOG_FILE = os.path.join(tempfile.mkdtemp(), "log.txt")
    W.SETTINGS_FILE = os.path.join(tempfile.mkdtemp(), "ui_settings.json")
    G.new_game(home_base="ATL", end_date=[1960, 12, 31], seed=239,
               players=[{"Name": "Me", "Type": "Human", "OptimizeEvery": 1}, {"Name": "C2", "Type": "Computer", "OptimizeEvery": 3}])
    W.UI["player"] = None
    W.ensure_player()
    SIM.confirm_policy_off()
    W.RUN_WAIT = 600
    for f in ({"do": "buy_rights", "code": "CHI"}, {"do": "buy_aircraft", "type": "DC-3", "f": "10", "e": "80", "c": "10"},
              {"do": "advance", "days": "month"}, {"do": "create_route", "type": "Periodic", "name": "Windy", "stop1": "ATL",
                                                   "stop2": "CHI"},
              {"do": "advance", "days": "1"}, {"do": "assign_route", "aircraft": "AC0001", "route": "R0001"},
              {"do": "advance", "days": "month"}):
        W.press(f)


def rows(out, name, v, depth):
    """a field, and one level inside it: an object's fields, or the fields of a list's first object"""
    out.append("| `%s` | %s | `%s` |" % (name, kind(v), example(v)))
    if depth >= 1:
        return
    inner = v[0] if isinstance(v, list) and v and isinstance(v[0], dict) else v if isinstance(v, dict) else None
    if inner is None or ("ref" in inner and "id" in inner):
        return
    for k, x in inner.items():
        rows(out, "%s%s.%s" % (name, "[]" if isinstance(v, list) else "", k), x, depth + 1)


ASKS = {"routes": "route=R0001", "aircraft_details": "aircraft=AC0001", "route_details": "route=R0001",
        "reports": "report=Statement"}


def reference():
    sample_game()
    out = [START, "", "## Reference: every action", "",
           "The fields are the page's form fields; values are text (a tick is `\"1\"`). `<P>` is an airline id, `<type>` an "
           "aircraft type, and so on.", "",
           "| Action (`do`) | Page | Fields |", "|---|---|---|"]
    for k in sorted(API.ACTIONS, key=lambda k: (API.ACTIONS[k]["page"], k)):
        a = API.ACTIONS[k]
        flds = "; ".join("`%s`: %s" % (n, d) for n, d in a["fields"].items()) or "none"
        if a.get("says"):
            flds += " (%s)" % a["says"]
        out.append("| `%s` | %s | %s |" % (k, a["page"], flds.replace("|", "\\|")))
    out += ["", "## Reference: every page's facts", "",
            "Each page's `data`, from a short game (Atlanta, January to March 1946: Chicago bought, a DC-3 ordered, one "
            "route). The query words in brackets open more of a page.", ""]
    with W.page_lock():
        for page in PG.PAGE_FILES:
            q = dict(x.split("=", 1) for x in ASKS.get(page, "").split("&") if x)
            data, acts = PG.PAGE_DATA.get(page)(q)
            out += ["### %s" % page, "",
                    "`GET /api/page/%s%s`. Buttons: %s." % (page, ("?" + ASKS[page]) if page in ASKS else "",
                                                           ", ".join("`%s`" % a for a in acts) or "none"), "",
                    "| Field | Kind | Example |", "|---|---|---|"]
            for k, v in data.items():
                rows(out, k, v, 0)
            out.append("")
    out.append(END)
    return "\n".join(out)


def main():
    text = open(DOC, encoding="utf-8").read()
    a, b = text.index(START), text.index(END) + len(END)
    # Richard 7 Dec 2026: the documents name no to-do numbers (the code's comments keep them)
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from no_todo import scrub
    new = scrub(text[:a] + reference() + text[b:])
    if "--write" in sys.argv:
        with open(DOC, "w", encoding="utf-8") as fh:
            fh.write(new)
        print("docs/UI_API.md written")
        return 0
    same = new == text
    print("docs/UI_API.md is up to date" if same else "docs/UI_API.md is out of date: python3 tools/api_reference.py --write")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())

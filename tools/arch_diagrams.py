"""Draws the architecture diagrams (to-do 57, 28 Oct 2026) as SVG for docs/ARCHITECTURE.md and docs/DODAF.md, and
writes the same diagrams as PlantUML text (docs/architecture/*.puml), standard library only:

    python3 tools/arch_diagrams.py

PlantUML is the text form Richard asked for (UML and SysML names, no XMI for now); anyone with PlantUML installed
(on Ubuntu: sudo apt install plantuml) can render the .puml files. The SVGs here are laid out by hand, because the
game needs no drawing tools, and they say the same thing as the .puml files: change both together. Every diagram is
black, white and grey, with words and shapes rather than colours carrying the meaning (colour-blind rule).
"""
import html
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "docs", "images")
PUML = os.path.join(ROOT, "docs", "architecture")
FONT = "Helvetica, Arial, sans-serif"
GREY = "#f1f1f1"      # package and frame fill
DARK = "#222"


def esc(s):
    return html.escape(str(s), quote=True)


def text_width(s, size=12, bold=False):
    return len(s) * size * (0.60 if bold else 0.55)


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.title, self.out = w, h, title, []

    def add(self, s):
        self.out.append(s)

    def rect(self, x, y, w, h, rx=0, fill="#fff", stroke=DARK, sw=1.2, dash=None):
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        self.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%g" fill="%s" stroke="%s" stroke-width="%g"%s/>'
                 % (x, y, w, h, rx, fill, stroke, sw, d))

    def text(self, x, y, s, size=12, anchor="middle", bold=False, italic=False, halo=False, fill=DARK):
        st = []
        if bold:
            st.append('font-weight="bold"')
        if italic:
            st.append('font-style="italic"')
        if halo:
            st.append('style="paint-order:stroke;stroke:#fff;stroke-width:4px;stroke-linejoin:round"')
        self.add('<text x="%.1f" y="%.1f" font-size="%g" text-anchor="%s" fill="%s" %s>%s</text>'
                 % (x, y, size, anchor, fill, " ".join(st), esc(s)))

    def lines(self, x, y, rows, size=11, anchor="middle", lh=None, **kw):
        lh = lh or size * 1.25
        for k, r in enumerate(rows):
            self.text(x, y + k * lh, r, size, anchor, **kw)

    def line(self, pts, dash=None, head=None, tail=None, sw=1.2, stroke=DARK):
        d = "M" + " L".join("%.1f,%.1f" % p for p in pts)
        a = ' stroke-dasharray="%s"' % dash if dash else ""
        if head:
            a += ' marker-end="url(#%s)"' % head
        if tail:
            a += ' marker-start="url(#%s_s)"' % tail
        self.add('<path d="%s" fill="none" stroke="%s" stroke-width="%g"%s/>' % (d, stroke, sw, a))

    def arrow(self, pts, label=None, at=None, dash=None, head="open", tail=None, size=10, anchor="middle", lines=None):
        self.line(pts, dash=dash, head=head, tail=tail)
        if label or lines:
            if at is None:
                (x1, y1), (x2, y2) = pts[len(pts) // 2 - 1], pts[len(pts) // 2]
                at = ((x1 + x2) / 2, (y1 + y2) / 2 - 4)
            self.lines(at[0], at[1], lines or [label], size, anchor, halo=True)

    def circle(self, cx, cy, r, fill="#fff", stroke=DARK, sw=1.2, dash=None):
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        self.add('<circle cx="%.1f" cy="%.1f" r="%g" fill="%s" stroke="%s" stroke-width="%g"%s/>' % (cx, cy, r, fill, stroke, sw, d))

    def raw_path(self, d, fill="none", stroke=DARK, sw=1.2, dash=None):
        a = ' stroke-dasharray="%s"' % dash if dash else ""
        self.add('<path d="%s" fill="%s" stroke="%s" stroke-width="%g"%s/>' % (d, fill, stroke, sw, a))

    # ---- UML shapes ----
    def package(self, x, y, w, h, name, dash=None, fill=GREY):
        tw = max(60, text_width(name, 11, True) + 16)
        self.rect(x, y, tw, 16, fill=fill, dash=dash)
        self.rect(x, y + 16, w, h - 16, fill=fill, dash=dash)
        self.text(x + 8, y + 12, name, 11, "start", bold=True)

    def component(self, x, y, w, h, name, note=None, dash=None, fill="#fff"):
        self.rect(x, y, w, h, fill=fill, dash=dash)
        # the UML 2 component icon in the top right corner
        ix, iy = x + w - 16, y + 5
        self.rect(ix, iy, 11, 13, sw=1)
        self.rect(ix - 3, iy + 2.5, 6, 3, sw=1)
        self.rect(ix - 3, iy + 7.5, 6, 3, sw=1)
        if note:
            self.text(x + 6, y + 14, name, 11, "start", bold=True)
            self.text(x + 6, y + 27, note, 9.5, "start")
        else:
            self.text(x + w / 2 - 6, y + h / 2 + 4, name, 11, bold=True)

    def cls(self, x, y, w, name, attrs, stereo=None, italic=False):
        """a UML class box: name compartment and attribute compartment; gives its height"""
        top = 20 + (12 if stereo else 0)
        h = top + 6 + 13 * len(attrs) + 4
        self.rect(x, y, w, h)
        if stereo:
            self.text(x + w / 2, y + 13, "«%s»" % stereo, 9.5)
        self.text(x + w / 2, y + top - 5, name, 11.5, bold=True, italic=italic)
        self.line([(x, y + top), (x + w, y + top)])
        for k, a in enumerate(attrs):
            self.text(x + 5, y + top + 15 + 13 * k, a, 9.5, "start")
        return h

    def state(self, x, y, w, h, name, rows=(), dash=None):
        self.rect(x, y, w, h, rx=10, dash=dash)
        self.text(x + w / 2, y + 16, name, 11.5, bold=True)
        if rows:
            self.line([(x, y + 22), (x + w, y + 22)])
            self.lines(x + 6, y + 35, list(rows), 9.5, "start")

    def initial(self, cx, cy):
        self.circle(cx, cy, 7, fill=DARK)

    def final(self, cx, cy):
        self.circle(cx, cy, 9)
        self.circle(cx, cy, 5.5, fill=DARK, sw=0)

    def actor(self, cx, y, name, size=1.0, dash=None):
        s = size
        self.circle(cx, y + 6 * s, 6 * s, dash=dash)
        self.line([(cx, y + 12 * s), (cx, y + 28 * s)])
        self.line([(cx - 10 * s, y + 17 * s), (cx + 10 * s, y + 17 * s)])
        self.line([(cx - 9 * s, y + 40 * s), (cx, y + 28 * s), (cx + 9 * s, y + 40 * s)])
        if name:
            self.text(cx, y + 54 * s, name, 10.5)

    def database(self, x, y, w, h, rows, dash=None):
        e = 6
        self.raw_path("M%.1f,%.1f L%.1f,%.1f A%.1f,%.1f 0 0 0 %.1f,%.1f L%.1f,%.1f" % (
            x, y + e, x, y + h - e, w / 2, e, x + w, y + h - e, x + w, y + e), fill="#fff", dash=dash)
        self.add('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%g" fill="#fff" stroke="%s" stroke-width="1.2"%s/>' % (
            x + w / 2, y + e, w / 2, e, DARK, ' stroke-dasharray="%s"' % dash if dash else ""))
        self.lines(x + w / 2, y + 2 * e + 12, rows, 9.5)

    def note(self, x, y, w, h, rows, size=9.5):
        f = 8
        self.raw_path("M%.1f,%.1f L%.1f,%.1f L%.1f,%.1f L%.1f,%.1f L%.1f,%.1f Z M%.1f,%.1f L%.1f,%.1f L%.1f,%.1f" % (
            x, y, x + w - f, y, x + w, y + f, x + w, y + h, x, y + h, x + w - f, y, x + w - f, y + f, x + w, y + f),
            fill="#fff")
        self.lines(x + 6, y + 13, rows, size, "start")

    def frame(self, x, y, w, h, kind, cond=None, dash=None):
        """a combined fragment of a sequence diagram (loop, opt, alt) or a diagram frame"""
        self.rect(x, y, w, h, fill="none", dash=dash)
        tw = text_width(kind, 10, True) + 14
        self.raw_path("M%.1f,%.1f L%.1f,%.1f L%.1f,%.1f L%.1f,%.1f L%.1f,%.1f" % (
            x, y, x + tw, y, x + tw, y + 10, x + tw - 6, y + 16, x, y + 16), fill="#fff")
        self.text(x + 5, y + 12, kind, 10, "start", bold=True)
        if cond:
            self.text(x + tw + 6, y + 12, "[%s]" % cond, 10, "start")

    def svg(self):
        defs = []
        for mid, path, fill in (("open", "M0,0 L10,5 L0,10", "none"), ("filled", "M0,0 L10,5 L0,10 Z", DARK),
                                ("hollow", "M0,0 L10,5 L0,10 Z", "#fff"), ("diamond", "M0,5 L6,0 L12,5 L6,10 Z", DARK),
                                ("odiamond", "M0,5 L6,0 L12,5 L6,10 Z", "#fff")):
            ref = 12 if "diamond" in mid else 10
            for suf, orient in (("", "auto"), ("_s", "auto-start-reverse")):
                defs.append('<marker id="%s%s" viewBox="0 0 %d 10" refX="%d" refY="5" markerWidth="%d" markerHeight="10" '
                            'markerUnits="userSpaceOnUse" orient="%s"><path d="%s" fill="%s" stroke="%s" stroke-width="1.2"/>'
                            '</marker>' % (mid, suf, ref, ref, ref, orient, path, fill, DARK))
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="%s">'
                '<title>%s</title><defs>%s</defs><rect width="100%%" height="100%%" fill="#fff"/>%s</svg>\n' % (
                    self.w, self.h, self.w, self.h, FONT, esc(self.title), "".join(defs), "\n".join(self.out)))


def write(name, svg, puml):
    os.makedirs(IMG, exist_ok=True)
    os.makedirs(PUML, exist_ok=True)
    with open(os.path.join(IMG, "arch_%s.svg" % name), "w") as f:
        f.write(svg.svg())
    with open(os.path.join(PUML, "%s.puml" % name), "w") as f:
        f.write(puml.strip() + "\n")


def pkg_grid(d, x, y, w, name, comps, cols=1, ch=34, gap=6, pad=8):
    """a package holding components on a grid; gives (height, {name: (x, y, w, h)})"""
    cw = (w - 2 * pad - (cols - 1) * gap) / cols
    rows = math.ceil(len(comps) / cols)
    h = 24 + rows * (ch + gap) + pad - gap + 4
    d.package(x, y, w, h, name)
    pos = {}
    for k, (cn, note) in enumerate(comps):
        cx = x + pad + (k % cols) * (cw + gap)
        cy = y + 24 + (k // cols) * (ch + gap)
        d.component(cx, cy, cw, ch, cn, note)
        pos[cn] = (cx, cy, cw, ch)
    return h, pos


# ---------------------------------------------------------------- U1: component diagram
COMPONENT_PUML = r"""
@startuml component
' AirlineSim build 50: UML component diagram (to-do 57). Packages are the code's layers; arrows are dependencies.
skinparam monochrome true
skinparam componentStyle uml2
actor Player
component "Web browser" as Browser
component "run.py\nstarts the server" as Run
package "airlinesim (Python 3, standard library only)" {
  package "Front end" {
    component "web.py\nHTTP server, pages, forms" as Web
    component "claude_export.py\ntext for Ask Claude" as CX
  }
  package "Game API" {
    component "__init__.py\npublic functions" as API
    component "actions.py\naction queue, facade" as Actions
  }
  package "Simulation engine" {
    component "simulation.py\nclock, flights, settling" as Sim
    component "demand.py\ndemand curves" as Demand
    component "pricing.py\nfare optimizer" as Pricing
    component "tickets.py\nthrough, connecting" as Tickets
    component "tracking.py\ntraced flights" as Tracking
    component "weekly.py\nweekly split by airline" as Weekly
  }
  package "Policy engine" {
    component "policy.py\norders, presets, log" as Policy
    component "policytext.py\npolicy as text" as PolicyText
    component "policyrights.py\nrights orders" as PolicyRights
    component "policyfleet.py\nfleet orders" as PolicyFleet
    component "routeplan.py\nlines, repositioning" as RoutePlan
  }
  package "Airline operations" {
    component "fleet.py\norders, delivery, routes" as Fleet
    component "routes.py\nroutes, prices" as Routes
    component "rights.py\nlanding rights, draft" as Rights
    component "auctions.py\nauctions, bankruptcy" as Auctions
    component "airlines.py\nnames, types" as Airlines
    component "ai.py\ndraft, quick estimate" as AI
  }
  package "Reports and analysis" {
    component "reports.py\nstatements, outlook" as Reports
    component "analysis.py\nanalysis record" as Analysis
    component "debugcheck.py\nDebug checks" as Debug
  }
  package "State and data" {
    component "state.py\nS, WRITERS" as State
    component "util.py\ncash, ledger, messages" as Util
    component "data.py\nstatic data, world" as Data
    component "saveload.py\nsave and load" as SaveLoad
  }
}
database "data/*.json\nairports, aircraft,\nconfig, CPI" as DataFiles
database "saves/*.json\ngames, ui settings" as Saves
database "policies/*.txt\npresets" as Policies
database "AirlineSim_log.txt" as Log
Player --> Browser
Browser --> Web : HTTP (GET pages,\nPOST /action)
Run ..> Web : starts
Web ..> API : calls
Web ..> Sim : clock buttons
Web ..> Reports : reads
API ..> Actions
Actions ..> Fleet : queued actions
Sim ..> Policy : daily orders
Policy ..> Fleet : queues actions
Sim ..> Fleet : flies, delivers
"Simulation engine" ..> "State and data"
"Policy engine" ..> "State and data"
"Airline operations" ..> "State and data"
"Reports and analysis" ..> "State and data"
Data --> DataFiles
SaveLoad --> Saves
Util --> Log
Web --> Policies
note bottom of State
  Each part of S (players, aircraft, routes, ...) may be
  changed only by the modules state.WRITERS names;
  tests/ownership.py checks it.
end note
@enduml
"""


def component_diagram():
    d = Svg(680, 770, "AirlineSim components (build 50)")
    d.actor(22, 4, "Player", 0.9)
    d.component(46, 12, 120, 30, "Web browser")
    d.arrow([(32, 27), (46, 27)])
    d.component(200, 12, 120, 30, "run.py")
    d.rect(8, 58, 664, 0, fill="none")      # placeholder, replaced below
    d.out.pop()
    h1, fe = pkg_grid(d, 20, 92, 290, "Front end", [("web.py", "HTTP server, pages, forms"),
                                                    ("claude_export.py", "text for Ask Claude")], cols=2)
    _, api = pkg_grid(d, 370, 92, 290, "Game API", [("__init__.py", "public functions"),
                                                   ("actions.py", "action queue, facade")], cols=2)
    wx, wy, ww, wh = fe["web.py"]
    d.arrow([(80, 42), (80, wy)])
    d.text(84, 72, "HTTP", 9.5, "start", halo=True)
    d.arrow([(260, 42), (260, 66), (140, 66), (140, wy)], dash="4 3")
    d.text(264, 60, "starts", 9.5, "start", halo=True)
    yb = 92 + h1 + 56
    g = 20
    w = (640 - 3 * g) / 4
    xs = [20 + k * (w + g) for k in range(4)]
    hs, sim = pkg_grid(d, xs[0], yb, w, "Simulation engine", [
        ("simulation.py", "clock, flights, settling"), ("demand.py", "demand curves"), ("pricing.py", "fare optimizer"),
        ("tickets.py", "through, connecting"), ("tracking.py", "traced flights"), ("weekly.py", "weekly split")])
    hp, pol = pkg_grid(d, xs[1], yb, w, "Policy engine", [
        ("policy.py", "orders, presets, log"), ("policytext.py", "policy as text"),
        ("policyrights.py", "rights orders"), ("policyfleet.py", "fleet orders"), ("routeplan.py", "lines, repositioning")])
    ho, ops = pkg_grid(d, xs[2], yb, w, "Airline operations", [
        ("fleet.py", "orders, delivery"), ("routes.py", "routes, prices"), ("rights.py", "landing rights, draft"),
        ("auctions.py", "auctions, bankruptcy"), ("airlines.py", "names, types"), ("ai.py", "draft, quick estimate")])
    hr, rep = pkg_grid(d, xs[3], yb, w, "Reports and analysis", [
        ("reports.py", "statements, outlook"), ("analysis.py", "analysis record"), ("debugcheck.py", "Debug checks")])
    hb = max(hs, hp, ho, hr)
    yc = yb + hb + 40
    hc, st = pkg_grid(d, 20, yc, 640, "State and data", [
        ("state.py", "S, WRITERS"), ("util.py", "cash, ledger, messages"), ("data.py", "static data, world"),
        ("saveload.py", "save and load")], cols=4)
    d.rect(8, 84 - 4, 664, yc + hc + 12 - 80, fill="none", dash="5 3")
    d.text(380, 76, "package airlinesim (Python 3, standard library only)", 11, "start", bold=True, halo=True)
    # front end to the API, the clock and the reports
    d.arrow([(310, 92 + 24 + 17), (370, 92 + 24 + 17)], "calls", dash="4 3")
    ybot = 92 + h1
    d.arrow([(60, ybot), (60, yb)], dash="4 3")
    d.text(64, ybot + 44, "clock buttons", 9.5, "start", halo=True)
    d.arrow([(290, ybot), (290, ybot + 34), (xs[3] + 100, ybot + 34), (xs[3] + 100, yb)], dash="4 3")
    d.text(xs[3] + 96, ybot + 30, "reads", 9.5, "end", halo=True)
    # the API's queue to airline operations
    d.arrow([(xs[2] + 110, ybot), (xs[2] + 110, yb)], dash="4 3")
    d.text(xs[2] + 106, ybot + 14, "queued actions", 9.5, "end", halo=True)
    # simulation to operations (top channel), simulation to policy, policy to operations (side by side)
    d.arrow([(xs[0] + 120, yb), (xs[0] + 120, ybot + 18), (xs[2] + 40, ybot + 18), (xs[2] + 40, yb)], dash="4 3")
    d.text(xs[1] + 70, ybot + 14, "flies, delivers", 9.5, halo=True)
    sy = sim["simulation.py"][1] + 17
    d.arrow([(xs[0] + w, sy), (xs[1], sy)], dash="4 3")
    d.text(xs[1] - g / 2, sy - 22, "daily", 9, halo=True)
    d.text(xs[1] - g / 2, sy - 12, "orders", 9, halo=True)
    py = pol["policyrights.py"][1] + 17
    d.arrow([(xs[1] + w, py), (xs[2], py)], dash="4 3")
    d.text(xs[2] - g / 2, py - 22, "queues", 9, halo=True)
    d.text(xs[2] - g / 2, py - 12, "actions", 9, halo=True)
    # every row-B package reads and writes the state
    for x0, hh in zip(xs, (hs, hp, ho, hr)):
        d.arrow([(x0 + w / 2, yb + hh), (x0 + w / 2, yc)], dash="4 3")
    d.text(340, yc - 8, "read the state; change it only through its owners (state.WRITERS)", 9.5, halo=True)
    # files
    yf = yc + hc + 34
    files = [("data.py", ["data/*.json", "airports, aircraft,", "config, CPI"]),
             ("saveload.py", ["saves/*.json", "saved games"]),
             ("util.py", ["AirlineSim_log.txt"])]
    for cn, rows in files:
        x, y, cw, chh = st[cn]
        d.database(x + 10, yf, cw - 20, 62, rows)
        d.arrow([(x + cw / 2, y + chh), (x + cw / 2, yf)])
    d.database(st["state.py"][0] + 10, yf, st["state.py"][2] - 20, 62,
               ["policies/*.txt,", "saves/ui_settings.json", "(web.py, policytext.py)"])
    d.h = yf + 62 + 26
    d.text(340, d.h - 8, "dashed arrow: uses (dependency);  solid arrow: reads or writes;  boxes with the component icon: "
           "Python modules", 9, halo=True)
    return d


# ---------------------------------------------------------------- U2: class diagram of the game state (data model)
DATA_PUML = r"""
@startuml data_model
' AirlineSim build 50: UML class diagram of the game state S (state.py) and the static data (data.py), to-do 57.
' One class per kind of record; attributes are the record's main keys (all values are JSON types).
skinparam monochrome true
hide methods
class "GameState S" as S <<singleton>> {
  config, clock, economy, counters, locks
  players, rights, aircraft, routes, orders
  queue, auctions, messages, ledger
  stats, history, analysis
}
class Player {
  Id : P1..P4
  Name, Type : Human | Computer | Inactive
  Cash : float
  Bankrupt, RedSince, RedDeadline
  DefaultSplit, OptimizeEvery
}
class Policy {
  Name
  Orders : {key: Mode, Settings}
  Branch (if blocks)
}
class DecisionLogEntry {
  Id, Day, Order, Mode
  Subject, Action, Result, Reason
}
class QueuedAction {
  Id, Action, Args, Day, Seq
}
class LedgerEntry {
  Day, Category, Amount, Detail
}
class Message {
  Date, Text, Why
}
class Aircraft {
  Id : AC..
  Type, Split, Seats
  Location : airport code
  Status, Route, Pos
  ReadyTime, ArriveTime
}
class Order {
  Id, Type, Split, Price
  Ordered, Delivery (month)
}
class AircraftType <<static>> {
  Type, Role : short | long
  Range, Speed, Units
  Price, Available
}
class Route {
  Id : R..
  Name, Type : Periodic | Finite
  Airports (2 to 8), Prices
  Spacing, Express
}
class Airport <<static>> {
  Code, Name, Region
  Lat, Lon, Opens
  Pop, Income (series)
  DemandOf (shuffled world)
}
class LandingRights {
  Id, Price
  Purchased, Effective
}
class Auction {
  Id, Seller : player Id
  OriginalPrice, BankBid
  Opened, Closes, Bids, Status
}
S *-- "0..4" Player
Player *-- "1" Policy
Policy *-- "0..*" DecisionLogEntry : decision log
Player "1" -- "0..*" QueuedAction : queues >
Player "1" -- "0..*" LedgerEntry : cash moves >
Player "0..1" -- "0..*" Message : told >
Player "1" -- "0..*" Aircraft : owns >
Player "1" -- "0..*" Order : on order >
Player "1" -- "0..*" Route : flies >
Player "1" -- "0..*" LandingRights : holds >
LandingRights "0..2 usable" -- "1" Airport : slot at >
Aircraft "0..*" -- "0..1" Route : assigned to >
Aircraft "0..*" -- "1" AircraftType
Order "0..*" -- "1" AircraftType
Route "0..*" -- "2..8 {ordered}" Airport : stops >
Auction "0..*" -- "1" Airport : slot at >
Order ..> Aircraft : becomes at delivery
@enduml
"""


def data_diagram():
    d = Svg(680, 640, "AirlineSim game state: class diagram (build 50)")
    W = 196
    XL, XM, XR = 8, 242, 476
    h = {}

    def c(key, x, y, name, attrs, stereo=None):
        h[key] = (x, y, W, d.cls(x, y, W, name, attrs, stereo))
    c("S", XM, 8, "GameState S", ["config, clock, economy, counters, locks", "players, rights, aircraft, routes,",
                                  "orders, queue, auctions, messages,", "ledger, stats, history, analysis"], "singleton")
    c("Player", XM, 132, "Player", ["Id : P1..P4", "Name", "Type : Human | Computer | Inactive", "Cash : float",
                                    "Bankrupt, RedSince, RedDeadline", "DefaultSplit, OptimizeEvery"])
    c("Policy", XL, 8, "Policy", ["Name", "Orders : {key: Mode, Settings}", "Branch (if blocks)"])
    c("Log", XL, 104, "DecisionLogEntry", ["Id, Day, Order, Mode", "Subject, Action, Result, Reason"])
    c("Queue", XL, 214, "QueuedAction", ["Id, Action, Args, Day, Seq"])
    c("Ledger", XL, 292, "LedgerEntry", ["Day, Category, Amount, Detail"])
    c("Msg", XL, 370, "Message", ["Date, Text, Why (decision)"])
    c("Aircraft", XM, 330, "Aircraft", ["Id : AC..", "Type, Split, Seats", "Location : airport code",
                                        "Status, Route, Pos", "ReadyTime, ArriveTime"])
    c("Order", XL, 462, "Order", ["Id, Type, Split, Price", "Ordered, Delivery (month)"])
    c("Type", XM, 520, "AircraftType", ["Type, Role : short | long", "Range, Speed, Units", "Price, Available"],
      "static")
    c("Rights", XR, 8, "LandingRights", ["Id, Price", "Purchased, Effective"])
    c("Airport", XR, 120, "Airport", ["Code, Name, Region", "Lat, Lon, Opens", "Pop, Income (series)",
                                      "DemandOf (shuffled world)"], "static")
    c("Route", XR, 330, "Route", ["Id : R..", "Name, Type : Periodic | Finite", "Airports (2 to 8), Prices",
                                  "Spacing, Express"])
    c("Auction", XR, 480, "Auction", ["Id, Seller : player Id", "OriginalPrice, BankBid",
                                      "Opened, Closes, Bids, Status"])

    def mid(k, side):
        x, y, w, hh = h[k]
        return {"top": (x + w / 2, y), "bottom": (x + w / 2, y + hh), "left": (x, y + hh / 2), "right": (x + w, y + hh / 2)}[side]

    def lbl(x, y, t, anchor="start"):
        d.text(x, y, t, 9, anchor, halo=True)

    def ymid(k):
        return h[k][1] + h[k][3] / 2
    px, py, pw, ph = h["Player"]
    # S holds the players; a player holds its policy, which keeps the decision log (composition)
    a, b = mid("S", "bottom"), mid("Player", "top")
    d.line([b, a], head="diamond")
    lbl(b[0] + 4, b[1] - 4, "0..4")
    d.line([(XL + W, ymid("Policy")), (XL + W + 20, ymid("Policy")), (XL + W + 20, py + 14), (px, py + 14)], head="diamond")
    lbl(XL + W + 3, ymid("Policy") - 4, "1")
    d.line([(XL + W / 2, h["Log"][1]), (XL + W / 2, h["Policy"][1] + h["Policy"][3])], head="diamond")
    lbl(XL + W / 2 + 4, h["Log"][1] - 4, "0..*  decision log")
    # a player's queued actions, ledger entries, messages and orders (left channel, no crossings)
    for k, t, ex, cx in (("Queue", "queues", 34, 206), ("Ledger", "cash moves", 50, 214), ("Msg", "told", 66, 222),
                         ("Order", "on order", 82, 230)):
        y = ymid(k)
        d.line([(px, py + ex), (cx, py + ex), (cx, y), (XL + W, y)])
        lbl(XL + W - 3, y - 4, "0..*", "end")
        lbl(XL + W - 3, y + 11, t, "end")
    # aircraft, rights and routes of a player
    a, b = mid("Player", "bottom"), mid("Aircraft", "top")
    d.line([a, b])
    lbl(b[0] + 4, b[1] - 4, "0..*  owns")
    rx, ry, rw, rh = h["Route"]
    d.line([(px + pw, py + 14), (XR - 8, py + 14), (XR - 8, ymid("Rights")), (XR, ymid("Rights"))])
    lbl(px + pw + 4, py + 10, "holds")
    lbl(XR - 3, ymid("Rights") - 4, "0..*", "end")
    d.line([(px + pw, py + 44), (XR - 22, py + 44), (XR - 22, ry + 14), (XR, ry + 14)])
    lbl(px + pw + 4, py + 40, "flies")
    lbl(XR - 3, ry + 10, "0..*", "end")
    # rights at an airport; route stops
    a, b = mid("Rights", "bottom"), mid("Airport", "top")
    d.line([a, b])
    lbl(a[0] + 4, a[1] + 12, "0..2 usable  slot at")
    ax_, ay_, aw_, ah_ = h["Airport"]
    d.line([(rx + rw / 2, ry), (rx + rw / 2, ay_ + ah_)])
    lbl(rx + rw / 2 + 4, ay_ + ah_ + 12, "2..8 {ordered}")
    lbl(rx + rw / 2 + 4, ry - 6, "0..*  stops")
    cx_, cy_, cw_, ch_ = h["Aircraft"]
    d.line([(cx_ + cw_, cy_ + 30), (rx, cy_ + 30)])
    lbl(cx_ + cw_ + 4, cy_ + 26, "assigned to")
    lbl(rx - 3, cy_ + 42, "0..1", "end")
    lbl(cx_ + cw_ + 4, cy_ + 42, "0..*")
    au = h["Auction"]
    d.line([(au[0] + au[2], au[1] + 14), (676, au[1] + 14), (676, ay_ + 20), (ax_ + aw_, ay_ + 20)])
    lbl(au[0] + au[2] - 4, au[1] - 4, "0..*  slot at", "end")
    # aircraft and orders are of a type; an order becomes an aircraft
    a, b = mid("Aircraft", "bottom"), mid("Type", "top")
    d.line([a, b])
    lbl(b[0] + 4, b[1] - 4, "1")
    ox, oy, ow, oh = h["Order"]
    tx, ty, tw, th = h["Type"]
    d.line([(ox + ow / 2, oy + oh), (ox + ow / 2, ty + th / 2), (tx, ty + th / 2)])
    lbl(tx - 4, ty + th / 2 - 4, "1", "end")
    d.arrow([(ox + ow, oy + oh - 12), (cx_ + 30, oy + oh - 12), (cx_ + 30, cy_ + ch_)], dash="4 3", head="open")
    lbl(ox + ow + 4, oy + oh - 16, "becomes, at delivery")
    d.h = 640
    d.text(340, 632, "filled diamond: part of (deleted with the whole);  plain line: association, with its multiplicity;  "
           "dashed arrow: dependency", 9, halo=True)
    return d


class Seq:
    """a UML sequence diagram laid out top to bottom"""
    def __init__(self, d, names, xs, top=10, step=24):
        self.d, self.xs, self.y, self.step = d, xs, top + 48, step
        self.top = top
        for (n, x) in zip(names, xs):
            rows = n.split("\n")
            w = max(text_width(r, 10.5, True) for r in rows) + 12
            d.rect(x - w / 2, top, w, 36)
            d.lines(x, top + 15 if len(rows) == 2 else top + 22, rows, 10.5, bold=True)
        self.frames = []
        self.mark = len(d.out)                        # lifelines go here, under the messages and notes

    def msg(self, a, b, label, ret=False, dy=None):
        d, xa, xb = self.d, self.xs[a], self.xs[b]
        y = self.y
        if a == b:
            d.line([(xa + 4, y - 6), (xa + 26, y - 6), (xa + 26, y + 6), (xa + 4, y + 6)], head="filled")
            d.text(xa + 30, y + 3, label, 9.5, "start", halo=True)
            self.y += dy or (self.step + 6)
            return
        d.line([(xa + (4 if xb > xa else -4), y), (xb + (-4 if xb > xa else 4), y)], dash="4 3" if ret else None,
               head="open" if ret else "filled")
        if xb > xa:
            d.text(xa + 8, y - 4, label, 9.5, "start", halo=True)
        else:
            d.text(xa - 8, y - 4, label, 9.5, "end", halo=True)
        self.y += dy or self.step

    def open(self, kind, cond, x0, x1):
        self.frames.append((kind, cond, x0, x1, self.y - 4))
        self.y += 28

    def close(self):
        kind, cond, x0, x1, y0 = self.frames.pop()
        self.d.frame(x0, y0, x1 - x0, self.y - y0 - 6, kind, cond)
        self.y += 6

    def finish(self, extra=10):
        out, self.d.out = self.d.out, self.d.out[:self.mark]
        for x in self.xs:
            self.d.line([(x, self.top + 36), (x, self.y + extra)], dash="2 3", sw=1)
        self.d.out += out[self.mark:]
        return self.y + extra


DAY_PUML = r"""
@startuml day_sequence
' AirlineSim build 50: UML sequence diagram of one simulated day, simulation.advance_one_day (to-do 57).
skinparam monochrome true
participant "web.py\n(or a test)" as Web
participant "simulation" as Sim
participant "ai" as AI
participant "policy\n(policy, policyrights,\npolicyfleet)" as Pol
participant "market\n(demand, pricing,\ntickets)" as Mkt
participant "actions\n(fleet, routes, rights)" as Act
participant "auctions" as Auc
participant "util\n(cash, ledger, messages)" as Util
Web -> Sim : advance_one_day()
opt first day of the month
  Sim -> AI : landing_rights_draft()
  loop each airline, in a random order drawn from the seed
    AI -> Pol : draft_turn(p): rights orders
    Pol -> Act : buy_landing_rights (queued)
  end
  Sim -> Util : log_message(new types announced)
end
loop each aircraft (spaced routes in time order)
  Sim -> Sim : aircraft_step(): land, end refit, wait, depart
end
Sim -> Mkt : settle_departures(departures)
Mkt -> Mkt : rounds: share travellers by price,\nfrequency and time; board
Mkt -> Util : adjust_cash(revenue, handling, flying)
Sim -> Pol : daily_tick(): every airline's orders
Pol -> Act : queue_action(buy, assign, price, ...)
Sim -> Pol : turn_tick(): orders with every > 0
Sim -> Act : process_queue(): the day's actions in order
Act -> Util : adjust_cash(purchases, sales)
Sim -> Auc : process_auctions(); check_bankruptcies()
Sim -> Sim : clock: Day + 1
opt a new month begins
  Sim -> Sim : month_start(): history, analysis record,\nbusiness cycle, rights month
  Sim -> Act : deliver_orders(); charge_fixed_costs()
  Sim -> Mkt : run_scheduled_optimization()
end
opt Debug switch on
  Sim -> Sim : debugcheck.after_day()
end
Sim --> Web : the new date
@enduml
"""


def day_diagram():
    d = Svg(680, 700, "One simulated day: sequence diagram (build 50)")
    names = ["web.py\n(or a test)", "simulation", "ai", "policy *", "market *", "actions *", "auctions", "util *"]
    xs = [46, 126, 202, 282, 372, 468, 552, 630]
    q = Seq(d, names, xs)
    q.msg(0, 1, "advance_one_day()")
    q.open("opt", "first day of the month", 70, 676)
    q.msg(1, 2, "landing_rights_draft()")
    q.open("loop", "each airline, in a random order drawn from the seed", 150, 668)
    q.msg(2, 3, "draft_turn(p): rights orders")
    q.msg(3, 5, "buy_landing_rights (queued)")
    q.close()
    q.msg(1, 7, "log_message(new aircraft types announced)")
    q.close()
    q.open("loop", "each aircraft (those on spaced routes in time order)", 70, 676)
    q.msg(1, 1, "aircraft_step(): land, end refit, wait, depart")
    q.close()
    q.msg(1, 4, "settle_departures(departures)")
    q.msg(4, 4, "rounds: share travellers by price, frequency, time; board")
    q.msg(4, 7, "adjust_cash(revenue, handling, flying)")
    q.msg(1, 3, "daily_tick(): every airline's orders")
    q.msg(3, 5, "queue_action(buy, assign, price ...)")
    q.msg(1, 3, "turn_tick(): orders with every > 0")
    q.msg(1, 5, "process_queue(): the day's actions, in order")
    q.msg(5, 7, "adjust_cash(purchases, sales)")
    q.msg(1, 6, "process_auctions(); check_bankruptcies()")
    q.msg(1, 1, "clock: Day + 1")
    q.open("opt", "a new month begins", 70, 676)
    q.msg(1, 1, "month_start(): history, analysis record, business cycle")
    q.msg(1, 5, "deliver_orders(); charge_fixed_costs()")
    q.msg(1, 4, "run_scheduled_optimization()")
    q.close()
    q.open("opt", "Debug switch on (Game page)", 70, 676)
    q.msg(1, 1, "debugcheck.after_day(): bookkeeping checks")
    q.close()
    q.msg(1, 0, "the new date", ret=True)
    d.h = q.finish() + 22
    d.h += 14
    d.text(340, d.h - 22, "* policy: policy, policyrights, policyfleet;  market: demand, pricing, tickets;  "
           "actions: fleet, routes, rights through actions.py;  util: cash, ledger, messages", 9, halo=True)
    d.text(340, d.h - 8, "filled arrow: call;  dashed arrow: return;  opt: only when its condition holds;  loop: repeated",
           9, halo=True)
    return d


AIRCRAFT_PUML = r"""
@startuml aircraft_states
' AirlineSim build 50: UML state machine of an aircraft (to-do 57). Status is the aircraft record's Status field;
' OnOrder is a record in S.orders, not yet in S.aircraft.
skinparam monochrome true
[*] --> OnOrder : order (Fleet page, Spend)
OnOrder --> [*] : cancel / refund
OnOrder --> Owned : delivery month / at the home base
state Owned {
  state "In service" as InService {
    [*] --> Idle
    Idle --> Ground : assign route [at one of its airports]
    Idle --> Blocked : assign route [elsewhere, nothing to fly there on]
    Blocked --> Ground : assign route [at one of its airports]
    Ground --> Flying : depart [ready, outside curfew,\nblock hours left, spacing turn]
    Flying --> Ground : land [arrival time]
    Ground --> Idle : taken off route, route deleted,\nfinite route ended, stop reached
  }
  state Refit
  state c <<choice>>
  InService --> Refit : refit / pay, 1 month
  Refit --> c : refit ends
  c --> Ground : [has a route]
  c --> Idle : [no route]
}
Owned --> [*] : sold / sale value,\nor seized at bankruptcy
@enduml
"""


def aircraft_diagram():
    d = Svg(680, 590, "Aircraft: state machine diagram (build 50)")
    d.initial(30, 30)
    d.state(80, 12, 120, 36, "OnOrder")
    d.arrow([(37, 30), (80, 30)])
    d.text(58, 62, "order", 9.5, halo=True)
    d.text(58, 74, "(Fleet page, Spend)", 9.5, halo=True)
    d.final(300, 30)
    d.arrow([(200, 30), (291, 30)], "cancel / refund")
    # the composite states
    d.rect(16, 96, 648, 390, rx=14, fill=GREY)
    d.text(28, 114, "Owned  (a record in S.aircraft; its Status)", 11.5, "start", bold=True)
    d.line([(16, 122), (664, 122)])
    d.arrow([(140, 48), (140, 96)], lines=["delivery month /", "at the home base"], at=(146, 66), anchor="start")
    d.rect(32, 132, 616, 240, rx=12)
    d.text(44, 149, "In service", 11, "start", bold=True)
    sw, sh = 110, 40
    S_ = {"Idle": (60, 200, sw), "Ground": (300, 200, sw), "Flying": (520, 200, sw), "Blocked": (40, 310, 100),
          "Refit": (200, 400, sw)}
    for n, (x, y, w) in S_.items():
        d.state(x, y, w, sh, n)
    d.initial(115, 168)
    d.arrow([(115, 175), (115, 200)])
    # Idle <-> Ground
    d.arrow([(170, 212), (300, 212)])
    d.lines(235, 186, ["assign route", "[at one of its airports]"], 9.5, halo=True)
    d.arrow([(300, 230), (170, 230)])
    d.lines(235, 252, ["taken off route, route deleted,", "finite route ended, stop reached"], 9.5, halo=True)
    # Ground <-> Flying
    d.arrow([(410, 212), (520, 212)])
    d.lines(465, 162, ["depart [ready,", "outside curfew, block", "hours left, spacing turn]"], 9.5, halo=True)
    d.arrow([(520, 230), (410, 230)])
    d.lines(465, 252, ["land", "[arrival time]"], 9.5, halo=True)
    # Idle -> Blocked -> Ground
    d.arrow([(90, 240), (90, 310)])
    d.lines(96, 284, ["assign route [elsewhere,", "nothing to fly there on]"], 9.5, "start", halo=True)
    d.arrow([(140, 330), (340, 330), (340, 240)])
    d.lines(240, 324, ["assign route [at one of its airports]"], 9.5, halo=True)
    # refit and the choice after it
    d.arrow([(255, 372), (255, 400)])
    d.text(250, 392, "refit / pay, 1 month", 9.5, "end", halo=True)
    d.arrow([(310, 420), (372, 420)], "refit ends", at=(341, 414))
    d.raw_path("M372,420 L380,412 L388,420 L380,428 Z", fill="#fff")
    d.arrow([(380, 412), (380, 240)])
    d.text(384, 300, "[has a route]", 9.5, "start", halo=True)
    d.arrow([(380, 428), (380, 470), (24, 470), (24, 222), (60, 222)])
    d.text(200, 466, "[no route]", 9.5, halo=True)
    # leaving the airline
    d.final(500, 530)
    d.arrow([(500, 486), (500, 521)])
    d.lines(514, 512, ["sold / sale value,", "or seized at bankruptcy"], 9.5, "start", halo=True)
    d.text(340, 575, "rounded box: state;  event [guard] / effect on each arrow;  black dot: start;  ringed dot: end;  "
           "diamond: choice", 9, halo=True)
    return d


# ---------------------------------------------------------------- DoDAF OV-1: high-level operational concept graphic
OV1_PUML = r"""
@startuml ov1
' AirlineSim build 50: DoDAF OV-1, high-level operational concept (to-do 57). An OV-1 is a free-form picture; this
' PlantUML text gives its parts and flows, the SVG in docs/images/arch_ov1.svg draws it.
skinparam monochrome true
actor "Human players\n(browser, one PC)" as Human
actor "Game Admin" as Admin
rectangle "Computer airlines\n(Autopilot, varied)" as Comp
rectangle "The world, 1946-2010\n~120 airports, 11 regions\nreal or shuffled" as World
rectangle "The bank\nlanding rights draft, auctions,\naircraft factory queue, sales" as Bank
actor "Travellers\n(demand by city pair, class)" as Trav
rectangle "Reports, Map, Compare,\nanalysis record, decision log" as Rep
rectangle "Future: Airport simulator (76),\nbatch runs (108), learning agents" as Future
Human --> World : policies and actions
Comp --> World : policy orders
Bank <--> World : rights, aircraft, cash
Trav --> World : buy seats by price,\nfrequency, time
World --> Rep : results
Admin --> Rep : sees every airline
Future ..> World : through interfaces
@enduml
"""


def globe(d, cx, cy, r):
    d.circle(cx, cy, r, fill="#fff")
    for k in (0.35, 0.7):
        d.add('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="none" stroke="%s" stroke-width="0.8"/>' % (
            cx, cy, r * k, r, DARK))
    for k in (-0.5, 0, 0.5):
        y = cy + k * r
        half = math.sqrt(max(0, r * r - (k * r) ** 2))
        d.line([(cx - half, y), (cx + half, y)], sw=0.8)


def ov1_diagram():
    d = Svg(680, 520, "OV-1 High-level operational concept (build 50)")
    # the world in the middle: a globe with airports and routes
    cx, cy = 340, 250
    globe(d, cx, cy, 92)
    pts = [(300, 205), (372, 214), (330, 268), (395, 290), (285, 300), (352, 330), (318, 175)]
    for a, b in ((0, 1), (1, 3), (0, 2), (2, 5), (4, 2), (6, 0)):
        d.line([pts[a], pts[b]], sw=1.6)
    for (x, y) in pts:
        d.circle(x, y, 4.5)
    d.lines(cx, 365, ["The world, 1946-2010", "about 120 airports in 11 regions,", "real or shuffled (build 48)"], 10.5,
            bold=False)
    d.text(cx, 140, "AirlineSim", 13, bold=True)
    # players around it
    d.actor(70, 40, None, 1.0)
    d.actor(98, 40, None, 1.0)
    d.lines(84, 108, ["Human players", "(browser, one PC)"], 10.5)
    d.arrow([(130, 90), (260, 185)], lines=["policies and", "actions"], at=(205, 120))
    d.rect(520, 50, 140, 54, rx=6)
    d.lines(590, 72, ["Computer airlines", "(Autopilot, varied)"], 10.5)
    d.arrow([(540, 104), (420, 185)], lines=["policy orders,", "same rules"], at=(500, 140))
    d.rect(20, 210, 150, 80, rx=6)
    d.lines(95, 230, ["The bank", "landing-rights draft,", "auctions, aircraft", "factory queue, sales"], 10)
    d.arrow([(170, 240), (248, 240)], head="open", tail="open")
    d.lines(209, 226, ["rights,", "aircraft,", "cash"], 9.5)
    # travellers
    for k in range(4):
        d.actor(522 + 22 * k, 222, None, 0.75)
    d.lines(555, 282, ["Travellers", "demand by city pair", "and class, every day"], 10)
    d.arrow([(510, 250), (432, 250)])
    d.lines(506, 228, ["buy seats by price,", "frequency and time"], 9.5, "end", halo=True)
    # outputs and the Game Admin
    d.rect(250, 420, 180, 54, rx=6)
    d.lines(340, 440, ["Reports, Map, Compare,", "analysis, decision log"], 10.5)
    d.arrow([(340, 342 + 52), (340, 420)])
    d.actor(520, 420, "Game Admin", 0.9)
    d.arrow([(505, 447), (430, 447)], "sees every airline", at=(468, 441))
    # the future, dashed
    d.rect(20, 380, 190, 94, rx=6, dash="5 3")
    d.lines(115, 398, ["Planned", "Airport simulator (to-do 76)", "airport sim. interface (58)", "batch runs, learning agents",
                       "(policy phases 4 to 7)"], 10)
    d.arrow([(170, 380), (270, 320)], dash="5 3", lines=["through", "interfaces"], at=(225, 368))
    d.text(340, 510, "solid: in the game today;  dashed: planned.  Arrows show what flows: orders, seats, money, results.",
           9, halo=True)
    return d


# ---------------------------------------------------------------- DoDAF OV-5a: operational activity decomposition tree
OV5A = [
    ("A1 Set up a game", ["players, home base, years", "seed, world (build 48)", "save, load, export"]),
    ("A2 Acquire airports", ["buy rights at the monthly draft", "bid in auctions", "sell a slot by auction"]),
    ("A3 Manage the fleet", ["order, take delivery", "refit, sell, cancel", "replace with newer types"]),
    ("A4 Plan the network", ["create routes, lines", "assign aircraft, space them", "reposition aircraft"]),
    ("A5 Set prices", ["set fares per leg", "optimize, on a schedule", "connecting prices"]),
    ("A6 Carry travellers", ["make demand by city pair", "share it by price, frequency", "board, refund, settle money"]),
    ("A7 Govern by policy", ["write the policy", "run orders daily, propose", "ask, log every decision"]),
    ("A8 Monitor and analyse", ["reports, map, tracking", "Compare, analysis record", "messages, Ask Claude"]),
    ("A9 Enforce the rules", ["costs at month end", "cash below zero, bankruptcy", "fleet limit, fare caps"]),
]
OV5A_PUML = "@startwbs ov5a\n' AirlineSim build 50: DoDAF OV-5a, operational activity decomposition (to-do 57)\n" + \
    "* A0 Run an airline business game\n" + "".join(
        "** %s\n" % n + "".join("*** %s\n" % x for x in xs) for n, xs in OV5A) + "@endwbs\n"


def ov5a_diagram():
    d = Svg(680, 420, "OV-5a Operational activity decomposition (build 50)")
    d.rect(230, 10, 220, 34)
    d.text(340, 32, "A0 Run an airline business game", 12, bold=True)
    w, h, gx, gy = 208, 96, 12, 22
    d.line([(340, 44), (340, 52), (10, 52), (10, 70 + 2 * (h + gy) - 11)])
    for k, (n, xs) in enumerate(OV5A):
        col, row = k % 3, k // 3
        x, y = 22 + col * (w + gx), 70 + row * (h + gy)
        if col == 0:
            d.line([(10, y - 11), (x + 2 * (w + gx) + w / 2, y - 11)])
        d.line([(x + w / 2, y - 11), (x + w / 2, y)])
        d.rect(x, y, w, h)
        d.text(x + 10, y + 18, n, 11.5, "start", bold=True)
        d.line([(x, y + 26), (x + w, y + 26)])
        for j, t in enumerate(xs):
            d.text(x + 12, y + 44 + 17 * j, "%s.%d  %s" % (n.split()[0], j + 1, t), 10, "start")
    d.h = 432
    d.text(340, 424, "Every box is a part of A0 (the lines join them to it); the lines inside a box are its sub-activities.",
           9, halo=True)
    return d


# ---------------------------------------------------------------- DoDAF OV-5b: operational activity model (flows)
OV5B_PUML = r"""
@startuml ov5b
' AirlineSim build 50: DoDAF OV-5b, operational activities and the resources that flow between them (to-do 57).
skinparam monochrome true
rectangle "The bank\n(external)" as Bank
rectangle "Travellers\n(external)" as Trav
rectangle "A2 Acquire airports" as A2
rectangle "A3 Manage the fleet" as A3
rectangle "A4 Plan the network" as A4
rectangle "A5 Set prices" as A5
rectangle "A6 Carry travellers" as A6
rectangle "A7 Govern by policy" as A7
rectangle "A8 Monitor and analyse" as A8
rectangle "A9 Enforce the rules" as A9
rectangle "A1 Set up a game\n(starts all the others)" as A1
A2 -[hidden]right- A7
Bank --> A2 : landing rights at the draft price
Bank --> A3 : aircraft, delivery month
A7 --> A2 : rights orders
A7 --> A3 : fleet orders
A7 --> A5 : re-price
A8 --> A7 : outlook, reports, log
A2 --> A4 : usable airports
A3 --> A4 : aircraft
A4 --> A6 : departures with seats
A5 --> A6 : fares
Trav --> A6 : demand
A6 --> A9 : cash (revenue, costs)
A6 --> A8 : loads, revenue, turned away
@enduml
"""


def ov5b_diagram():
    d = Svg(680, 480, "OV-5b Operational activity model (build 50)")
    C = [20, 250, 480]
    R = [30, 150, 270, 380]
    w, h = 180, 44

    def act(c, r, rows, ext=False):
        x, y = C[c], R[r]
        d.rect(x, y, w, h, rx=0 if ext else 10, dash="5 3" if ext else None)
        d.lines(x + w / 2, y + (18 if len(rows) == 2 else 26), rows, 11, bold=not ext)
    act(0, 1, ["The bank", "(outside the airlines)"], True)
    act(1, 0, ["A7 Govern by policy"])
    act(2, 0, ["A8 Monitor and analyse"])
    act(0, 0, ["A2 Acquire airports"])
    act(1, 1, ["A3 Manage the fleet"])
    act(2, 1, ["A5 Set prices"])
    act(1, 2, ["A4 Plan the network"])
    act(2, 2, ["A9 Enforce the rules"])
    act(0, 3, ["Travellers", "(outside the airlines)"], True)
    act(1, 3, ["A6 Carry travellers"])
    act(2, 3, ["A1 Set up a game", "(starts all the others)"])

    def lab(x, y, rows, anchor="start"):
        d.lines(x, y, rows, 9.5, anchor, halo=True)
    d.arrow([(110, 150), (110, 74)])
    lab(116, 104, ["landing rights", "at the draft price"])
    d.arrow([(200, 172), (250, 172)])
    lab(225, 140, ["aircraft,", "delivery", "month"], "middle")
    d.arrow([(250, 52), (200, 52)])
    lab(225, 26, ["rights", "orders"], "middle")
    d.arrow([(340, 74), (340, 150)])
    lab(346, 104, ["fleet orders"])
    d.arrow([(430, 64), (465, 64), (465, 172), (480, 172)])
    lab(469, 120, ["re-price"])
    d.arrow([(480, 46), (430, 46)])
    lab(455, 26, ["outlook,", "reports, log"], "middle")
    d.arrow([(20, 62), (8, 62), (8, 292), (250, 292)])
    lab(130, 286, ["usable airports"], "middle")
    d.arrow([(340, 194), (340, 270)])
    lab(346, 236, ["aircraft"])
    d.arrow([(340, 314), (340, 380)])
    lab(346, 346, ["departures", "with seats"])
    d.arrow([(500, 194), (500, 236), (450, 236), (450, 396), (430, 396)])
    lab(504, 226, ["fares"])
    d.arrow([(200, 402), (250, 402)])
    lab(225, 396, ["demand"], "middle")
    d.arrow([(430, 412), (468, 412), (468, 340), (560, 340), (560, 314)])
    lab(566, 336, ["cash: revenue,", "costs"])
    d.arrow([(340, 424), (340, 446), (670, 446), (670, 40), (660, 40)])
    lab(500, 442, ["loads, revenue, travellers turned away"], "middle")
    d.text(340, 472, "rounded box: activity;  dashed box: outside the game's airlines;  arrow: what one activity gives "
           "another", 9, halo=True)
    return d


# ---------------------------------------------------------------- DoDAF OV-6c: operational event trace (one month)
OV6C_PUML = r"""
@startuml ov6c
' AirlineSim build 50: DoDAF OV-6c, operational event-trace description of one month (to-do 57).
skinparam monochrome true
participant "Game clock" as Clock
participant "Human airline" as Human
participant "Computer airline" as Comp
participant "The bank" as Bank
participant "Travellers" as Trav
Clock -> Bank : 1st: draw this month's draft order (seed)
loop each airline in that order
  Bank -> Human : your turn: one airport
  Human -> Bank : buy rights (a list, a policy, or by hand)
  Bank -> Comp : your turn
  Comp -> Bank : buy rights (Expand by range)
end
Bank -> Human : aircraft due this month delivered at the home base
Bank -> Human : month's ownership costs charged
loop every day
  Human -> Trav : departures: seats and fares
  Comp -> Trav : departures: seats and fares
  Trav -> Human : tickets bought (price, frequency, time)
  Trav -> Comp : tickets bought
  Human -> Bank : queued actions (end of the day): orders, routes, prices
  Comp -> Bank : policy orders: aircraft, routes, prices
end
Clock -> Human : month ends: statement, scheduled re-pricing
alt cash below zero for 3 months
  Bank -> Human : bankrupt: aircraft seized, rights auctioned
  Bank -> Comp : auction: bid for the slots
end
@enduml
"""


def ov6c_diagram():
    d = Svg(680, 560, "OV-6c Operational event trace: one month (build 50)")
    names = ["Game clock", "Human airline", "Computer airline", "The bank", "Travellers"]
    xs = [60, 190, 330, 470, 610]
    q = Seq(d, names, xs)
    q.msg(0, 3, "1st: draw the month's draft order (seed)")
    q.open("loop", "each airline, in that order", 120, 664)
    q.msg(3, 1, "your turn: one airport")
    q.msg(1, 3, "buy rights: a list, a policy, or by hand")
    q.msg(3, 2, "your turn")
    q.msg(2, 3, "buy rights (Expand by range)")
    q.close()
    q.msg(3, 1, "aircraft due this month, at the home base")
    q.msg(3, 1, "the month's ownership costs")
    q.open("loop", "every day of the month", 120, 664)
    q.msg(1, 4, "departures: seats and fares")
    q.msg(2, 4, "departures: seats and fares")
    q.msg(4, 1, "tickets (by price, frequency, time)")
    q.msg(4, 2, "tickets")
    q.msg(1, 3, "queued actions, at the day's end")
    q.msg(2, 3, "policy orders: aircraft, routes, prices")
    q.close()
    q.msg(0, 1, "month ends: statement, scheduled re-pricing")
    q.open("alt", "cash below zero for 3 months", 120, 664)
    q.msg(3, 1, "bankrupt: aircraft seized, slots freed")
    q.msg(3, 2, "auction: bid for the freed slots")
    q.close()
    d.h = q.finish() + 18
    d.text(340, d.h - 6, "One month as the players see it: each arrow is a message or a hand-over between performers.", 9,
           halo=True)
    return d


# ---------------------------------------------------------------- DoDAF SV-1: systems interface description
SV1_PUML = r"""
@startuml sv1
' AirlineSim build 50: DoDAF SV-1, systems and their interfaces (to-do 57). Dashed: planned.
skinparam monochrome true
node "Player's PC (Windows with WSL, or Ubuntu)" {
  component "Web browser" as Browser
  node "python3 run.py (main process, one per airline a week)" {
    component "Web server\nweb.py, threads + one lock" as Web
    component "Reports and analysis" as Rep
    component "Game engine\nsimulation, operations, market" as Eng
    component "Policy engine" as Pol
    component "Persistence\nsaveload, data, util" as Per
    component "Airline processes\n(weekly split, build 50)" as Workers
  }
  database "File system\ndata/, saves/, policies/,\nexports/, AirlineSim_log.txt" as Files
}
component "Claude app or claude.ai" as Claude
component "Airport simulator\n(planned, to-do 76)" as Airport #line.dashed
component "Batch runner\n(planned, HPC)" as Batch #line.dashed
Browser <--> Web : I1 HTTP on localhost:8000
Web --> Eng : I2 Python calls (public API, clock)
Web --> Rep : I3 Python calls (reports)
Eng <--> Pol : I4 daily orders / queued actions
Per <--> Files : I5 JSON and text files
Files --> Claude : I6 game summary file, dragged in by the player
Eng --> Workers : I7 shares of travellers out / each airline's records back
Eng ..> Airport : I8 airport interface (to-do 58)
Batch ..> Eng : I9 headless games
@enduml
"""


def sv1_diagram():
    d = Svg(680, 500, "SV-1 Systems interface description (build 50)")
    d.rect(10, 10, 552, 470, fill=GREY)
    d.text(20, 28, "«node» Player's PC (Windows with WSL, or Ubuntu)", 11, "start", bold=True)
    d.component(24, 70, 140, 46, "Web browser")
    d.rect(180, 40, 372, 300, fill="#fff", dash=None)
    d.text(190, 57, "«node» python3 run.py  (+ one process per airline a week)", 11, "start", bold=True)
    cw = 160
    X = [192, 380]

    def sysbox(x, y, rows, dash=None):
        d.rect(x, y, cw, 52, dash=dash)
        d.lines(x + cw / 2, y + 20, rows, 10.5 if len(rows) < 3 else 10)
    sysbox(X[0], 72, ["Web server", "web.py: threads, one lock"])
    sysbox(X[1], 72, ["Reports and analysis", "reports, analysis"])
    sysbox(X[0], 172, ["Game engine", "simulation, operations,", "market"])
    sysbox(X[1], 172, ["Policy engine", "policy, policyrights,", "policyfleet, routeplan"])
    sysbox(X[0], 268, ["Persistence", "saveload, data, util"])
    sysbox(X[1], 268, ["Airline processes", "weekly split (build 50)"])
    d.database(24, 378, 300, 86, ["File system", "data/*.json, saves/*.json, policies/*.txt,", "exports/, AirlineSim_log.txt"])

    def lab(x, y, t, anchor="middle"):
        d.text(x, y, t, 9.5, anchor, halo=True)
    d.arrow([(164, 93), (192, 93)], head="open", tail="open")
    lab(178, 136, "I1 HTTP")
    lab(178, 148, "localhost:8000")
    d.arrow([(272, 124), (272, 172)])
    lab(276, 152, "I2 calls", "start")
    d.arrow([(352, 98), (380, 98)])
    lab(366, 90, "I3")
    d.arrow([(352, 198), (380, 198)], head="open", tail="open")
    lab(366, 190, "I4")
    d.arrow([(272, 268), (272, 224)], head="open", tail="open")
    lab(276, 250, "state", "start")
    d.arrow([(240, 320), (240, 378)], head="open", tail="open")
    lab(244, 356, "I5 JSON, text files", "start")
    d.arrow([(352, 222), (366, 222), (366, 290), (380, 290)], head="open", tail="open")
    lab(400, 252, "I7 shares, records", "start")
    # outside the PC
    d.rect(576, 380, 96, 60, rx=6)
    d.lines(624, 402, ["Claude app", "or claude.ai"], 10.5)
    d.arrow([(324, 420), (576, 420)])
    lab(450, 412, "I6 game summary file (exports/),")
    lab(450, 434, "dragged into a message by the player")
    d.rect(576, 172, 96, 70, rx=6, dash="5 3")
    d.lines(624, 192, ["Airport", "simulator", "(to-do 76)"], 10.5)
    d.arrow([(552, 207), (576, 207)], dash="5 3", head="open", tail="open")
    d.lines(614, 260, ["I8 airport", "interface (58)"], 9.5)
    d.rect(576, 60, 96, 60, rx=6, dash="5 3")
    d.lines(624, 82, ["Batch runner", "(planned, HPC)"], 10.5)
    d.arrow([(576, 100), (552, 100)], dash="5 3")
    d.lines(614, 138, ["I9 headless", "games"], 9.5)
    d.text(340, 494, "solid: built;  dashed: planned.  I1 to I9 are listed with their contents in the SV-1 table.", 9,
           halo=True)
    return d


# ---------------------------------------------------------------- DoDAF SV-10b: more state machines
SV10B_PUML = r"""
@startuml sv10b
' AirlineSim build 50: DoDAF SV-10b, state machines of landing rights, an airline's cash and an auction (to-do 57).
skinparam monochrome true
state "Landing rights" as LR {
  [*] --> Queued : buy at the draft turn (or by hand on the 1st)
  Queued --> [*] : refused at the turn [slot taken, no cash]
  Queued --> Pending : bought / price paid
  Pending --> Usable : Effective date reached
  Usable --> OnAuction : put up for auction by the holder
  OnAuction --> [*] : sold to the winner or the bank
  Usable --> [*] : freed at bankruptcy
}
state "An airline's cash" as Cash {
  [*] --> InTheBlack
  InTheBlack --> InTheRed : cash < 0 / warning to all, deadline in 3 months
  InTheRed --> InTheBlack : cash >= 0
  InTheRed --> Bankrupt : deadline reached, cash < 0 / aircraft seized, rights freed
  Bankrupt --> [*]
}
state "Auction" as Auc {
  [*] --> Open : slot put up (seller or bankruptcy)
  Open --> Open : bid / pass
  Open --> Closed : closing day / highest bid wins, else the bank
  Closed --> [*]
}
@enduml
"""


def sv10b_diagram():
    d = Svg(680, 470, "SV-10b State machines: landing rights, cash, auction (build 50)")
    sw, sh = 104, 34

    def st(x, y, n, w=sw):
        d.state(x, y, w, sh, n)

    def lab(x, y, rows, anchor="middle"):
        d.lines(x, y, rows, 9.5, anchor, halo=True)
    # landing rights, top
    d.rect(10, 10, 660, 196, rx=12, fill=GREY)
    d.text(22, 28, "Landing rights (S.rights; a queued purchase in S.queue)", 11.5, "start", bold=True)
    d.initial(36, 100)
    st(80, 83, "Queued")
    st(250, 83, "Pending")
    st(410, 83, "Usable")
    st(560, 83, "OnAuction", 96)
    d.arrow([(43, 100), (80, 100)])
    lab(60, 72, ["buy at the", "draft turn"])
    d.arrow([(184, 100), (250, 100)])
    lab(217, 78, ["bought /", "price paid"])
    d.arrow([(354, 100), (410, 100)])
    lab(382, 70, ["Effective", "date", "reached"])
    d.arrow([(514, 100), (560, 100)])
    lab(537, 70, ["put up", "for", "auction"])
    d.final(132, 176)
    d.arrow([(132, 117), (132, 167)])
    lab(138, 148, ["refused at the turn [slot taken, no cash]"], "start")
    d.final(608, 176)
    d.arrow([(608, 117), (608, 167)])
    lab(602, 148, ["sold to the winner", "or the bank"], "end")
    d.final(462, 176)
    d.arrow([(462, 117), (462, 167)])
    lab(448, 160, ["freed at", "bankruptcy"], "end")
    # an airline's cash, bottom left
    d.rect(10, 220, 380, 236, rx=12, fill=GREY)
    d.text(22, 238, "An airline's cash (player record)", 11.5, "start", bold=True)
    d.initial(36, 290)
    st(70, 273, "InTheBlack")
    st(260, 273, "InTheRed")
    st(260, 380, "Bankrupt")
    d.arrow([(43, 290), (70, 290)])
    d.arrow([(174, 282), (260, 282)])
    lab(217, 258, ["cash < 0 / warning,", "deadline in 3 months"])
    d.arrow([(260, 300), (174, 300)])
    lab(217, 322, ["cash >= 0"])
    d.arrow([(312, 307), (312, 380)])
    lab(306, 340, ["deadline reached,", "cash < 0 / aircraft", "seized, rights freed"], "end")
    d.final(150, 397)
    d.arrow([(260, 397), (159, 397)])
    # an auction, bottom right
    d.rect(400, 220, 270, 236, rx=12, fill=GREY)
    d.text(412, 238, "Auction (S.auctions)", 11.5, "start", bold=True)
    d.initial(426, 290)
    st(470, 273, "Open")
    st(470, 380, "Closed")
    d.arrow([(433, 290), (470, 290)])
    lab(420, 270, ["slot put up"], "start")
    d.arrow([(574, 282), (604, 282), (604, 300), (574, 300)])
    lab(608, 295, ["bid / pass"], "start")
    d.arrow([(522, 307), (522, 380)])
    lab(528, 334, ["closing day /", "highest bid wins,", "else the bank"], "start")
    d.final(440, 397)
    d.arrow([(470, 397), (449, 397)])
    return d


# ---------------------------------------------------------------- DoDAF SV-10c: a purchase from click to effect
SV10C_PUML = r"""
@startuml sv10c
' AirlineSim build 50: DoDAF SV-10c, a player's purchase from the click to its effect (to-do 57).
skinparam monochrome true
actor Player
participant "Web browser" as B
participant "web.py" as W
participant "actions / fleet" as F
participant "simulation" as Sim
participant "util" as U
Player -> B : click Order (key R)
B -> W : POST /action do=buy_aircraft
W -> F : buy_aircraft(p, type, split)
F -> F : checks: cash after today's queued purchases,\nfleet limit, warning before an order
F --> W : "Queued: ..." or "Rejected: ... how to fix"
W --> B : 303 redirect, status line
B -> W : GET /fleet
W --> B : page (the order shows as queued)
Player -> B : Next day (key D)
B -> W : POST /action do=advance
W -> Sim : advance_with_stops(1)
Sim -> F : process_queue() at the end of the day
F -> U : adjust_cash(-price), order record
Sim --> W : stop reasons, if any
W --> B : 303 redirect, new date
note over W, Sim : Each request holds one lock. Since build 49 (to-do 108) a run plays in a thread of its own\nand lets go of the lock between days: pages show the last finished day; Stop; changing buttons wait.
@enduml
"""


def sv10c_diagram():
    d = Svg(680, 520, "SV-10c A purchase from the click to its effect (build 50)")
    names = ["Player", "Web browser", "web.py", "actions /\nfleet", "simulation", "util"]
    xs = [40, 140, 260, 390, 510, 620]
    q = Seq(d, names, xs)
    q.msg(0, 1, "click Order (key R)")
    q.msg(1, 2, "POST /action do=buy_aircraft")
    q.msg(2, 3, "buy_aircraft(p, type, split)")
    q.msg(3, 3, "checks: cash after today's queue,")
    d.text(q.xs[3] + 30, q.y - 16, "fleet limit, order warning", 9.5, "start", halo=True)
    q.y += 6
    q.msg(3, 2, "\"Queued: ...\" or \"Rejected: ... how to fix\"", ret=True)
    q.msg(2, 1, "303 redirect, status line", ret=True)
    q.msg(1, 2, "GET /fleet")
    q.msg(2, 1, "page: the order shows as queued", ret=True)
    q.msg(0, 1, "Next day (key D)")
    q.msg(1, 2, "POST /action do=advance")
    q.msg(2, 4, "advance_with_stops(1)")
    q.msg(4, 3, "process_queue(), end of the day")
    q.msg(3, 5, "adjust_cash(-price), order record")
    q.msg(4, 2, "stop reasons, if any", ret=True)
    q.msg(2, 1, "303 redirect, the new date", ret=True)
    y = q.y + 4
    d.note(150, y, 520, 48, ["Each request holds one lock (web.LOCK). Since build 49 (to-do 108) a run plays in a thread",
                             "of its own and lets go of the lock between days, so pages show the last finished day;",
                             "Stop ends the run at the end of the current day; changing buttons wait for the end."])
    q.y = y + 54
    d.h = q.finish(4) + 6
    return d


def main():
    write("component", component_diagram(), COMPONENT_PUML)
    write("data_model", data_diagram(), DATA_PUML)
    write("day_sequence", day_diagram(), DAY_PUML)
    write("aircraft_states", aircraft_diagram(), AIRCRAFT_PUML)
    write("ov1", ov1_diagram(), OV1_PUML)
    write("ov5a", ov5a_diagram(), OV5A_PUML)
    write("ov5b", ov5b_diagram(), OV5B_PUML)
    write("ov6c", ov6c_diagram(), OV6C_PUML)
    write("sv1", sv1_diagram(), SV1_PUML)
    write("sv10b", sv10b_diagram(), SV10B_PUML)
    write("sv10c", sv10c_diagram(), SV10C_PUML)


if __name__ == "__main__":
    main()

"""Who writes which part of the game state (build 38, to-do 59).

The game keeps everything on one object S (state.py). Each part has owners: the modules allowed to change it,
listed in state.WRITERS. This file wraps every part of S in containers that note the module making each change,
plays a game that uses every action, and reports any change made by a module the table does not list.

Use:  record() starts noting, writes() gives {(part, field): {module, ...}}, stop() ends it.
A "field" is the key changed inside one record (an aircraft's "Route", a player's "Cash"); "(record)" means a
record added or removed; "*" means a part that is a plain list or table.
"""
import os
import sys

from airlinesim.state import S, GameState, STATE_PARTS

HERE = os.path.abspath(__file__)
_SKIP = (HERE, os.path.join(os.path.dirname(HERE), "ownership.py"))
# parts that are tables of records (a change two levels down names the record's field)
RECORD_PARTS = {"players", "rights", "aircraft", "routes", "auctions", "orders"}
# parts that are one table of named entries (a change anywhere under an entry names the entry)
FIELD_PARTS = {"clock", "economy", "counters", "locks"}
PARTS = STATE_PARTS + ["locks"]
_on = False
_writes = {}


def _caller():
    f = sys._getframe(2)
    while f is not None and os.path.abspath(f.f_code.co_filename) in _SKIP:
        f = f.f_back
    if f is None:
        return "?"
    name = f.f_globals.get("__name__", "?")
    return name.split(".")[-1] if name.startswith("airlinesim") else "(test) " + name


def _note(part, field):
    if _on:
        _writes.setdefault((part, field), set()).add(_caller())


def _wrap(v, part, depth, field):
    if isinstance(v, (TDict, TList)) and v._part == part:
        return v
    if isinstance(v, dict):
        return TDict(part, depth, field, v)
    if isinstance(v, list):
        return TList(part, depth, field, v)
    return v


class TDict(dict):
    def __init__(self, part, depth, field, src):
        dict.__init__(self)
        self._part, self._depth, self._field = part, depth, field
        for k, v in src.items():
            dict.__setitem__(self, k, self._child(k, v))

    def _child(self, k, v):
        if self._part in RECORD_PARTS:
            f = k if self._depth == 1 else self._field
        elif self._part in FIELD_PARTS:
            f = k if self._depth == 0 else self._field
        else:
            f = "*"
        return _wrap(v, self._part, self._depth + 1, f)

    def _where(self, k):
        if self._part in FIELD_PARTS:
            return k if self._depth == 0 else self._field
        if self._part not in RECORD_PARTS:
            return "*"
        return "(record)" if self._depth == 0 else (k if self._depth == 1 else self._field)

    def __setitem__(self, k, v):
        _note(self._part, self._where(k))
        dict.__setitem__(self, k, self._child(k, v))

    def __delitem__(self, k):
        _note(self._part, self._where(k))
        dict.__delitem__(self, k)

    def pop(self, k, *d):
        if k in self:
            _note(self._part, self._where(k))
        return dict.pop(self, k, *d)

    def setdefault(self, k, d=None):
        if k not in self:
            self[k] = d
        return dict.__getitem__(self, k)

    def update(self, *a, **kw):
        for k, v in dict(*a, **kw).items():
            self[k] = v

    def clear(self):
        _note(self._part, "(record)" if self._depth == 0 and self._part in RECORD_PARTS else self._where(None))
        dict.clear(self)

    def popitem(self):
        _note(self._part, self._where(None))
        return dict.popitem(self)

    def __deepcopy__(self, memo):
        import copy
        return {k: copy.deepcopy(v, memo) for k, v in self.items()}


class TList(list):
    def __init__(self, part, depth, field, src):
        list.__init__(self, [_wrap(v, part, depth + 1, field) for v in src])
        self._part, self._depth, self._field = part, depth, field

    def _n(self):
        _note(self._part, self._field)


def _mutator(name):
    base = getattr(list, name)

    def f(self, *a, **kw):
        self._n()
        return base(self, *a, **kw)
    return f


for _m in ("append", "extend", "insert", "pop", "remove", "clear", "sort", "reverse", "__setitem__", "__delitem__",
           "__iadd__", "__imul__"):
    setattr(TList, _m, _mutator(_m))
TList.__deepcopy__ = lambda self, memo: [__import__("copy").deepcopy(v, memo) for v in self]


class TrackedState(GameState):
    def __setattr__(self, name, value):
        if name in PARTS:
            if _on:
                _writes.setdefault((name, "(whole part)"), set()).add(_caller())
            value = _wrap(value, name, 0, "(record)" if name in RECORD_PARTS else "*")
        object.__setattr__(self, name, value)


def record():
    """wrap the parts of S as they are now and start noting writes"""
    global _on
    _writes.clear()
    S.__class__ = TrackedState
    for name in PARTS:
        setattr(S, name, getattr(S, name))
    _on = True


def stop():
    """stop noting and give S back its plain dicts and lists"""
    import copy
    global _on
    _on = False
    S.__class__ = GameState
    for name in PARTS:
        setattr(S, name, copy.deepcopy(getattr(S, name)))


def writes():
    return {k: set(v) for k, v in _writes.items()}


def violations():
    """changes made by a module state.WRITERS does not allow; the tests' own changes are not counted"""
    from airlinesim.state import writers_of
    out = []
    for (part, field), mods in sorted(writes().items()):
        bad = sorted(m for m in mods if m not in writers_of(part, field) and not m.startswith("(test)"))
        if bad:
            out.append("%s.%s written by %s" % (part, field, ", ".join(bad)))
    return out


def play(save_dir):
    """a 14-month game from a new start that uses every kind of action: the human airline P1 buys rights and
    aircraft, cancels an order, renames, spaces and prices a route, sets a price schedule and connecting fares, opens a
    three-airport route, refits and sells an aircraft, deletes a route and sells a slot; its policy routes and re-prices;
    the computers play as usual; the game is saved and loaded; and one computer airline goes bankrupt. Gives the
    status lines the actions returned"""
    import airlinesim as G
    from airlinesim import actions as A, policy as POL, util as U, auctions as AU
    record()
    G.new_game()
    P = "P1"
    POL.set_policy_text(P, "name = Fast growth\nRouteIdle act ferry=on ferry_margin=0.2 min_profit=0\nReprice act\n"
                           "Spacing act min_aircraft=2\n")
    out = []
    for m in range(14):
        for c in ["NYC", "CHI", "PHL", "DTT", "BOS", "WAS", "PIT", "MIA", "DFW", "HOU", "YTO", "LAX"]:
            if A.purchasable_q(P, c):
                out.append(A.buy_landing_rights(P, c))
                break
        if m in (0, 2, 3, 4):
            out.append(A.buy_aircraft(P, "DC-3"))
        if m == 4 and A.orders_of(P):
            out.append(A.cancel_order(P, A.orders_of(P)[-1]["Id"]))
        if m == 5:
            r = A.routes_of(P)[0]
            out += [A.rename_route(P, r["Id"], "Test name"), A.set_route_spacing(P, r["Id"], True),
                    A.set_route_prices(P, r["Id"], r["Prices"]), A.optimize_route_prices(P, r["Id"]),
                    A.set_optimization_schedule(P, 2)]
            held = [c for c in A.effective_airports(P) if c != U.home_base()]
            out.append(str(A.queue_create_route(P, [U.home_base(), held[0], held[1]], "Periodic", "Three stop")))
            out.append(A.set_connection_prices(P, {}))
            A.remember_choice(P, "LastType", "DC-3")
        if m == 7:
            out += [A.refit_aircraft(P, A.aircraft_of(P)[-1]["Id"], [10, 30, 60]), A.set_player_name(P, "Test Air"),
                    A.set_default_split(P, [10, 30, 60])]
        if m == 9:
            out.append(A.sell_aircraft(P, A.aircraft_of(P)[-1]["Id"]))
            out += [A.delete_route(P, r["Id"]) for r in A.routes_of(P) if r["Name"] == "Three stop"]
        if m == 10:
            unused = [c for c in A.effective_airports(P)
                      if c != U.home_base() and not any(c in r["Airports"] for r in A.routes_of(P))]
            if unused:
                out.append(A.sell_landing_slot(P, unused[0]))
        if m == 11:
            out.append(G.save_game("ownership", save_dir))
            out.append(G.load_game("ownership", save_dir))
            AU.declare_bankrupt("P3")
            out.append(A.set_player_type("P2", "Human"))
        G.advance_to_next_month()
    stop()
    return [str(x) for x in out]


def direct_writes():
    """{part: {module, ...}}: the modules whose source assigns to S.<part> (or something inside it), deletes from it or
    calls a changing method on it, without going through a variable (those show up in play())"""
    import ast
    import glob
    from airlinesim.state import ROOT
    found = {}

    def root(n):
        while isinstance(n, (ast.Subscript, ast.Attribute)):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "S":
                return n.attr if n.attr in PARTS else None
            n = n.value
        return None
    for f in sorted(glob.glob(os.path.join(ROOT, "airlinesim", "*.py"))):
        mod = os.path.basename(f)[:-3]
        for nd in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            targets = []
            if isinstance(nd, ast.Assign):
                targets = nd.targets
            elif isinstance(nd, (ast.AugAssign, ast.AnnAssign)):
                targets = [nd.target]
            elif isinstance(nd, ast.Delete):
                targets = nd.targets
            elif isinstance(nd, ast.Call) and isinstance(nd.func, ast.Attribute) and nd.func.attr in (
                    "append", "extend", "insert", "pop", "remove", "clear", "update", "setdefault", "sort", "popitem"):
                targets = [nd.func.value]
            for t in targets:
                part = root(t)
                if part:
                    found.setdefault(part, set()).add(mod)
    return found

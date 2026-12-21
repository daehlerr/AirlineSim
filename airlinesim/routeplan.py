"""routeplan.py -- the route search of the policy (build 39, policy phase 3: to-do 49, 70 and 71).

Pure calculation: it reads the game and changes nothing; policy.py acts on what it finds.

  Repositioning flights (71)  the cheapest way for an aircraft to reach a route it cannot join where it stands: any number
                              of legs (a route has at most 8 airports, so at most 7), each within the aircraft's range,
                              through airports where the airline holds usable landing rights. The search is Dijkstra's
                              shortest path on flying cost plus departure fees, so it is quick (about 90 airports).
  Lines (49)                  routes of 2 to 5 stops flown out and back (A-X-B is the repeating route A-X-B-X), built
                              greedily: start from a strong pair of ends and insert, one at a time, the stop that adds most
                              to the projected monthly profit of one aircraft, while any adds; every leg within range and
                              the whole line at most MaxCircuity times the direct distance between its ends. This is not a
                              traveling salesman search: each line is short, the candidates are few, and the work is
                              counted, so the search stops at its budget and keeps the best found.
"""
import heapq

from .util import distance, current_year
from . import data as D
from . import actions as A
from .xmath import psum as sum    # to-do 452: the game's own mathematics and adding up

MAX_AIRPORTS = 8          # a route has at most 8 airports (routes.route_problems)
MAX_LINE_STOPS = 5        # a line of 5 stops is a repeating route of 8 airports


# ---------- repositioning flights (to-do 71) ----------
def leg_cost(typ, a, b, yr=None):
    """flying cost and departure fee of one leg a-b"""
    yr = current_year() if yr is None else yr
    return D.block_hours(typ, distance(a, b)) * D.hourly_cost(typ, yr) + D.departure_cost(typ, yr)


def flight_days(typ, path):
    """days a repositioning flight takes: block hours plus a turnaround at each stop, at most MaxBlockHoursPerDay a day"""
    if len(path) < 2:
        return 0.0
    from .util import cfg
    hrs = sum(D.block_hours(typ, distance(a, b)) for a, b in zip(path, path[1:]))
    turns = (len(path) - 2) * cfg("Aircraft", "TurnaroundHours")
    per_day = min(24.0, float(D.ops_cfg()["MaxBlockHoursPerDay"]))
    return (hrs + turns) / max(1.0, per_day)


class Tree:
    """cheapest repositioning flights from one airport to every airport the airline can use"""
    def __init__(self, p, typ, frm, nodes=None):
        self.frm = frm
        self.typ = typ
        rng = D.aircraft_type(typ)["Range"]
        nodes = list(nodes if nodes is not None else A.effective_airports(p))
        if frm not in nodes:
            nodes.append(frm)
        yr = current_year()
        self.cost = {frm: 0.0}
        self.prev = {frm: None}
        self.legs = {frm: 0}
        done = set()
        heap = [(0.0, frm)]
        while heap:
            c, x = heapq.heappop(heap)
            if x in done:
                continue
            done.add(x)
            if self.legs[x] >= MAX_AIRPORTS - 1:
                continue
            for y in nodes:
                if y in done or y == x or distance(x, y) > rng:
                    continue
                cy = c + leg_cost(typ, x, y, yr)
                if cy < self.cost.get(y, 1e300) - 1e-9:
                    self.cost[y] = cy
                    self.prev[y] = x
                    self.legs[y] = self.legs[x] + 1
                    heapq.heappush(heap, (cy, y))

    def path(self, x):
        if x not in self.cost:
            return None
        out = [x]
        while self.prev[out[-1]] is not None:
            out.append(self.prev[out[-1]])
        return list(reversed(out))

    def join(self, stops):
        """(airport, path, cost) of the cheapest way onto a route through `stops`, or None. The cheapest stop's path
        passes through no other stop of the route (that one would be cheaper), so the aircraft joins where it ends."""
        if self.frm in stops:
            return self.frm, [self.frm], 0.0
        best = None
        for s in stops:
            if s in self.cost and (best is None or self.cost[s] < self.cost[best] - 1e-9):
                best = s
        if best is None:
            return None
        return best, self.path(best), self.cost[best]


# ---------- lines (to-do 49) ----------
def line_stops(line):
    """the repeating route that flies a line out and back: A-X-Y-B -> A-X-Y-B-Y-X"""
    return list(line) + list(reversed(line[1:-1]))


def line_miles(line):
    return sum(distance(a, b) for a, b in zip(line, line[1:]))


def line_ok(line, rng, circ):
    if len(line) < 2 or len(set(line)) != len(line):
        return False
    if any(distance(a, b) > rng for a, b in zip(line, line[1:])):
        return False
    return len(line) == 2 or line_miles(line) <= circ * distance(line[0], line[-1]) + 1e-9


def shortest_line(a, b, nodes, rng, max_stops=MAX_LINE_STOPS):
    """the line from a to b with the fewest miles through `nodes`, each leg within range, or None (for ends further apart
    than one leg)"""
    dist = {a: 0.0}
    prev = {a: None}
    stops = {a: 1}
    done = set()
    heap = [(0.0, a)]
    while heap:
        d, x = heapq.heappop(heap)
        if x in done:
            continue
        done.add(x)
        if x == b:
            break
        if stops[x] >= max_stops:
            continue
        for y in nodes:
            if y in done or y == x or distance(x, y) > rng:
                continue
            dy = d + distance(x, y)
            if dy < dist.get(y, 1e300) - 1e-9:
                dist[y] = dy
                prev[y] = x
                stops[y] = stops[x] + 1
                heapq.heappush(heap, (dy, y))
    if b not in prev:
        return None
    out = [b]
    while prev[out[-1]] is not None:
        out.append(prev[out[-1]])
    return list(reversed(out))


class Budget:
    """counts route projections; the search stops when it has used them up"""
    def __init__(self, n):
        self.left = n

    def spend(self, k=1):
        self.left -= k
        return self.left >= 0


def improve_line(line, nodes, rng, circ, value, budget, max_stops=MAX_LINE_STOPS, margin=0.01):
    """greedy insertion: add, one at a time, the stop that raises value(line) most (by more than `margin` of its value),
    while any does and the line has fewer than max_stops stops. value(line) is the projected monthly profit of one
    aircraft on the line flown out and back. Gives (line, value)."""
    best_v = value(line)
    while len(line) < max_stops and budget.left > 0:
        room = circ * distance(line[0], line[-1]) - line_miles(line) if len(line) > 2 else None
        cands = []
        for i in range(len(line) - 1):
            u, v = line[i], line[i + 1]
            duv = distance(u, v)
            for x in nodes:
                if x in line or distance(u, x) > rng or distance(x, v) > rng:
                    continue
                detour = distance(u, x) + distance(x, v) - duv
                lim = room if room is not None else circ * distance(line[0], line[-1]) - duv
                if detour > lim + 1e-9:
                    continue
                cands.append((detour, i, x))
        # the nearest detours first, so a budget that runs out has tried the likeliest stops
        cands.sort()
        found = None
        for _, i, x in cands:
            if not budget.spend():
                break
            new = line[:i + 1] + [x] + line[i + 1:]
            if not line_ok(new, rng, circ):
                continue
            v = value(new)
            if v > best_v + margin * abs(best_v) and (found is None or v > found[1]):
                found = (new, v)
        if found is None:
            break
        line, best_v = found
    return line, best_v


def seed_pairs(p, typ, nodes, rng, near_value, k_near=6, k_far=6):
    """end pairs to grow lines from: the k_near pairs within one leg whose projected profit for one aircraft is highest
    (near_value(a, b)), and the k_far pairs too far apart for one leg with the biggest markets (both directions at
    reference fares), which a line of several stops can join"""
    from . import ai as AI
    near, far = [], []
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            d = distance(a, b)
            if d <= rng:
                near.append((a, b))
            elif d <= (MAX_LINE_STOPS - 1) * rng:
                far.append((AI.ai_pair_value(a, b), a, b))
    # to-do 332: with Route advice off only the pairs a player would try first (advice.shortlist, by the market sizes and
    # the distance) are tried with the estimate
    from . import advice as ADV
    near = sorted(ADV.shortlist(near, max(k_near, ADV.shortlist_size()), p=p), key=lambda pr: -near_value(*pr))[:k_near]
    far = [(a, b) for _, a, b in sorted(far, key=lambda x: -x[0])[:k_far]]
    return near, far
